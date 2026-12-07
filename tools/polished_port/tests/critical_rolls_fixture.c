#include "global.h"
#include "battle.h"
#include "battle_controllers.h"
#include "battle_main.h"
#include "battle_move_resolution.h"
#include "battle_setup.h"
#include "battle_util.h"
#include "constants/battle_move_resolution.h"
#include "constants/battle_string_ids.h"
#include "constants/opponents.h"
#include "event_data.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "pokemon.h"
#include "save.h"
#include "tools/polished_port/tests/controlled_rng.h"
#include "tools/polished_port/tests/sleep_talk_fixture.h"

struct CriticalTrial
{
    enum Move move;
    enum Ability actorAbility, targetAbility;
    enum Item item;
    u8 first[5], second[5], friendship;
    bool8 trainer, affection, focus, protect, immune, flinch, substitute, accuracy, flying, underground;
};

static const struct CriticalTrial sTrials[] = {/* TRIALS */};
static const u16 sGroupEnds[] = {0, /* GROUP ENDS */};
static EWRAM_DATA const struct CriticalTrial *sTrial = NULL;
static EWRAM_DATA enum BattlerId sActor = 0;
static EWRAM_DATA u8 sGroup = 0, sSeen = 0;
static EWRAM_DATA bool8 sInitialized = FALSE;
static EWRAM_DATA u16 sTargetHP = 0;
EWRAM_DATA volatile u8 gCritErrors = 0, gCritComplete = 0;
EWRAM_DATA volatile u8 gCritDraws = 0, gCritEvents[5][6] = {};
EWRAM_DATA volatile u8 gCritStrikes = 0, gCritFlags[5] = {}, gCritMessages = 0;
EWRAM_DATA volatile u8 gCritHit = 0, gCritCounter = 0, gCritActorPP = 0, gCritTargetPP = 0;

// Isolate the critical command following an ordinary Stone Edge miss.
u32 __real_RandomWeightedArray(enum RandomTag tag, u32 sum, u32 n, const u16 *weights);
u32 __wrap_RandomWeightedArray(enum RandomTag tag, u32 sum, u32 n, const u16 *weights)
{
    if (sTrial && sTrial->accuracy && sSeen && gBattlerAttacker == sActor && tag == RNG_ACCURACY)
    {
        if (sum != 100 || n != 2 || weights[1] != 80)
            gCritErrors++;
        return FALSE;
    }
    return __real_RandomWeightedArray(tag, sum, n, weights);
}

// Supply the input bytes, then observe how far the production sampler advanced.
bool32 __real_PolishedCriticalChance(u32 numerator);
bool32 __wrap_PolishedCriticalChance(u32 numerator)
{
    if (!sTrial || !sSeen)
        return __real_PolishedCriticalChance(numerator);
    u32 n = gCritDraws;
    if (n >= ARRAY_COUNT(gCritEvents) || gBattlerAttacker != sActor || gCurrentMove != sTrial->move)
    {
        gCritErrors++;
        return __real_PolishedCriticalChance(numerator);
    }
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    rng_value_t expected = ControlledSeed(sTrial->first[n], sTrial->second[n]);
    gRngValue = expected;
    volatile u8 *event = gCritEvents[n];
    event[0] = numerator;
    event[1] = __real_PolishedCriticalChance(numerator);
    event[2] = RecordDraws(expected, ambient, &event[3], &gCritErrors);
    gCritDraws++;
    REG_IME = ime;
    return event[1];
}

s32 __real_CalculateMoveDamage(struct DamageContext *ctx);
s32 __wrap_CalculateMoveDamage(struct DamageContext *ctx)
{
    s32 damage = __real_CalculateMoveDamage(ctx);
    if (sTrial && sSeen && ctx->battlerAtk == sActor && ctx->move == sTrial->move)
    {
        if (gCritStrikes >= ARRAY_COUNT(gCritFlags) || damage <= 0
         || ctx->isCrit != gSpecialStatuses[ctx->battlerDef].criticalHit)
            gCritErrors++;
        else
            gCritFlags[gCritStrikes++] = ctx->isCrit;
    }
    return damage;
}

