#include "global.h"
#include "battle.h"
#include "battle_controllers.h"
#include "battle_main.h"
#include "battle_move_resolution.h"
#include "battle_setup.h"
#include "constants/opponents.h"
#include "event_data.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "pokemon.h"
#include "random.h"
#include "save.h"
#include "tools/polished_port/tests/sleep_talk_fixture.h"

struct SleepTrial
{
    enum Move move;
    u8 trainer, first, byte, acceptedByte, draws;
};

static const struct SleepTrial sTrials[] = {/* TRIALS */};
static const u16 sGroupEnds[] = {0, /* GROUP ENDS */};
static EWRAM_DATA const struct SleepTrial *sTrial = NULL;
static EWRAM_DATA enum BattlerId sActor = 0, sOther = 0, sSleeper = 0;
static EWRAM_DATA u8 sGroup = 0;
static EWRAM_DATA bool8 sInitialized = FALSE, sPrepared = FALSE;
EWRAM_DATA volatile u8 gSleepBytes[3] = {}, gSleepDraws = 0, gSleepErrors = 0;
EWRAM_DATA volatile u8 gSleepOrder[2] = {}, gSleepOrderCount = 0, gSleepStored = 0;
const volatile u32 gSleepLayout[] = {
    sizeof(struct BattlePokemon), offsetof(struct BattlePokemon, hp), offsetof(struct BattlePokemon, maxHP),
    offsetof(struct BattlePokemon, pp), offsetof(struct BattlePokemon, status1),
};

u32 __real_PolishedSleepTurns(u32 minimum, u32 maximum);
u32 __wrap_PolishedSleepTurns(u32 minimum, u32 maximum)
{
    if (!sTrial)
        return __real_PolishedSleepTurns(minimum, maximum);

    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    // Distinguish the high and low bytes on accepted draws. The three retry
    // streams begin FF 00, FF 01 and FF FF 02 respectively.
    rng_value_t expected = { .a = 0x7a000000 | ((u32)sTrial->byte << 16), .ctr = 1 };
    if (sTrial->byte == 255)
    {
        if (sTrial->acceptedByte == 0)
            expected.a = 0xffff0000;
        else
            expected = LocalRandomSeed(sTrial->draws == 2 ? 30985 : 29903771);
    }
    gRngValue = expected;
    u32 turns = __real_PolishedSleepTurns(minimum, maximum);
    while (gSleepDraws < ARRAY_COUNT(gSleepBytes) && memcmp(&expected, &gRngValue, sizeof(expected)))
    {
        gSleepBytes[gSleepDraws++] = LocalRandom(&expected);
        LocalRandom(&ambient);
    }
    if (memcmp(&expected, &gRngValue, sizeof(expected)) || gSleepDraws != sTrial->draws)
        gSleepErrors++;
    gRngValue = ambient;
    REG_IME = ime;
    return turns;
}

// Hold the contact status choice and activation fixed. Duration uses the real sampler.
u32 __real_RandomUniform(enum RandomTag tag, u32 lo, u32 hi);
u32 __wrap_RandomUniform(enum RandomTag tag, u32 lo, u32 hi)
{
    u32 roll = __real_RandomUniform(tag, lo, hi);
    return sTrial && sTrial->move == MOVE_SCRATCH && tag == RNG_EFFECT_SPORE ? 255 : roll;
}

u32 __real_RandomWeightedArray(enum RandomTag tag, u32 sum, u32 n, const u16 *weights);
u32 __wrap_RandomWeightedArray(enum RandomTag tag, u32 sum, u32 n, const u16 *weights)
{
    u32 roll = __real_RandomWeightedArray(tag, sum, n, weights);
    return sTrial && sTrial->move == MOVE_SCRATCH && tag == RNG_POLISHED_CONTACT_STATUS ? 1 : roll;
}

void __real_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item);
void __wrap_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item)
{
    if (sTrial && !sPrepared)
    {
        gBattleMons[sActor].ability = ABILITY_NO_GUARD;
        gBattleMons[sOther].ability = sTrial->move == MOVE_SCRATCH ? ABILITY_EFFECT_SPORE : ABILITY_REGENERATOR;
        sPrepared = TRUE;
    }
    __real_BtlController_EmitChooseAction(battler, buffer, action, item);
}

enum CancelerResult __real_DoAttackCanceler(void);
enum CancelerResult __wrap_DoAttackCanceler(void)
{
    if (sTrial && gSleepOrderCount < ARRAY_COUNT(gSleepOrder) && (!gSleepOrderCount || gSleepOrder[0] != gBattlerAttacker))
    {
        gSleepOrder[gSleepOrderCount++] = gBattlerAttacker;
        if (gCurrentMove != (gBattlerAttacker == sActor ? sTrial->move : MOVE_SPLASH))
            gSleepErrors++;
    }
    return __real_DoAttackCanceler();
}

void __real_BtlController_EmitSetMonData(enum BattlerId battler, u32 buffer, u8 request, u8 slot, u8 bytes, void *data);
void __wrap_BtlController_EmitSetMonData(enum BattlerId battler, u32 buffer, u8 request, u8 slot, u8 bytes, void *data)
{
    if (sTrial && battler == sSleeper && request == REQUEST_STATUS_BATTLE)
        gSleepStored = max(gSleepStored, gBattleMons[battler].status1 & STATUS1_SLEEP);
    __real_BtlController_EmitSetMonData(battler, buffer, request, slot, bytes, data);
}

void CB2_MoveMachineAudit(void)
{
    (void)gSleepLayout[0];
    if (!sInitialized)
    {
        SetSaveBlocksPointers(0);
        ResetMenuAndMonGlobals();
        Save_ResetSaveCounters();
        Sav2_ClearSetDefault();
        MoveSaveBlocks_ResetHeap();
        NewGameInitData();
        sInitialized = TRUE;
    }
    u16 keys = gMain.newKeys;
    if (!sGroup)
    {
        if (keys && keys < ARRAY_COUNT(sGroupEnds))
            sGroup = keys;
        return;
    }
    u32 n = SleepTestTrialIndex(keys);
    if (!n || sGroupEnds[sGroup - 1] + n > sGroupEnds[sGroup])
        return;
    sTrial = &sTrials[sGroupEnds[sGroup - 1] + n - 1];
    sActor = sTrial->trainer ? B_BATTLER_1 : B_BATTLER_0;
    sOther = sTrial->trainer ? B_BATTLER_0 : B_BATTLER_1;
    sSleeper = sTrial->move == MOVE_REST || sTrial->move == MOVE_SCRATCH ? sActor : sOther;
    StartSleepTalkTestBattle(&sTrial->move, 1, sTrial->trainer, sTrial->first);
    struct Pokemon *actor = &gParties[sTrial->trainer ? B_TRAINER_OPPONENT_A : B_TRAINER_PLAYER][0];
    struct Pokemon *other = &gParties[sTrial->trainer ? B_TRAINER_PLAYER : B_TRAINER_OPPONENT_A][0];
    SetMonData(actor, MON_DATA_STATUS, &(u32){0});
    SetMonData(actor, MON_DATA_PP1, &(u8){10});
    SetMonData(other, MON_DATA_PP1, &(u8){10});
    if (sTrial->move == MOVE_REST)
        SetMonData(actor, MON_DATA_HP, &(u16){50});
}
