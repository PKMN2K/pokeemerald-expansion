#include "global.h"
#include "battle.h"
#include "battle_controllers.h"
#include "battle_main.h"
#include "battle_move_resolution.h"
#include "battle_setup.h"
#include "battle_util.h"
#include "constants/battle_move_resolution.h"
#include "constants/opponents.h"
#include "event_data.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "pokemon.h"
#include "save.h"
#include "tools/polished_port/tests/controlled_rng.h"
#include "tools/polished_port/tests/sleep_talk_fixture.h"

struct SurvivalTrial
{
    u32 seed;
    enum Move move;
    enum Ability actorAbility, targetAbility;
    enum Item item;
    u8 friendship, hp, maxHP, subHP, level;
    bool8 trainer, endure, disabled, protect, immune, flinch, sweep;
};

static const struct SurvivalTrial sTrials[] = {/* TRIALS */};
static const u32 sSweepSeeds[] = {/* SWEEP SEEDS */};
static const u16 sGroupEnds[] = {0, /* GROUP ENDS */};
static EWRAM_DATA const struct SurvivalTrial *sTrial = NULL;
static EWRAM_DATA enum BattlerId sActor = 0;
static EWRAM_DATA rng_value_t sStream = {};
static EWRAM_DATA u8 sGroup = 0, sSeen = 0;
static EWRAM_DATA bool8 sInitialized = FALSE;
static EWRAM_DATA MainCallback sResume = NULL;
EWRAM_DATA volatile u8 gSurvivalWaiting = 0;
EWRAM_DATA volatile u8 gSurvivalErrors = 0, gSurvivalComplete = 0, gSurvivalCount = 0;
// Each strike stores affection count and up to three bytes, Band count and byte,
// and the survival effect observed after the damage calculation.
EWRAM_DATA volatile u8 gSurvivalStrikes[2][7] = {};
EWRAM_DATA volatile u8 gSurvivalHP = 0, gSurvivalSub = 0, gSurvivalHeld = 0, gSurvivalPP[2] = {};

bool32 __real_PolishedAffectionEndures(u32 level);
bool32 __real_PolishedFocusBandActivates(void);

static bool32 SampleSurvival(bool32 band, u32 level)
{
    if (!sTrial || !sSeen || gBattlerAttacker != sActor || gCurrentMove != sTrial->move
     || gSurvivalCount >= ARRAY_COUNT(gSurvivalStrikes))
    {
        gSurvivalErrors++;
        return FALSE;
    }
    volatile u8 *strike = gSurvivalStrikes[gSurvivalCount];
    if (strike[4] || (!band && (strike[0] || level != sTrial->level)))
        gSurvivalErrors++;

    // Carry the production generator state across retries, fallback to Band
    // and the next strike. Only unrelated draws use the ambient stream.
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    rng_value_t before = sStream;
    gRngValue = before;
    bool32 passed = band ? __real_PolishedFocusBandActivates() : __real_PolishedAffectionEndures(level);
    sStream = gRngValue;
    volatile u8 bytes[3] = {};
    u8 count = RecordDraws(before, ambient, bytes, &gSurvivalErrors);
    REG_IME = ime;
    if (band)
    {
        strike[4] = count;
        strike[5] = bytes[0];
    }
    else
    {
        strike[0] = count;
        for (u32 i = 0; i < count; i++)
            strike[1 + i] = bytes[i];
    }
    return passed;
}

bool32 __wrap_PolishedAffectionEndures(u32 level)
{
    return SampleSurvival(FALSE, level);
}

bool32 __wrap_PolishedFocusBandActivates(void)
{
    return SampleSurvival(TRUE, 0);
}

s32 __real_CalculateMoveDamage(struct DamageContext *ctx);
s32 __wrap_CalculateMoveDamage(struct DamageContext *ctx)
{
    s32 damage = __real_CalculateMoveDamage(ctx);
    if (sTrial && sSeen && ctx->battlerAtk == sActor && ctx->move == sTrial->move)
    {
        if (gSurvivalCount >= ARRAY_COUNT(gSurvivalStrikes))
        {
            gSurvivalErrors++;
            return damage;
        }
        u32 flags = gBattleStruct->moveResultFlags[ctx->battlerDef];
        u8 effect = 0;
        if (flags & MOVE_RESULT_FOE_ENDURED)
            effect = 1;
        else if (flags & MOVE_RESULT_STURDIED)
            effect = 2;
        else if (flags & MOVE_RESULT_FOE_HUNG_ON)
            effect = gBattleMons[ctx->battlerDef].item == ITEM_FOCUS_BAND ? 3 : 4;
        else if (flags & MOVE_RESULT_FOE_ENDURED_AFFECTION)
            effect = 5;
        gSurvivalStrikes[gSurvivalCount++][6] = effect;
    }
    return damage;
}