enum CancelerResult __real_DoAttackCanceler(void);
enum CancelerResult __wrap_DoAttackCanceler(void)
{
    if (sTrial && !(sSeen & (1u << gBattlerAttacker)))
    {
        bool32 actor = gBattlerAttacker == sActor;
        if ((!sSeen && !actor) || gCurrentMove != (actor ? sTrial->move : MOVE_SPLASH))
            gCritErrors++;
        sSeen |= 1u << gBattlerAttacker;
        if (actor)
        {
            enum BattlerId target = GetOppositeBattler(sActor);
            struct BattlePokemon *mon = &gBattleMons[target];
            sTargetHP = mon->hp;
            mon->types[0] = mon->types[1] = sTrial->immune ? TYPE_GHOST : TYPE_WATER;
            gBattleMons[sActor].statStages[STAT_ACC] = sTrial->accuracy ? DEFAULT_STAT_STAGE : MAX_STAT_STAGE;
            if (sTrial->flying)
                mon->volatiles.semiInvulnerable = STATE_ON_AIR;
            if (sTrial->underground)
                mon->volatiles.semiInvulnerable = STATE_UNDERGROUND;
            if (sTrial->focus)
                gBattleMons[sActor].volatiles.focusEnergy = TRUE;
            if (sTrial->protect)
                gProtectStructs[target].protected = PROTECT_NORMAL;
            if (sTrial->flinch)
                gBattleMons[sActor].volatiles.flinched = TRUE;
            if (sTrial->substitute)
            {
                mon->volatiles.substitute = TRUE;
                mon->volatiles.substituteHP = 100;
            }
        }
    }
    return __real_DoAttackCanceler();
}

void __real_BtlController_EmitPrintString(enum BattlerId battler, u32 buffer, enum StringID stringId);
void __wrap_BtlController_EmitPrintString(enum BattlerId battler, u32 buffer, enum StringID stringId)
{
    if (sTrial && stringId == STRINGID_CRITICALHIT)
        gCritMessages++;
    __real_BtlController_EmitPrintString(battler, buffer, stringId);
}

void __real_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item);
void __wrap_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item)
{
    if (sTrial && battler == B_BATTLER_0)
    {
        struct BattlePokemon *actor = &gBattleMons[sActor];
        struct BattlePokemon *target = &gBattleMons[GetOppositeBattler(sActor)];
        if (!sSeen)
        {
            actor->ability = sTrial->actorAbility;
            actor->item = sTrial->item;
            target->ability = sTrial->targetAbility;
            target->item = ITEM_NONE;
        }
        else
        {
            if (sSeen != 3 || !target->hp || gBattlerPartyIndexes[B_BATTLER_1] != 0)
                gCritErrors++;
            gCritHit = target->hp < sTargetHP ? 0 : target->volatiles.substitute && target->volatiles.substituteHP < 100 ? 1 : 2;
            gCritCounter = gPartyCriticalHits[0];
            gCritActorPP = actor->pp[0];
            gCritTargetPP = target->pp[0];
            gCritComplete++;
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
    StartSleepTalkTestBattle(&sTrial->move, 1, sTrial->trainer, TRUE);
    struct Pokemon *actor = &gParties[sTrial->trainer ? B_TRAINER_OPPONENT_A : B_TRAINER_PLAYER][0];
    struct Pokemon *target = &gParties[sTrial->trainer ? B_TRAINER_PLAYER : B_TRAINER_OPPONENT_A][0];
    SetMonData(actor, MON_DATA_PP1, &(u8){10});
    SetMonData(actor, MON_DATA_STATUS, &(u32){0});
    SetMonData(actor, MON_DATA_ATK, &(u16){1});
    SetMonData(actor, MON_DATA_SPATK, &(u16){1});
    SetMonData(actor, MON_DATA_FRIENDSHIP, &sTrial->friendship);
    SetMonData(target, MON_DATA_FRIENDSHIP, &(u8){0});
    SetMonData(target, MON_DATA_PP1, &(u8){10});
    if (sTrial->affection)
        FlagSet(FLAG_POLISHED_AFFECTION);
    else
        FlagClear(FLAG_POLISHED_AFFECTION);
}
