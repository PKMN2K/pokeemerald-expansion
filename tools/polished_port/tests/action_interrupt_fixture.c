#include "global.h"
#include "battle.h"
#include "battle_anim.h"
#include "battle_controllers.h"
#include "battle_interface.h"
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

enum { SETUP_ORDINARY, SETUP_FLINCH, SETUP_RECHARGE, SETUP_SUBSTITUTE, SETUP_FLYING, SETUP_UNDERGROUND, SETUP_GAS, SETUP_DISABLED };

struct InterruptTrial
{
    enum Move move;
    u8 trainer, first, sleep, confused, attracted, paralyzed;
    u8 rolls[3];
    bool8 earlyBird, scenes, solo;
    u8 setup;
    bool8 frozen;
    u8 thawRoll;
    enum Ability flinchAbility;
    s8 speedStage;
};

const u16 gInterruptMoveIds[] = {/* MOVE IDS */};
#define TRACE_CONFUSION /* TRACE CONFUSION */
#define TRACE_LATE_CHECKS /* TRACE LATE CHECKS */
#define TRACE_EARLY_CHECKS /* TRACE EARLY CHECKS */
static const u16 sTextIds[] = {/* TEXT IDS */};
static const struct InterruptTrial sTrials[] = {/* TRIALS */};
static const u16 sGroupEnds[] = {0, /* GROUP ENDS */};
static EWRAM_DATA const struct InterruptTrial *sTrial = NULL;
static EWRAM_DATA enum BattlerId sActor = 0;
static EWRAM_DATA u8 sGroup = 0;
static EWRAM_DATA bool8 sInitialized = FALSE, sPrepared = FALSE;
enum { CHECK_CONFUSION, CHECK_ATTRACTION, CHECK_PARALYSIS, CHECK_THAW, CHECK_COUNT };
EWRAM_DATA volatile u8 gInterruptChecks[CHECK_COUNT][2] = {};
EWRAM_DATA volatile u8 gInterruptCheckCount = 0;
EWRAM_DATA volatile u16 gInterruptChosen = MOVE_NONE, gInterruptUsed[2] = {};
EWRAM_DATA volatile u8 gInterruptUseCount = 0, gInterruptSeen[2] = {}, gInterruptSeenCount = 0;
enum { EVENT_TEXT, EVENT_MOVE, EVENT_SLEEP_ANIMATION, EVENT_EARLY_BIRD, EVENT_FREEZE_ANIMATION,
       EVENT_CONFUSION_ANIMATION, EVENT_CONFUSION_ROLL, EVENT_ATTRACTION_ANIMATION,
       EVENT_ATTRACTION_ROLL, EVENT_PARALYSIS_ANIMATION, EVENT_PARALYSIS_ROLL,
       EVENT_STEADFAST, EVENT_SPEED_ANIMATION };
EWRAM_DATA volatile u8 gInterruptFinalConfusion = 0;
EWRAM_DATA volatile u8 gInterruptFinalAttraction = 0, gInterruptFinalDisable = 0;
EWRAM_DATA volatile u16 gInterruptEvents[16][2] = {};
EWRAM_DATA volatile u8 gInterruptEventCount = 0;
EWRAM_DATA volatile u8 gFreezeStatusAtMessage[2] = {}, gFreezeMessageCount = 0;
EWRAM_DATA volatile u8 gPendingAtMessage[2] = {}, gPendingMessageCount = 0;
EWRAM_DATA volatile u8 gInterruptFinalFlags = 0, gInterruptSpeedStage = 0;

static u8 PendingFlags(void)
{
    const struct Volatiles *v = &gBattleMons[sActor].volatiles;
    return (v->flinched ? 1 : 0) | (v->rechargeTimer ? 2 : 0);
}

/* OPTIONAL DAMAGE FIXTURE */

const volatile u32 gInterruptLayout[] = {
    sizeof(struct BattlePokemon), offsetof(struct BattlePokemon, hp),
    offsetof(struct BattlePokemon, pp), offsetof(struct BattlePokemon, status1),
    STATUS1_PARALYSIS, offsetof(struct BattlePokemon, moves), STATUS1_FREEZE, offsetof(struct Pokemon, status),
};

// Feed the requested byte to an unmodified production draw. Distinguish the
// two bytes of Random(), verify one advance, then advance the ambient stream.
bool32 __real_RandomByteBelow(enum RandomTag tag, u32 threshold);
u32 __real_RandomUniform(enum RandomTag tag, u32 lo, u32 hi);

static void ObserveEvent(u16 kind, u16 value)
{
    u32 index = gInterruptEventCount++;
    if (index < ARRAY_COUNT(gInterruptEvents))
    {
        gInterruptEvents[index][0] = kind;
        gInterruptEvents[index][1] = value;
    }
}

