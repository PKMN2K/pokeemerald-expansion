#include "global.h"
#include "battle.h"
#include "battle_controllers.h"
#include "battle_main.h"
#include "battle_move_resolution.h"
#include "battle_set_effect.h"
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

enum { SETUP_NORMAL, SETUP_GRACE, SETUP_SHEER_FORCE, SETUP_SHIELD_DUST, SETUP_COVERT_CLOAK,
       SETUP_SUBSTITUTE, SETUP_BROKEN, SETUP_SAFEGUARD, SETUP_FROZEN, SETUP_SYNCHRONIZE,
       SETUP_TYPE_IMMUNE, SETUP_ABILITY_IMMUNE, SETUP_GHOST, SETUP_PROTECT };
struct EffectTrial
{
    enum Move move;
    u8 setup, trainer, self, first, second;
    u8 tri, statusFirst, statusSecond, immunityIndex;
};
static const struct EffectTrial sTrials[] = {/* TRIALS */};
static const u16 sGroupEnds[] = {0, /* GROUP ENDS */};
static EWRAM_DATA const struct EffectTrial *sTrial = NULL;
static EWRAM_DATA enum BattlerId sActor = 0;
static EWRAM_DATA u8 sGroup = 0, sSeen = 0;
static EWRAM_DATA bool8 sInitialized = FALSE;
static EWRAM_DATA u16 sInitialHP = 0;
EWRAM_DATA volatile u8 gEffectErrors = 0, gEffectDraws = 0, gEffectBytes[3] = {};
EWRAM_DATA volatile u8 gEffectThreshold = 0, gEffectPassed = 0, gEffectDispatched = 0;
EWRAM_DATA volatile u8 gEffectComplete = 0, gEffectPP = 0, gEffectHit = 0;

EWRAM_DATA volatile u8 gStatusDraws = 0, gStatusBytes[3] = {}, gStatusIndex = 0;
EWRAM_DATA volatile u32 gTargetStatus = 0, gUserStatus = 0;

static rng_value_t ControlledSeed(u8 first, u8 second)
{
    // The second SFC32 result uses 9 * c. Its inverse modulo 256 is 57.
    // The known seed supplies FF FF 02 for two consecutive rejections.
    if (second == 255)
        return LocalRandomSeed(29903771);
    return (rng_value_t){.a = 0x7a000000 | ((u32)first << 16),
                         .c = (u32)(u8)(57 * second) << 16, .ctr = 1};
}

static u8 RecordDraws(rng_value_t expected, rng_value_t ambient, volatile u8 *bytes)
{
    u8 count = 0;
    while (count < 3 && memcmp(&expected, &gRngValue, sizeof(expected)))
    {
        bytes[count++] = LocalRandom(&expected) & 0xff;
        LocalRandom(&ambient);
    }
    if (!count || memcmp(&expected, &gRngValue, sizeof(expected)))
        gEffectErrors++;
    gRngValue = ambient;
    return count;
}

bool32 __real_PolishedEffectChance(enum RandomTag tag, u32 chance);
bool32 __wrap_PolishedEffectChance(enum RandomTag tag, u32 chance)
{
    if (!sTrial)
        return __real_PolishedEffectChance(tag, chance);
    if (tag != RNG_SECONDARY_EFFECT || gBattlerAttacker != sActor || gEffectDraws || gStatusDraws || chance > 200)
        gEffectErrors++;
    gEffectThreshold = chance;
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    rng_value_t expected = ControlledSeed(sTrial->first, sTrial->second);
    gRngValue = expected;
    bool32 passed = __real_PolishedEffectChance(tag, chance);
    gEffectDraws = RecordDraws(expected, ambient, gEffectBytes);
    REG_IME = ime;
    gEffectPassed = passed;
    return passed;
}

u32 __real_PolishedTriAttackIndex(void);
u32 __wrap_PolishedTriAttackIndex(void)
{
    if (!sTrial || !sTrial->tri)
        return __real_PolishedTriAttackIndex();
    if (gCurrentMove != MOVE_TRI_ATTACK || gBattlerAttacker != sActor || gStatusDraws || gEffectDispatched)
        gEffectErrors++;
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    rng_value_t expected = ControlledSeed(sTrial->statusFirst, sTrial->statusSecond);
    gRngValue = expected;
    u32 index = __real_PolishedTriAttackIndex();
    gStatusDraws = RecordDraws(expected, ambient, gStatusBytes);
    REG_IME = ime;
    if (index >= 3)
        gEffectErrors++;
    gStatusIndex = index;
    return index;
}