enum CancelerResult __real_DoAttackCanceler(void);
enum CancelerResult __wrap_DoAttackCanceler(void)
{
    if (sTrial && !(sSeen & (1u << gBattlerAttacker)))
    {
        bool32 actor = gBattlerAttacker == sActor;
        enum Move other = sTrial->endure ? MOVE_ENDURE : MOVE_SPLASH;
        if ((!sSeen && actor == sTrial->endure) || gCurrentMove != (actor ? sTrial->move : other))
            gSurvivalErrors++;
        sSeen |= 1u << gBattlerAttacker;
        if (actor)
        {
            enum BattlerId target = GetOppositeBattler(sActor);
            struct BattlePokemon *mon = &gBattleMons[target];
            gBattleMons[sActor].attack = 200;
            gBattleMons[sActor].statStages[STAT_ACC] = MAX_STAT_STAGE;
            mon->defense = 10;
            mon->types[0] = mon->types[1] = sTrial->immune ? TYPE_GHOST : TYPE_WATER;
            if (sTrial->protect)
                gProtectStructs[target].protected = PROTECT_NORMAL;
            if (sTrial->flinch)
                gBattleMons[sActor].volatiles.flinched = TRUE;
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
    struct BattlePokemon *target = &gBattleMons[GetOppositeBattler(sActor)];
    if (sSeen != (target->hp ? 3 : 1u << sActor) || gBattlerPartyIndexes[B_BATTLER_1]
     || (target->item != ITEM_NONE && target->item != sTrial->item))
        gSurvivalErrors++;
    gSurvivalHP = target->hp;
    gSurvivalSub = target->volatiles.substitute ? target->volatiles.substituteHP : 0;
    gSurvivalHeld = target->item != ITEM_NONE;
    gSurvivalPP[0] = gBattleMons[sActor].pp[0];
    gSurvivalPP[1] = target->pp[0];
    gSurvivalComplete++;
}

void __real_BtlController_EmitSetMonData(enum BattlerId, u32, u8, u8, u8, void *);
void __wrap_BtlController_EmitSetMonData(enum BattlerId battler, u32 buffer, u8 request, u8 mon, u8 size, void *data)
{
    // Preserve the knockout before the engine replaces the target or exits.
    if (sTrial && sSeen && !gSurvivalComplete && battler == GetOppositeBattler(sActor)
     && request == REQUEST_HP_BATTLE && !gBattleMons[battler].hp)
        RecordResult();
    __real_BtlController_EmitSetMonData(battler, buffer, request, mon, size, data);
}

// All 256 cases in a sweep use the same parties and menu. Fork that state
// just before accepting player input, then resume the original battle callback.
static void ChooseSweepSeed(void)
{
    u32 n = SleepTestTrialIndex(gMain.newKeys);
    if (n && n <= ARRAY_COUNT(sSweepSeeds))
    {
        sStream = LocalRandomSeed(sSweepSeeds[n - 1]);
        gSurvivalWaiting = FALSE;
        gMain.callback1 = sResume;
    }
}

void __real_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item);
void __wrap_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item)
{
    if (sTrial && battler == B_BATTLER_0)
    {
        if (!sSeen)
        {
            struct BattlePokemon *target = &gBattleMons[GetOppositeBattler(sActor)];
            gBattleMons[sActor].ability = sTrial->actorAbility;
            gBattleMons[sActor].item = ITEM_NONE;
            target->ability = sTrial->targetAbility;
            target->item = sTrial->item;
            if (sTrial->sweep)
            {
                sResume = gMain.callback1;
                gMain.callback1 = ChooseSweepSeed;
                gSurvivalWaiting = TRUE;
            }
        }
        else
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
    sStream = LocalRandomSeed(sTrial->seed);
    StartSleepTalkTestBattle(&sTrial->move, 1, sTrial->trainer, TRUE);
    gPartiesCount[B_TRAINER_OPPONENT_A] = 1;
    struct Pokemon *actor = &gParties[sTrial->trainer ? B_TRAINER_OPPONENT_A : B_TRAINER_PLAYER][0];
    struct Pokemon *target = &gParties[sTrial->trainer ? B_TRAINER_PLAYER : B_TRAINER_OPPONENT_A][0];
    SetMonData(actor, MON_DATA_PP1, &(u8){10});
    SetMonData(actor, MON_DATA_STATUS, &(u32){0});
    SetMonData(actor, MON_DATA_FRIENDSHIP, &(u8){0});
    SetMonMoveSlot(target, sTrial->endure ? MOVE_ENDURE : MOVE_SPLASH, 0);
    SetMonData(target, MON_DATA_PP1, &(u8){10});
    SetMonData(target, MON_DATA_HP, &(u16){sTrial->hp});
    SetMonData(target, MON_DATA_MAX_HP, &(u16){sTrial->maxHP});
    SetMonData(target, MON_DATA_FRIENDSHIP, &sTrial->friendship);
    SetMonData(target, MON_DATA_HELD_ITEM, &sTrial->item);
    if (sTrial->disabled)
        FlagClear(FLAG_POLISHED_AFFECTION);
    else
        FlagSet(FLAG_POLISHED_AFFECTION);
}