static u32 ObserveRoll(u32 check, enum RandomTag tag, u32 lo, u32 hi, bool32 uniform)
{
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    u8 byte = check == CHECK_THAW ? sTrial->thawRoll : sTrial->rolls[check];
    rng_value_t expected = {.a = ((u32)byte << 24) | 0x005a0000, .ctr = 1};
    if (TRACE_CONFUSION && check == CHECK_CONFUSION)
        ObserveEvent(EVENT_CONFUSION_ROLL, gBattleSpritesDataPtr->healthBoxesData[sActor].statusAnimActive);
    if (TRACE_LATE_CHECKS && (check == CHECK_ATTRACTION || check == CHECK_PARALYSIS))
        ObserveEvent(check == CHECK_ATTRACTION ? EVENT_ATTRACTION_ROLL : EVENT_PARALYSIS_ROLL,
                     gBattleSpritesDataPtr->healthBoxesData[sActor].statusAnimActive);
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
        return ObserveRoll(tag == RNG_CONFUSION ? CHECK_CONFUSION : CHECK_PARALYSIS, tag, 0, threshold, FALSE);
    return __real_RandomByteBelow(tag, threshold);
}

u32 __wrap_RandomUniform(enum RandomTag tag, u32 lo, u32 hi)
{
    if (sTrial && gBattlerAttacker == sActor)
    {
        if (tag == RNG_INFATUATION)
            return ObserveRoll(CHECK_ATTRACTION, tag, lo, hi, TRUE);
        if (tag == RNG_FROZEN && sTrial->frozen)
            return ObserveRoll(CHECK_THAW, tag, lo, hi, TRUE);
    }
    return __real_RandomUniform(tag, lo, hi);
}