void __real_SetMoveEffect(struct BattleCalcValues *cv, struct SetEffect *se);
void __wrap_SetMoveEffect(struct BattleCalcValues *cv, struct SetEffect *se)
{
    if (sTrial && cv->battlerAtk == sActor && se->additionalEffect && !se->primary)
    {
        if (cv->move != sTrial->move || se->effectBattler != (sTrial->self ? sActor : GetOppositeBattler(sActor)))
            gEffectErrors++;
        if (sTrial->tri)
        {
            static const enum MoveEffect statuses[] = {MOVE_EFFECT_PARALYSIS, MOVE_EFFECT_FREEZE, MOVE_EFFECT_BURN};
            if (!gStatusDraws || gStatusIndex >= ARRAY_COUNT(statuses) || se->moveEffect != statuses[gStatusIndex])
                gEffectErrors++;
        }
        gEffectDispatched++;
    }
    __real_SetMoveEffect(cv, se);
}

enum CancelerResult __real_DoAttackCanceler(void);
enum CancelerResult __wrap_DoAttackCanceler(void)
{
    if (sTrial && !(sSeen & (1u << gBattlerAttacker)))
    {
        bool32 actor = gBattlerAttacker == sActor;
        if ((!sSeen && actor) || gCurrentMove != (actor ? sTrial->move : MOVE_SPLASH))
            gEffectErrors++;
        sSeen |= 1u << gBattlerAttacker;
        if (actor)
        {
            enum BattlerId target = GetOppositeBattler(sActor);
            struct BattlePokemon *mon = &gBattleMons[target];
            sInitialHP = mon->hp;
            static const enum Type immuneTypes[] = {TYPE_ELECTRIC, TYPE_ICE, TYPE_FIRE};
            enum Type type = sTrial->setup == SETUP_GHOST ? TYPE_GHOST : TYPE_WATER;
            if (sTrial->setup == SETUP_TYPE_IMMUNE)
                type = immuneTypes[sTrial->immunityIndex];
            mon->types[0] = mon->types[1] = type;
            if (sTrial->setup == SETUP_PROTECT)
                gProtectStructs[target].protected = PROTECT_NORMAL;
            if (sTrial->setup == SETUP_FROZEN)
                mon->status1 = STATUS1_FREEZE;
            if (sTrial->setup == SETUP_SUBSTITUTE || sTrial->setup == SETUP_BROKEN)
            {
                mon->volatiles.substitute = TRUE;
                mon->volatiles.substituteHP = sTrial->setup == SETUP_BROKEN ? 1 : 100;
            }
            if (sTrial->setup == SETUP_SAFEGUARD)
            {
                gSideStatuses[GetBattlerSide(target)] |= SIDE_STATUS_SAFEGUARD;
                gSideTimers[GetBattlerSide(target)].safeguardTimer = 5;
            }
        }
    }
    return __real_DoAttackCanceler();
}

void __real_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item);
void __wrap_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item)
{
    if (sTrial && battler == B_BATTLER_0)
    {
        struct BattlePokemon *user = &gBattleMons[sActor];
        struct BattlePokemon *target = &gBattleMons[GetOppositeBattler(sActor)];
        if (sSeen)
        {
            if (sSeen != 3 || !target->hp || gBattlerPartyIndexes[B_BATTLER_1] != 0 || gEffectPassed != gEffectDispatched)
                gEffectErrors++;
            gEffectPP = user->pp[0];
            gEffectHit = target->hp == sInitialHP;
            gUserStatus = user->status1;
            gTargetStatus = target->status1;
            if (sTrial->setup == SETUP_GHOST || sTrial->setup == SETUP_PROTECT)
            {
                if (target->hp != sInitialHP)
                    gEffectErrors++;
                gEffectHit = 2;
            }
            else if (gEffectHit
             && !(sTrial->setup == SETUP_BROKEN && !target->volatiles.substitute)
             && !(sTrial->setup == SETUP_SUBSTITUTE && target->volatiles.substitute && target->volatiles.substituteHP < 100))
                gEffectErrors++;
            gEffectComplete++;
        }
        else
        {
            user->ability = ABILITY_NO_GUARD;
            target->ability = ABILITY_REGENERATOR;
            if (sTrial->setup == SETUP_GRACE || sTrial->setup == SETUP_SHEER_FORCE)
            {
                user->ability = sTrial->setup == SETUP_GRACE ? ABILITY_SERENE_GRACE : ABILITY_SHEER_FORCE;
                target->ability = ABILITY_NO_GUARD;
            }
            if (sTrial->setup == SETUP_SHIELD_DUST)
                target->ability = ABILITY_SHIELD_DUST;
            if (sTrial->setup == SETUP_SYNCHRONIZE)
                target->ability = ABILITY_SYNCHRONIZE;
            if (sTrial->setup == SETUP_ABILITY_IMMUNE)
            {
                static const enum Ability abilities[] = {ABILITY_LIMBER, ABILITY_MAGMA_ARMOR, ABILITY_WATER_VEIL};
                target->ability = abilities[sTrial->immunityIndex];
            }
            target->item = sTrial->setup == SETUP_COVERT_CLOAK ? ITEM_COVERT_CLOAK : ITEM_NONE;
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
}
