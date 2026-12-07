#include "global.h"
#include "battle.h"
#include "battle_controllers.h"
#include "battle_main.h"
#include "battle_move_resolution.h"
#include "battle_set_effect.h"
#include "battle_setup.h"
#include "battle_util.h"
#include "constants/opponents.h"
#include "event_data.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "pokemon.h"
#include "random.h"
#include "save.h"
#include "tools/polished_port/tests/sleep_talk_fixture.h"

struct FlinchTrial
{
    enum Move move;
    enum Ability actorAbility, targetAbility;
    enum Item actorItem, targetItem;
    u8 first[5], second, subHP;
    bool8 trainer, late, protect, attackerKO, targetKO;
};

static const struct FlinchTrial sTrials[] = {/* TRIALS */};
static const u16 sGroupEnds[] = {0, /* GROUP ENDS */};
static EWRAM_DATA const struct FlinchTrial *sTrial = NULL;
static EWRAM_DATA enum BattlerId sActor = 0;
static EWRAM_DATA u8 sGroup = 0, sSeen = 0;
static EWRAM_DATA bool8 sInitialized = FALSE;
static EWRAM_DATA u16 sActorHP = 0, sTargetHP = 0;
EWRAM_DATA volatile u8 gFlinchErrors = 0, gFlinchComplete = 0, gFlinchCount = 0;
EWRAM_DATA volatile u8 gFlinchEvents[5][6] = {};
EWRAM_DATA volatile u8 gFlinchActorPP = 0, gFlinchTargetPP = 0, gFlinchHit = 0;
EWRAM_DATA volatile u8 gFlinchSpeed = 0, gFlinchRecoil = 0, gFlinchPending = 0;

static rng_value_t ControlledSeed(u8 first, u8 second)
{
    // The second SFC32 result uses 9 * c. Its inverse modulo 256 is 57.
    // The known seed supplies FF FF 02 for two consecutive rejections.
    if (second == 255)
        return LocalRandomSeed(29903771);
    return (rng_value_t){.a = 0x7a000000 | ((u32)first << 16),
                         .c = (u32)(u8)(57 * second) << 16, .ctr = 1};
}

bool32 __real_PolishedEffectChance(enum RandomTag tag, u32 chance);
bool32 __wrap_PolishedEffectChance(enum RandomTag tag, u32 chance)
{
    if (!sTrial || (tag != RNG_STENCH && tag != RNG_HOLD_EFFECT_FLINCH))
        return __real_PolishedEffectChance(tag, chance);
    if (gBattlerAttacker != sActor || gCurrentMove != sTrial->move || gFlinchCount >= ARRAY_COUNT(gFlinchEvents)
     || (tag == RNG_STENCH) != (sTrial->actorAbility == ABILITY_STENCH))
    {
        gFlinchErrors++;
        return __real_PolishedEffectChance(tag, chance);
    }
    // Measure consumption against a shadow copy of the production stream.
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    rng_value_t expected = ControlledSeed(sTrial->first[gFlinchCount], sTrial->second);
    gRngValue = expected;
    volatile u8 *event = gFlinchEvents[gFlinchCount++];
    event[0] = chance;
    event[1] = __real_PolishedEffectChance(tag, chance);
    u32 count = 0;
    while (count < 3 && memcmp(&expected, &gRngValue, sizeof(expected)))
    {
        event[3 + count++] = LocalRandom(&expected) & 0xff;
        LocalRandom(&ambient);
    }
    if (count == 0 || memcmp(&expected, &gRngValue, sizeof(expected)))
        gFlinchErrors++;
    event[2] = count;
    gRngValue = ambient;
    REG_IME = ime;
    return event[1];
}

enum CancelerResult __real_DoAttackCanceler(void);
enum CancelerResult __wrap_DoAttackCanceler(void)
{
    if (sTrial && !(sSeen & (1u << gBattlerAttacker)))
    {
        bool32 actor = gBattlerAttacker == sActor;
        if ((!sSeen && actor == sTrial->late) || gCurrentMove != (actor ? sTrial->move : MOVE_SPLASH))
            gFlinchErrors++;
        sSeen |= 1u << gBattlerAttacker;
        if (actor)
        {
            enum BattlerId target = GetOppositeBattler(sActor);
            struct BattlePokemon *mon = &gBattleMons[target];
            sActorHP = gBattleMons[sActor].hp;
            sTargetHP = mon->hp;
            gBattleMons[sActor].statStages[STAT_ACC] = MAX_STAT_STAGE;
            mon->types[0] = mon->types[1] = TYPE_WATER;
            if (sTrial->protect)
                gProtectStructs[target].protected = PROTECT_NORMAL;
            if (sTrial->subHP)
            {
                mon->volatiles.substitute = TRUE;
                mon->volatiles.substituteHP = sTrial->subHP;
            }
        }
    }
    return __real_DoAttackCanceler();
}

