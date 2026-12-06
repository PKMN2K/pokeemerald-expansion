#include "global.h"
#include "battle.h"
#include "battle_anim.h"
#include "battle_controllers.h"
#include "battle_main.h"
#include "battle_move_resolution.h"
#include "battle_setup.h"
#include "constants/battle_anim.h"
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

enum { SETUP_COMPLETE, SETUP_PROTECTED, SETUP_FLINCH, SETUP_MID_FLINCH, SETUP_OWN_TEMPO, SETUP_GAS,
       SETUP_CONFUSED, SETUP_SUBSTITUTE, SETUP_RECHARGE, SETUP_SLEEP, SETUP_MID_SLEEP,
       SETUP_DISABLED, SETUP_ATTRACTION, SETUP_PARALYSIS };
struct RampageTrial
{
    enum Move move;
    u8 setup, trainer, first, scenes, length, fatigue;
};
static const struct RampageTrial sTrials[] = {/* TRIALS */};
static const u16 sGroupEnds[] = {0, /* GROUP ENDS */};
static const u16 sMessages[] = {/* MESSAGE IDS */};
static EWRAM_DATA const struct RampageTrial *sTrial = NULL;
static EWRAM_DATA enum BattlerId sActor = 0;
static EWRAM_DATA u8 sGroup = 0, sSeen = 0;
static EWRAM_DATA bool8 sInitialized = FALSE;
static EWRAM_DATA u16 sInitialHP = 0;
EWRAM_DATA volatile u8 gRampageErrors = 0, gRampageEventCount = 0, gRampageTurns = 0;
EWRAM_DATA volatile u8 gRampageEvents[16][2] = {};
EWRAM_DATA volatile u8 gRampageState[4] = {};
enum { LENGTH_BYTE, FATIGUE_BYTE, ANIMATION, MESSAGE };

static void Observe(u8 event, u8 value)
{
    u32 i = gRampageEventCount++;
    if (i < ARRAY_COUNT(gRampageEvents))
    {
        gRampageEvents[i][0] = event;
        gRampageEvents[i][1] = value;
    }
}

u32 __real_PolishedRampageOrConfusionTurns(enum RandomTag tag);
u32 __wrap_PolishedRampageOrConfusionTurns(enum RandomTag tag)
{
    if (!sTrial)
        return __real_PolishedRampageOrConfusionTurns(tag);
    bool32 length = tag == RNG_RAMPAGE_TURNS;
    if (gBattlerAttacker != sActor || (!length && tag != RNG_CONFUSION_TURNS)
     || (length && gBattleMons[GetOppositeBattler(sActor)].hp != sInitialHP))
        gRampageErrors++;
    // Supply only the next byte. Verify that production advances exactly once.
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    u32 byte = length ? sTrial->length : sTrial->fatigue;
    rng_value_t expected = {.a = 0x7a000000 | (byte << 16), .ctr = 1};
    gRngValue = expected;
    u32 turns = __real_PolishedRampageOrConfusionTurns(tag);
    Observe(length ? LENGTH_BYTE : FATIGUE_BYTE, LocalRandom(&expected) & 0xff);
    if (memcmp(&expected, &gRngValue, sizeof(expected)))
        gRampageErrors++;
    LocalRandom(&ambient);
    gRngValue = ambient;
    REG_IME = ime;
    return turns;
}

// Hold the unrelated interruption rolls fixed so the lock ends in CantMove.
bool32 __real_RandomByteBelow(enum RandomTag tag, u32 threshold);
bool32 __wrap_RandomByteBelow(enum RandomTag tag, u32 threshold)
{
    bool32 result = __real_RandomByteBelow(tag, threshold);
    return sTrial && sTrial->setup == SETUP_PARALYSIS && tag == RNG_PARALYSIS ? TRUE : result;
}

u32 __real_RandomUniform(enum RandomTag tag, u32 lo, u32 hi);
u32 __wrap_RandomUniform(enum RandomTag tag, u32 lo, u32 hi)
{
    u32 result = __real_RandomUniform(tag, lo, hi);
    return sTrial && sTrial->setup == SETUP_ATTRACTION && tag == RNG_INFATUATION ? TRUE : result;
}

static void InterruptRampage(void)
{
    struct BattlePokemon *mon = &gBattleMons[sActor];
    struct Volatiles *v = &mon->volatiles;
    v->multipleTurns = TRUE;
    v->rampageTurns = sTrial->setup == SETUP_MID_FLINCH || sTrial->setup == SETUP_MID_SLEEP ? 2 : 1;
    gLockedMoves[sActor] = sTrial->move;
    switch (sTrial->setup)
    {
    case SETUP_RECHARGE: v->rechargeTimer = 1; break;
    case SETUP_SLEEP:
    case SETUP_MID_SLEEP: mon->status1 = 3; break;
    case SETUP_DISABLED: v->disabledMove = sTrial->move; v->disableTimer = 3; break;
    case SETUP_ATTRACTION: v->infatuation = GetOppositeBattler(sActor) + 1; break;
    case SETUP_PARALYSIS: mon->status1 = STATUS1_PARALYSIS; break;
    default:
        v->flinched = TRUE;
        if (sTrial->setup == SETUP_CONFUSED)
            v->confusionTimer = 3;
        if (sTrial->setup == SETUP_SUBSTITUTE)
            v->substituteHP = 30;
        break;
    }
}

