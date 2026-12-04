#include "global.h"
#include "battle.h"
#include "battle_controllers.h"
#include "battle_main.h"
#include "battle_move_resolution.h"
#include "battle_setup.h"
#include "constants/battle_string_ids.h"
#include "constants/opponents.h"
#include "event_data.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "pokemon.h"
#include "random.h"
#include "save.h"
#include "tools/polished_port/tests/sleep_talk_fixture.h"

struct InterruptTrial
{
    enum Move move;
    u8 trainer, first, sleep, confused, attracted, paralyzed;
    u8 rolls[3];
};

const u16 gInterruptMoveIds[] = {/* MOVE IDS */};
static const struct InterruptTrial sTrials[] = {/* TRIALS */};
static const u16 sGroupEnds[] = {0, /* GROUP ENDS */};
static EWRAM_DATA const struct InterruptTrial *sTrial = NULL;
static EWRAM_DATA enum BattlerId sActor = 0;
static EWRAM_DATA u8 sGroup = 0;
static EWRAM_DATA bool8 sInitialized = FALSE, sPrepared = FALSE;
EWRAM_DATA volatile u8 gInterruptChecks[3][2] = {};
EWRAM_DATA volatile u8 gInterruptCheckCount = 0;
EWRAM_DATA volatile u16 gInterruptChosen = MOVE_NONE, gInterruptUsed[2] = {};
EWRAM_DATA volatile u8 gInterruptUseCount = 0, gInterruptSeen[2] = {}, gInterruptSeenCount = 0;
const volatile u32 gInterruptLayout[] = {
    sizeof(struct BattlePokemon), offsetof(struct BattlePokemon, hp),
    offsetof(struct BattlePokemon, pp), offsetof(struct BattlePokemon, status1),
    STATUS1_PARALYSIS, offsetof(struct BattlePokemon, moves),
};

// Feed the requested byte to an unmodified production draw. Distinguish the
// two bytes of Random(), verify one advance, then advance the ambient stream.
bool32 __real_RandomByteBelow(enum RandomTag tag, u32 threshold);
u32 __real_RandomUniform(enum RandomTag tag, u32 lo, u32 hi);

static u32 ObserveRoll(u32 check, enum RandomTag tag, u32 lo, u32 hi, bool32 uniform)
{
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    u8 byte = sTrial->rolls[check];
    rng_value_t expected = {.a = ((u32)byte << 24) | 0x005a0000, .ctr = 1};
    gRngValue = expected;
    u32 value = uniform ? __real_RandomUniform(tag, lo, hi) : __real_RandomByteBelow(tag, hi);
    u16 draw = LocalRandom(&expected);
    if (gInterruptCheckCount < ARRAY_COUNT(gInterruptChecks))
    {
        gInterruptChecks[gInterruptCheckCount][0] = check;
        gInterruptChecks[gInterruptCheckCount][1] = draw >> 8;
    }
    gInterruptCheckCount++;
    if (memcmp(&expected, &gRngValue, sizeof(expected)) != 0)
        gInterruptCheckCount = 255;
    LocalRandom(&ambient);
    gRngValue = ambient;
    REG_IME = ime;
    return value;
}

bool32 __wrap_RandomByteBelow(enum RandomTag tag, u32 threshold)
{
    if (sTrial && gBattlerAttacker == sActor && (tag == RNG_CONFUSION || tag == RNG_PARALYSIS))
        return ObserveRoll(tag == RNG_CONFUSION ? 0 : 2, tag, 0, threshold, FALSE);
    return __real_RandomByteBelow(tag, threshold);
}

u32 __wrap_RandomUniform(enum RandomTag tag, u32 lo, u32 hi)
{
    if (sTrial && gBattlerAttacker == sActor && tag == RNG_INFATUATION)
        return ObserveRoll(1, tag, lo, hi, TRUE);
    return __real_RandomUniform(tag, lo, hi);
}

void __real_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item);
void __wrap_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item)
{
    if (sTrial && !sPrepared)
    {
        gBattleMons[sActor].volatiles.confusionTimer = sTrial->confused;
        if (sTrial->attracted)
            gBattleMons[sActor].volatiles.infatuation = GetOppositeBattler(sActor) + 1;
        sPrepared = TRUE;
    }
    __real_BtlController_EmitChooseAction(battler, buffer, action, item);
}

enum CancelerResult __real_DoAttackCanceler(void);
enum CancelerResult __wrap_DoAttackCanceler(void)
{
    if (sTrial && gInterruptSeenCount < ARRAY_COUNT(gInterruptSeen)
     && (!gInterruptSeenCount || gInterruptSeen[0] != gBattlerAttacker))
        gInterruptSeen[gInterruptSeenCount++] = gBattlerAttacker;
    if (sTrial && gBattlerAttacker == sActor && !gInterruptChosen)
        gInterruptChosen = gCurrentMove;
    return __real_DoAttackCanceler();
}

void __real_PrepareStringBattle(enum StringID id, enum BattlerId battler);
void __wrap_PrepareStringBattle(enum StringID id, enum BattlerId battler)
{
    if (sTrial && battler == sActor && id == STRINGID_USEDMOVE)
    {
        if (gInterruptUseCount < ARRAY_COUNT(gInterruptUsed))
            gInterruptUsed[gInterruptUseCount] = gCurrentMove;
        gInterruptUseCount++;
    }
    __real_PrepareStringBattle(id, battler);
}

void CB2_MoveMachineAudit(void)
{
    (void)gInterruptLayout[0];
    (void)gInterruptMoveIds[0];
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
    u32 n = (keys & 7) | (keys & R_BUTTON ? 8 : 0) | (keys & L_BUTTON ? 16 : 0)
          | (keys & DPAD_UP ? 32 : 0) | (keys & DPAD_DOWN ? 64 : 0)
          | (keys & DPAD_RIGHT ? 128 : 0) | (keys & DPAD_LEFT ? 256 : 0);
    if (!n || sGroupEnds[sGroup - 1] + n > sGroupEnds[sGroup])
        return;
    sTrial = &sTrials[sGroupEnds[sGroup - 1] + n - 1];
    sActor = sTrial->trainer ? B_BATTLER_1 : B_BATTLER_0;
    enum Move moves[MAX_MON_MOVES] = {sTrial->move, MOVE_DIG, MOVE_FLY, MOVE_SEISMIC_TOSS};
    StartSleepTalkTestBattle(moves, sTrial->move == MOVE_SLEEP_TALK ? 4 : 1, sTrial->trainer, sTrial->first);
    struct Pokemon *actor = &gParties[sTrial->trainer ? B_TRAINER_OPPONENT_A : B_TRAINER_PLAYER][0];
    SetMonData(actor, MON_DATA_PP1, &(u8){10});
    SetMonData(actor, MON_DATA_STATUS, &(u32){sTrial->paralyzed ? STATUS1_PARALYSIS : sTrial->sleep});
}
