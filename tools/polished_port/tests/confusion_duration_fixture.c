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

enum { SETUP_APPLY, SETUP_ALREADY, SETUP_OWN_TEMPO, SETUP_SAFEGUARD, SETUP_GUARD_TEMPO,
       SETUP_SHIELD_DUST, SETUP_COVERT_CLOAK, SETUP_NO_PROC };
struct ConfusionTrial
{
    enum Move move;
    u8 setup, trainer, scenes, byte;
};
static const struct ConfusionTrial sTrials[] = {/* TRIALS */};
static const u16 sGroupEnds[] = {0, /* GROUP ENDS */};
static const u16 sMessages[] = {/* MESSAGE IDS */};
static EWRAM_DATA const struct ConfusionTrial *sTrial = NULL;
static EWRAM_DATA enum BattlerId sActor = 0;
static EWRAM_DATA u8 sGroup = 0, sSeen = 0, sAttack = 0;
static EWRAM_DATA bool8 sInitialized = FALSE;
static EWRAM_DATA u16 sInitialHP = 0;
EWRAM_DATA volatile u8 gConfuseErrors = 0, gConfuseEventCount = 0, gConfuseComplete = 0;
EWRAM_DATA volatile u8 gConfuseEvents[16][2] = {};
EWRAM_DATA volatile u8 gConfuseState[4] = {};
enum { DURATION, MOVE_ANIM, CONFUSION_ANIM, OWN_TEMPO, MESSAGE };

static void Observe(u8 event, u8 value)
{
    u32 i = gConfuseEventCount++;
    if (i < ARRAY_COUNT(gConfuseEvents))
    {
        gConfuseEvents[i][0] = event;
        gConfuseEvents[i][1] = value;
    }
}

u32 __real_PolishedRampageOrConfusionTurns(enum RandomTag tag);
u32 __wrap_PolishedRampageOrConfusionTurns(enum RandomTag tag)
{
    if (!sTrial)
        return __real_PolishedRampageOrConfusionTurns(tag);
    if (tag != RNG_CONFUSION_TURNS || gBattlerAttacker != sActor || gEffectBattler != GetOppositeBattler(sActor))
        gConfuseErrors++;
    // Feed the selected byte through the production PRNG and check its full state.
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    rng_value_t expected = {.a = 0x7a000000 | ((u32)sTrial->byte << 16), .ctr = 1};
    gRngValue = expected;
    u32 turns = __real_PolishedRampageOrConfusionTurns(tag);
    Observe(DURATION, LocalRandom(&expected) & 0xff);
    if (memcmp(&expected, &gRngValue, sizeof(expected)))
        gConfuseErrors++;
    LocalRandom(&ambient);
    gRngValue = ambient;
    REG_IME = ime;
    return turns;
}

// Keep the independent secondary chance fixed. DynamicPunch is already certain.
u32 __real_RandomWeightedArray(enum RandomTag tag, u32 sum, u32 n, const u16 *weights);
u32 __wrap_RandomWeightedArray(enum RandomTag tag, u32 sum, u32 n, const u16 *weights)
{
    u32 result = __real_RandomWeightedArray(tag, sum, n, weights);
    if (sTrial && tag == RNG_SECONDARY_EFFECT && gBattlerAttacker == sActor)
        return sTrial->setup != SETUP_NO_PROC;
    return result;
}

enum CancelerResult __real_DoAttackCanceler(void);
enum CancelerResult __wrap_DoAttackCanceler(void)
{
    if (sTrial && !(sSeen & (1u << gBattlerAttacker)))
    {
        bool32 actor = gBattlerAttacker == sActor;
        if ((!sSeen && actor) || gCurrentMove != (actor ? sTrial->move : MOVE_SPLASH))
            gConfuseErrors++;
        sSeen |= 1u << gBattlerAttacker;
        if (actor)
        {
            enum BattlerId target = GetOppositeBattler(sActor);
            struct BattlePokemon *mon = &gBattleMons[target];
            sInitialHP = mon->hp;
            sAttack = mon->statStages[STAT_ATK];
            if (sTrial->setup == SETUP_ALREADY)
                mon->volatiles.confusionTimer = 4;
            if (sTrial->setup == SETUP_SAFEGUARD || sTrial->setup == SETUP_GUARD_TEMPO)
            {
                gSideStatuses[GetBattlerSide(target)] |= SIDE_STATUS_SAFEGUARD;
                gSideTimers[GetBattlerSide(target)].safeguardTimer = 5;
            }
            if (sTrial->setup == SETUP_OWN_TEMPO || sTrial->setup == SETUP_GUARD_TEMPO)
                mon->ability = ABILITY_OWN_TEMPO;
            if (sTrial->setup == SETUP_SHIELD_DUST)
                mon->ability = ABILITY_SHIELD_DUST;
            if (sTrial->setup == SETUP_COVERT_CLOAK)
                mon->item = ITEM_COVERT_CLOAK;
        }
    }
    return __real_DoAttackCanceler();
}