enum CancelerResult __real_DoAttackCanceler(void);
enum CancelerResult __wrap_DoAttackCanceler(void)
{
    if (sTrial && !(sSeen & (1u << gBattlerAttacker)))
    {
        bool32 actor = gBattlerAttacker == sActor;
        enum Move other = sTrial->setup == SETUP_PROTECTED ? MOVE_PROTECT : MOVE_SPLASH;
        if ((!sSeen && actor != sTrial->first) || gCurrentMove != (actor ? sTrial->move : other))
            gRampageErrors++;
        sSeen |= 1u << gBattlerAttacker;
        if (actor)
        {
            sInitialHP = gBattleMons[GetOppositeBattler(sActor)].hp;
            if (sTrial->setup != SETUP_COMPLETE && sTrial->setup != SETUP_PROTECTED)
                InterruptRampage();
        }
    }
    return __real_DoAttackCanceler();
}

void __real_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item);
void __wrap_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item)
{
    if (sTrial && battler == B_BATTLER_0)
    {
        struct BattlePokemon *mon = &gBattleMons[sActor];
        struct BattlePokemon *other = &gBattleMons[GetOppositeBattler(sActor)];
        if (sSeen)
        {
            u32 left = mon->volatiles.rampageTurns;
            if (sSeen != 3 || !other->hp || gBattlerPartyIndexes[B_BATTLER_1] != 0
             || mon->volatiles.multipleTurns != (left != 0) || gLockedMoves[sActor] != (left ? sTrial->move : MOVE_NONE))
                gRampageErrors++;
            gRampageState[0] = left;
            gRampageState[1] = mon->volatiles.confusionTimer;
            gRampageState[2] = mon->pp[0];
            gRampageState[3] = other->hp < sInitialHP;
            gRampageTurns++;
            sSeen = 0;
        }
        else if (sTrial->setup == SETUP_OWN_TEMPO || sTrial->setup == SETUP_GAS)
        {
            mon->ability = ABILITY_OWN_TEMPO;
            if (sTrial->setup == SETUP_GAS)
            {
                other->ability = ABILITY_NEUTRALIZING_GAS;
                other->volatiles.neutralizingGas = TRUE;
            }
        }
    }
    __real_BtlController_EmitChooseAction(battler, buffer, action, item);
}

void __real_BtlController_EmitPrintString(enum BattlerId battler, u32 buffer, enum StringID id);
void __wrap_BtlController_EmitPrintString(enum BattlerId battler, u32 buffer, enum StringID id)
{
    if (sTrial && gBattlerAttacker == sActor && battler == sActor)
        for (u32 i = 0; i < ARRAY_COUNT(sMessages); i++)
            if (sMessages[i] == id)
                Observe(MESSAGE, i);
    __real_BtlController_EmitPrintString(battler, buffer, id);
}

void __real_LaunchStatusAnimation(enum BattlerId battler, u8 animation);
void __wrap_LaunchStatusAnimation(enum BattlerId battler, u8 animation)
{
    if (sTrial && animation == B_ANIM_STATUS_CONFUSION)
    {
        if (battler != sActor)
            gRampageErrors++;
        Observe(ANIMATION, 0);
    }
    __real_LaunchStatusAnimation(battler, animation);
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
    StartSleepTalkTestBattle(&sTrial->move, 1, sTrial->trainer, sTrial->first);
    struct Pokemon *actor = &gParties[sTrial->trainer ? B_TRAINER_OPPONENT_A : B_TRAINER_PLAYER][0];
    struct Pokemon *target = &gParties[sTrial->trainer ? B_TRAINER_PLAYER : B_TRAINER_OPPONENT_A][0];
    SetMonData(actor, MON_DATA_PP1, &(u8){10});
    SetMonData(actor, MON_DATA_STATUS, &(u32){0});
    // The shared menu setup leaves defenses at zero. Keep every target
    // alive for three turns with low offenses and explicit defenses.
    SetMonData(actor, MON_DATA_ATK, &(u16){1});
    SetMonData(actor, MON_DATA_SPATK, &(u16){1});
    SetMonData(target, MON_DATA_DEF, &(u16){125});
    SetMonData(target, MON_DATA_SPDEF, &(u16){85});
    if (sTrial->setup == SETUP_PROTECTED)
        SetMonMoveSlot(&gParties[B_TRAINER_PLAYER][0], MOVE_PROTECT, 0);
    gSaveBlock2Ptr->optionsBattleSceneOff = !sTrial->scenes;
}
