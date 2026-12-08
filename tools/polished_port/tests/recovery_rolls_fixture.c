#include "global.h"
#include "battle.h"
#include "battle_controllers.h"
#include "battle_main.h"
#include "battle_setup.h"
#include "battle_util.h"
#include "constants/opponents.h"
#include "event_data.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "pokemon.h"
#include "save.h"
#include "tools/polished_port/tests/controlled_rng.h"
#include "tools/polished_port/tests/sleep_talk_fixture.h"

struct RecoveryTrial
{
    u32 seed, status;
    enum Ability ability, other;
    enum Item held, used;
    u16 weather;
    u8 friendship;
    bool8 trainer, disabled;
    u8 sweep; // Zero for controls, otherwise a one-based index into sSeeds.
};

static const struct RecoveryTrial sTrials[] = {/* TRIALS */};
static const enum Item sItems[] = {/* ITEMS */};
static const u32 sSeeds[][256] = {/* SEEDS */};
static const u16 sGroupEnds[] = {0, /* GROUP ENDS */};
static EWRAM_DATA const struct RecoveryTrial *sTrial = NULL;
static EWRAM_DATA enum BattlerId sActor = 0;
static EWRAM_DATA rng_value_t sStream = {};
static EWRAM_DATA u8 sGroup = 0;
static EWRAM_DATA bool8 sInitialized = FALSE, sPrepared = FALSE;
static EWRAM_DATA MainCallback sResume = NULL;
EWRAM_DATA volatile u8 gRecoveryWaiting = 0, gRecoveryComplete = 0, gRecoveryErrors = 0;
// Each check stores its kind, number of draws and up to three input bytes.
EWRAM_DATA volatile u8 gRecoveryCount = 0, gRecoveryChecks[2][5] = {};
EWRAM_DATA volatile u8 gRecoveryHP = 0, gRecoveryPP[2] = {}, gRecoveryStatus = 0;
EWRAM_DATA volatile u8 gRecoveryHeld = 0, gRecoveryUsed = 0;

bool32 __real_PolishedAffectionCures(void);
bool32 __real_RandomByteBelow(enum RandomTag tag, u32 threshold);

static bool32 SampleRecovery(enum RandomTag tag, u32 threshold)
{
    if (!sPrepared || gRecoveryCount >= ARRAY_COUNT(gRecoveryChecks))
    {
        gRecoveryErrors++;
        return FALSE;
    }
    bool32 affection = tag == RNG_POLISHED_AFFECTION_CURE;
    volatile u8 *check = gRecoveryChecks[gRecoveryCount++];
    check[0] = affection ? 0 : tag == RNG_SHED_SKIN ? 1 : 2;

    // Continue one stream across retries and Shed Skin, even if affection
    // just removed the status. Advance the ambient state by the same count.
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue, before = sStream;
    gRngValue = before;
    bool32 passed = affection ? __real_PolishedAffectionCures() : __real_RandomByteBelow(tag, threshold);
    sStream = gRngValue;
    check[1] = RecordDraws(before, ambient, &check[2], &gRecoveryErrors);
    if (!affection)
    {
        if (check[1] != 1 || threshold != (tag == RNG_SHED_SKIN ? 77 : 128))
            gRecoveryErrors++;
        // RandomByteBelow uses the high byte, whereas PolishedRandomRange
        // uses the low bytes recorded by RecordDraws.
        check[2] = LocalRandom(&before) >> 8;
    }
    REG_IME = ime;
    return passed;
}

bool32 __wrap_PolishedAffectionCures(void)
{
    return SampleRecovery(RNG_POLISHED_AFFECTION_CURE, 0);
}

bool32 __wrap_RandomByteBelow(enum RandomTag tag, u32 threshold)
{
    if (tag == RNG_SHED_SKIN || tag == RNG_HARVEST)
        return SampleRecovery(tag, threshold);
    return __real_RandomByteBelow(tag, threshold);
}

static u8 ItemIndex(enum Item item)
{
    for (u32 i = 0; i < ARRAY_COUNT(sItems); i++)
        if (item == sItems[i])
            return i;
    gRecoveryErrors++;
    return 0;
}