void __real_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item);
void __wrap_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item)
{
    if (sTrial && battler == B_BATTLER_0)
    {
        if (sSeen)
        {
            struct BattlePokemon *other = &gBattleMons[GetOppositeBattler(sActor)];
            if (sSeen != 3 || !other->hp || gBattlerPartyIndexes[B_BATTLER_1] != 0)
                gConfuseErrors++;
            gConfuseState[0] = other->volatiles.confusionTimer;
            gConfuseState[1] = gBattleMons[sActor].pp[0];
            gConfuseState[2] = other->hp < sInitialHP;
            gConfuseState[3] = other->statStages[STAT_ATK] - sAttack;
            gConfuseComplete++;
        }
        else
        {
            gBattleMons[sActor].ability = ABILITY_NO_GUARD;
        }
    }
    __real_BtlController_EmitChooseAction(battler, buffer, action, item);
}

void __real_BtlController_EmitPrintString(enum BattlerId battler, u32 buffer, enum StringID id);
void __wrap_BtlController_EmitPrintString(enum BattlerId battler, u32 buffer, enum StringID id)
{
    if (sTrial && sSeen == 3 && gBattlerAttacker == sActor)
        for (u32 i = 0; i < ARRAY_COUNT(sMessages); i++)
            if (sMessages[i] == id)
                Observe(MESSAGE, i);
    __real_BtlController_EmitPrintString(battler, buffer, id);
}

void __real_BtlController_EmitMoveAnimation(enum BattlerId battler, u32 buffer, enum Move move,
                                           u8 turn, u16 power, s32 damage, u8 friendship, u8 hits);
void __wrap_BtlController_EmitMoveAnimation(enum BattlerId battler, u32 buffer, enum Move move,
                                           u8 turn, u16 power, s32 damage, u8 friendship, u8 hits)
{
    if (sTrial && battler == sActor && move == sTrial->move)
        Observe(MOVE_ANIM, 0);
    __real_BtlController_EmitMoveAnimation(battler, buffer, move, turn, power, damage, friendship, hits);
}

void __real_LaunchStatusAnimation(enum BattlerId battler, u8 animation);
void __wrap_LaunchStatusAnimation(enum BattlerId battler, u8 animation)
{
    if (sTrial && animation == B_ANIM_STATUS_CONFUSION)
    {
        if (battler != GetOppositeBattler(sActor))
            gConfuseErrors++;
        Observe(CONFUSION_ANIM, 0);
    }
    __real_LaunchStatusAnimation(battler, animation);
}

void __real_CreateAbilityPopUp(enum BattlerId battler, enum Ability ability, bool32 doubles);
void __wrap_CreateAbilityPopUp(enum BattlerId battler, enum Ability ability, bool32 doubles)
{
    if (sTrial && ability == ABILITY_OWN_TEMPO)
    {
        if (battler != GetOppositeBattler(sActor))
            gConfuseErrors++;
        Observe(OWN_TEMPO, 0);
    }
    __real_CreateAbilityPopUp(battler, ability, doubles);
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
    StartSleepTalkTestBattle(&sTrial->move, 1, sTrial->trainer, FALSE);
    struct Pokemon *actor = &gParties[sTrial->trainer ? B_TRAINER_OPPONENT_A : B_TRAINER_PLAYER][0];
    struct Pokemon *target = &gParties[sTrial->trainer ? B_TRAINER_PLAYER : B_TRAINER_OPPONENT_A][0];
    SetMonData(actor, MON_DATA_PP1, &(u8){10});
    SetMonData(actor, MON_DATA_STATUS, &(u32){0});
    // The shared menu setup leaves defenses at zero. Keep every target
    // alive with low offenses and explicit defenses.
    SetMonData(actor, MON_DATA_ATK, &(u16){1});
    SetMonData(actor, MON_DATA_SPATK, &(u16){1});
    SetMonData(target, MON_DATA_DEF, &(u16){125});
    SetMonData(target, MON_DATA_SPDEF, &(u16){85});
    gSaveBlock2Ptr->optionsBattleSceneOff = !sTrial->scenes;
}
