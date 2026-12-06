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
       SETUP_SUBSTITUTE, SETUP_BROKEN, SETUP_SAFEGUARD };
struct EffectTrial
{
    enum Move move;
    u8 setup, trainer, self, first, second;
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
EWRAM_DATA volatile u8 gEffectComplete = 0, gEffectPP = 0, gEffectHitSub = 0;

bool32 __real_PolishedEffectChance(enum RandomTag tag, u32 chance);
bool32 __wrap_PolishedEffectChance(enum RandomTag tag, u32 chance)
{
    if (!sTrial)
        return __real_PolishedEffectChance(tag, chance);
    if (tag != RNG_SECONDARY_EFFECT || gBattlerAttacker != sActor || gEffectDraws || chance > 200)
        gEffectErrors++;
    gEffectThreshold = chance;
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    // The second SFC32 result uses 9 * c. Its inverse modulo 256 is 57.
    // The known seed supplies FF FF 02 for two consecutive rejections.
    rng_value_t expected = {.a = 0x7a000000 | ((u32)sTrial->first << 16),
                            .c = (u32)(u8)(57 * sTrial->second) << 16, .ctr = 1};
    if (sTrial->second == 255)
        expected = LocalRandomSeed(29903771);
    gRngValue = expected;
    bool32 passed = __real_PolishedEffectChance(tag, chance);
    while (gEffectDraws < ARRAY_COUNT(gEffectBytes) && memcmp(&expected, &gRngValue, sizeof(expected)))
    {
        gEffectBytes[gEffectDraws++] = LocalRandom(&expected) & 0xff;
        LocalRandom(&ambient);
    }
    if (!gEffectDraws || memcmp(&expected, &gRngValue, sizeof(expected)))
        gEffectErrors++;
    gRngValue = ambient;
    REG_IME = ime;
    gEffectPassed = passed;
    return passed;
}

void __real_SetMoveEffect(struct BattleCalcValues *cv, struct SetEffect *se);
void __wrap_SetMoveEffect(struct BattleCalcValues *cv, struct SetEffect *se)
{
    if (sTrial && cv->battlerAtk == sActor && se->additionalEffect && !se->primary)
    {
        if (cv->move != sTrial->move || se->effectBattler != (sTrial->self ? sActor : GetOppositeBattler(sActor)))
            gEffectErrors++;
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
            mon->types[0] = mon->types[1] = TYPE_WATER;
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
            gEffectHitSub = target->hp == sInitialHP;
            if (gEffectHitSub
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
}