static void ChooseSeed(void)
{
    u32 n = SleepTestTrialIndex(gMain.newKeys);
    if (n && n <= ARRAY_COUNT(sSeeds[0]))
    {
        sStream = LocalRandomSeed(sSeeds[sTrial->sweep - 1][n - 1]);
        gRecoveryWaiting = FALSE;
        gMain.callback1 = sResume;
    }
}

void __real_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item);
void __wrap_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item)
{
    if (sTrial && battler == B_BATTLER_0)
    {
        struct BattlePokemon *actor = &gBattleMons[sActor];
        struct BattlePokemon *other = &gBattleMons[GetOppositeBattler(sActor)];
        if (!sPrepared)
        {
            sPrepared = TRUE;
            actor->ability = sTrial->ability;
            other->ability = sTrial->other;
            // These abilities are installed after the switch-in scripts.
            other->volatiles.neutralizingGas = sTrial->other == ABILITY_NEUTRALIZING_GAS;
            GetBattlerPartyState(sActor)->usedHeldItem = sTrial->used;
            gBattleWeather = sTrial->weather;
            gBattleStruct->weatherDuration = sTrial->weather ? 5 : 0;
            if (actor->status1 != sTrial->status || actor->hp != 160 || actor->item != sTrial->held)
                gRecoveryErrors++;
            if (sTrial->sweep)
            {
                sResume = gMain.callback1;
                gMain.callback1 = ChooseSeed;
                gRecoveryWaiting = TRUE;
            }
        }
        else
        {
            struct Pokemon *party = GetBattlerMon(sActor);
            if (GetMonData(party, MON_DATA_STATUS) != actor->status1 || GetMonData(party, MON_DATA_HP) != actor->hp
             || GetMonData(party, MON_DATA_HELD_ITEM) != actor->item || gBattlerPartyIndexes[sActor])
                gRecoveryErrors++;
            if (actor->status1 != STATUS1_NONE && actor->status1 != sTrial->status)
                gRecoveryErrors++;
            gRecoveryStatus = actor->status1 != STATUS1_NONE;
            gRecoveryHP = actor->hp;
            gRecoveryHeld = ItemIndex(actor->item);
            gRecoveryUsed = ItemIndex(GetBattlerPartyState(sActor)->usedHeldItem);
            gRecoveryPP[0] = actor->pp[0];
            gRecoveryPP[1] = other->pp[0];
            gRecoveryComplete++;
        }
    }
    __real_BtlController_EmitChooseAction(battler, buffer, action, item);
}

void CB2_MoveMachineAudit(void)
{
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
    u32 n = SleepTestTrialIndex(gMain.newKeys);
    if (!sGroup)
    {
        if (n && n < ARRAY_COUNT(sGroupEnds))
            sGroup = n;
        return;
    }
    if (!n || sGroupEnds[sGroup - 1] + n > sGroupEnds[sGroup])
        return;
    sTrial = &sTrials[sGroupEnds[sGroup - 1] + n - 1];
    sActor = sTrial->trainer ? B_BATTLER_1 : B_BATTLER_0;
    sStream = LocalRandomSeed(sTrial->seed);
    StartSleepTalkTestBattle(&(enum Move){MOVE_SPLASH}, 1, sTrial->trainer, TRUE);
    gPartiesCount[B_TRAINER_OPPONENT_A] = 1;
    for (u32 i = 0; i < 2; i++)
    {
        struct Pokemon *mon = &gParties[i ? B_TRAINER_OPPONENT_A : B_TRAINER_PLAYER][0];
        bool32 actor = i == sTrial->trainer;
        SetMonData(mon, MON_DATA_PP1, &(u8){10});
        SetMonData(mon, MON_DATA_HP, &(u16){160});
        SetMonData(mon, MON_DATA_MAX_HP, &(u16){160});
        SetMonData(mon, MON_DATA_FRIENDSHIP, &(u8){actor ? sTrial->friendship : 0});
        SetMonData(mon, MON_DATA_STATUS, &(u32){actor ? sTrial->status : 0});
        SetMonData(mon, MON_DATA_HELD_ITEM, &(enum Item){actor ? sTrial->held : ITEM_NONE});
    }
    if (sTrial->disabled)
        FlagClear(FLAG_POLISHED_AFFECTION);
    else
        FlagSet(FLAG_POLISHED_AFFECTION);
}