static void RecordResult(void)
{
    struct BattlePokemon *actor = &gBattleMons[sActor];
    struct BattlePokemon *target = &gBattleMons[GetOppositeBattler(sActor)];
    if (sSeen != (sTrial->attackerKO || sTrial->targetKO ? 1u << sActor : 3)
     || gBattlerPartyIndexes[B_BATTLER_1] != 0 || (target->hp == 0) != sTrial->targetKO
     || (actor->hp == 0) != sTrial->attackerKO)
        gFlinchErrors++;
    gFlinchActorPP = actor->pp[0];
    gFlinchTargetPP = target->pp[0];
    gFlinchSpeed = target->statStages[STAT_SPEED] - DEFAULT_STAT_STAGE;
    gFlinchRecoil = actor->hp < sActorHP;
    gFlinchPending = target->volatiles.flinched;
    if (target->hp == sTargetHP)
    {
        if (sTrial->protect)
            gFlinchHit = 2;
        else if ((sTrial->subHP == 1 && !target->volatiles.substitute)
              || (sTrial->subHP == 100 && target->volatiles.substitute && target->volatiles.substituteHP < 100))
            gFlinchHit = 1;
        else
            gFlinchErrors++;
    }
    gFlinchComplete++;
}

void __real_TryPolishedPostHitFlinch(const struct BattleCalcValues *cv);
void __wrap_TryPolishedPostHitFlinch(const struct BattleCalcValues *cv)
{
    __real_TryPolishedPostHitFlinch(cv);
    if (sTrial && cv->battlerAtk == sActor)
    {
        if (gFlinchCount && gFlinchEvents[gFlinchCount - 1][1] && !gBattleMons[cv->battlerDef].volatiles.flinched)
            gFlinchErrors++;
        // Observe the same point as the cartridge before faint processing.
        if (sTrial->attackerKO || sTrial->targetKO)
            RecordResult();
    }
}

void __real_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item);
void __wrap_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item)
{
    if (sTrial && battler == B_BATTLER_0)
    {
        if (!sSeen)
        {
            struct BattlePokemon *actor = &gBattleMons[sActor];
            struct BattlePokemon *target = &gBattleMons[GetOppositeBattler(sActor)];
            actor->ability = sTrial->actorAbility;
            target->ability = sTrial->targetAbility;
            actor->item = sTrial->actorItem;
            target->item = sTrial->targetItem;
        }
        else if (!sTrial->attackerKO && !sTrial->targetKO)
            RecordResult();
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
    StartSleepTalkTestBattle(&sTrial->move, 1, sTrial->trainer, !sTrial->late);
    struct Pokemon *actor = &gParties[sTrial->trainer ? B_TRAINER_OPPONENT_A : B_TRAINER_PLAYER][0];
    struct Pokemon *target = &gParties[sTrial->trainer ? B_TRAINER_PLAYER : B_TRAINER_OPPONENT_A][0];
    SetMonData(actor, MON_DATA_PP1, &(u8){10});
    SetMonData(target, MON_DATA_PP1, &(u8){10});
    if (sTrial->attackerKO)
        SetMonData(actor, MON_DATA_HP, &(u16){1});
    if (sTrial->targetKO)
        SetMonData(target, MON_DATA_HP, &(u16){1});
    SetMonData(actor, MON_DATA_STATUS, &(u32){0});
    // The shared menu setup leaves defenses at zero. Keep every target
    // alive with low offenses and explicit defenses.
    SetMonData(actor, MON_DATA_ATK, &(u16){1});
    SetMonData(actor, MON_DATA_SPATK, &(u16){1});
    SetMonData(target, MON_DATA_DEF, &(u16){125});
    SetMonData(target, MON_DATA_SPDEF, &(u16){85});
}