void __real_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item);
void __wrap_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item)
{
    if (sTrial && !sPrepared)
    {
        gBattleMons[sActor].volatiles.confusionTimer = sTrial->confused;
        if (sTrial->earlyBird)
            gBattleMons[sActor].ability = ABILITY_EARLY_BIRD;
        if (sTrial->flinchAbility != ABILITY_NONE)
            gBattleMons[sActor].ability = sTrial->flinchAbility;
        if (sTrial->setup == SETUP_GAS)
        {
            struct BattlePokemon *opponent = &gBattleMons[GetOppositeBattler(sActor)];
            opponent->ability = ABILITY_NEUTRALIZING_GAS;
            opponent->volatiles.neutralizingGas = TRUE;
        }
        if (sTrial->attracted)
            gBattleMons[sActor].volatiles.infatuation = GetOppositeBattler(sActor) + 1;
#ifdef TEST_CONFUSION_DAMAGE
        PrepareDamageBattler();
#endif
        sPrepared = TRUE;
    }
    if (TRACE_CONFUSION && gInterruptChosen)
        gInterruptFinalConfusion = gBattleMons[sActor].volatiles.confusionTimer;
    if (TRACE_LATE_CHECKS && gInterruptChosen)
    {
        gInterruptFinalAttraction = gBattleMons[sActor].volatiles.infatuation;
        gInterruptFinalDisable = gBattleMons[sActor].volatiles.disableTimer;
    }
    if (TRACE_EARLY_CHECKS && gInterruptChosen)
    {
        gInterruptFinalFlags = PendingFlags();
        gInterruptSpeedStage = gBattleMons[sActor].statStages[STAT_SPEED];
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
    {
        gInterruptChosen = gCurrentMove;
        struct Volatiles *v = &gBattleMons[sActor].volatiles;
        if (TRACE_EARLY_CHECKS)
        {
            gBattleMons[sActor].statStages[STAT_SPEED] = DEFAULT_STAT_STAGE + sTrial->speedStage;
            if (sTrial->flinchAbility != ABILITY_NONE)
                v->flinched = TRUE;
        }
        switch (sTrial->setup)
        {
        case SETUP_FLINCH:      v->flinched = TRUE; break;
        case SETUP_RECHARGE:    v->rechargeTimer = 1; break;
        case SETUP_SUBSTITUTE:  v->substituteHP = 30; break;
        case SETUP_FLYING:      v->semiInvulnerable = STATE_ON_AIR; break;
        case SETUP_UNDERGROUND: v->semiInvulnerable = STATE_UNDERGROUND; break;
        case SETUP_DISABLED:
            v->disabledMove = gBattleMons[sActor].moves[0];
            v->disableTimer = 3;
            break;
        }
    }
    return __real_DoAttackCanceler();
}

void __real_BtlController_EmitPrintString(enum BattlerId battler, u32 buffer, enum StringID id);
void __wrap_BtlController_EmitPrintString(enum BattlerId battler, u32 buffer, enum StringID id)
{
    if (gInterruptChosen && battler == sActor && gBattlerAttacker == sActor)
    {
        if (TRACE_EARLY_CHECKS && (id == STRINGID_POLISHED_FLINCHED || id == STRINGID_PKMNMUSTRECHARGE))
        {
            if (gPendingMessageCount < ARRAY_COUNT(gPendingAtMessage))
                gPendingAtMessage[gPendingMessageCount] = PendingFlags();
            gPendingMessageCount++;
        }
        if (sTrial->frozen && (id == STRINGID_PKMNISFROZEN || id == STRINGID_POLISHED_DEFROSTED || id == STRINGID_PKMNWASDEFROSTED))
        {
            u8 status = (gBattleMons[sActor].status1 & STATUS1_FREEZE) ? 1 : 0;
            if (GetMonData(GetBattlerMon(sActor), MON_DATA_STATUS) & STATUS1_FREEZE)
                status |= 2;
            if (gFreezeMessageCount < ARRAY_COUNT(gFreezeStatusAtMessage))
                gFreezeStatusAtMessage[gFreezeMessageCount] = status;
            gFreezeMessageCount++;
        }
        if (id == STRINGID_USEDMOVE)
        {
            if (gInterruptUseCount < ARRAY_COUNT(gInterruptUsed))
                gInterruptUsed[gInterruptUseCount] = gCurrentMove;
            gInterruptUseCount++;
            ObserveEvent(EVENT_MOVE, gCurrentMove);
        }
        else
        {
            for (u32 i = 0; i < ARRAY_COUNT(sTextIds); i++)
                if (sTextIds[i] == id)
                    ObserveEvent(EVENT_TEXT, i);
        }
    }
    __real_BtlController_EmitPrintString(battler, buffer, id);
}

void __real_LaunchStatusAnimation(enum BattlerId battler, u8 animation);
void __wrap_LaunchStatusAnimation(enum BattlerId battler, u8 animation)
{
    if (gInterruptChosen && battler == sActor && animation == B_ANIM_STATUS_SLP)
        ObserveEvent(EVENT_SLEEP_ANIMATION, 0);
    if (gInterruptChosen && battler == sActor && animation == B_ANIM_STATUS_FRZ)
        ObserveEvent(EVENT_FREEZE_ANIMATION, 0);
    if (TRACE_CONFUSION && gInterruptChosen && battler == sActor && animation == B_ANIM_STATUS_CONFUSION)
        ObserveEvent(EVENT_CONFUSION_ANIMATION, 0);
    if (TRACE_LATE_CHECKS && gInterruptChosen && battler == sActor)
    {
        if (animation == B_ANIM_STATUS_INFATUATION)
            ObserveEvent(EVENT_ATTRACTION_ANIMATION, 0);
        if (animation == B_ANIM_STATUS_PRZ)
            ObserveEvent(EVENT_PARALYSIS_ANIMATION, 0);
    }
    __real_LaunchStatusAnimation(battler, animation);
}

void __real_CreateAbilityPopUp(enum BattlerId battler, enum Ability ability, bool32 doubles);
void __wrap_CreateAbilityPopUp(enum BattlerId battler, enum Ability ability, bool32 doubles)
{
    if (gInterruptChosen && battler == sActor && ability == ABILITY_EARLY_BIRD)
        ObserveEvent(EVENT_EARLY_BIRD, 0);
    if (TRACE_EARLY_CHECKS && gInterruptChosen && battler == sActor && ability == ABILITY_STEADFAST)
        ObserveEvent(EVENT_STEADFAST, 0);
    __real_CreateAbilityPopUp(battler, ability, doubles);
}

#if TRACE_EARLY_CHECKS
void __real_LaunchBattleAnimation(u32 animType, u32 animId);
void __wrap_LaunchBattleAnimation(u32 animType, u32 animId)
{
    if (gInterruptChosen && gBattlerAttacker == sActor && animType == ANIM_TYPE_GENERAL && animId == B_ANIM_STATS_CHANGE)
        ObserveEvent(EVENT_SPEED_ANIMATION, gBattleAnimAttacker);
    __real_LaunchBattleAnimation(animType, animId);
}
#endif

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
    u32 n = SleepTestTrialIndex(keys);
    if (!n || sGroupEnds[sGroup - 1] + n > sGroupEnds[sGroup])
        return;
    sTrial = &sTrials[sGroupEnds[sGroup - 1] + n - 1];
    sActor = sTrial->trainer ? B_BATTLER_1 : B_BATTLER_0;
    enum Move moves[MAX_MON_MOVES] = {sTrial->move, MOVE_DIG, MOVE_FLY, MOVE_SEISMIC_TOSS};
    StartSleepTalkTestBattle(moves, sTrial->move == MOVE_SLEEP_TALK && !sTrial->solo ? 4 : 1, sTrial->trainer, sTrial->first);
    if (TRACE_EARLY_CHECKS)
        SetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_HELD_ITEM, &(enum Item){ITEM_NONE});
    gSaveBlock2Ptr->optionsBattleSceneOff = !sTrial->scenes;
    struct Pokemon *actor = &gParties[sTrial->trainer ? B_TRAINER_OPPONENT_A : B_TRAINER_PLAYER][0];
    SetMonData(actor, MON_DATA_PP1, &(u8){10});
    u32 status = sTrial->frozen ? STATUS1_FREEZE : sTrial->paralyzed ? STATUS1_PARALYSIS : sTrial->sleep;
    SetMonData(actor, MON_DATA_STATUS, &status);
#ifdef TEST_CONFUSION_DAMAGE
    PrepareDamageParty(actor);
#endif
}
