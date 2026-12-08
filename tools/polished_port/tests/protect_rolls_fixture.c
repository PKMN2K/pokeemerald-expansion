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
#include "random.h"
#include "save.h"
#include "tools/polished_port/tests/sleep_talk_fixture.h"

struct ProtectTrial
{
    enum Move move, other;
    u8 prior;
    bool8 trainer, last, flinch;
    u32 seeds[9];
};

static const struct ProtectTrial sTrials[] = {/* TRIALS */};
static const u16 sGroupEnds[] = {0, /* GROUP ENDS */};
static EWRAM_DATA const struct ProtectTrial *sTrial = NULL;
static EWRAM_DATA enum BattlerId sActor = 0;
static EWRAM_DATA bool8 sInitialized = FALSE;
static EWRAM_DATA u8 sGroup = 0, sSeen = 0, sCalls = 0;
EWRAM_DATA volatile u8 gProtectErrors = 0, gProtectTurns = 0;
EWRAM_DATA volatile u8 gProtectDraws = 0, gProtectBytes[8] = {};
EWRAM_DATA volatile u8 gProtectEffect = 0, gProtectChain = 0, gProtectHP = 0, gProtectPP[2] = {};

bool32 __real_PolishedProtectChance(u32 priorSuccesses);
bool32 __wrap_PolishedProtectChance(u32 priorSuccesses)
{
    if (!sTrial || gBattlerAttacker != sActor)
        return __real_PolishedProtectChance(priorSuccesses);
    if (++sCalls != 1 || gCurrentMove != sTrial->move || gProtectTurns >= ARRAY_COUNT(sTrial->seeds))
    {
        gProtectErrors++;
        return FALSE;
    }

    // Seed once for the entire attempt. Compare the resulting generator state
    // against a shadow stream, including all retries and any early exit.
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    rng_value_t shadow = LocalRandomSeed(sTrial->seeds[gProtectTurns]);
    gRngValue = shadow;
    bool32 success = __real_PolishedProtectChance(priorSuccesses);
    while (gProtectDraws < ARRAY_COUNT(gProtectBytes) && memcmp(&shadow, &gRngValue, sizeof(shadow)))
    {
        gProtectBytes[gProtectDraws++] = LocalRandom(&shadow) & 0xff;
        LocalRandom(&ambient);
    }
    if (memcmp(&shadow, &gRngValue, sizeof(shadow)))
        gProtectErrors++;
    gRngValue = ambient;
    REG_IME = ime;
    return success;
}

enum CancelerResult __real_DoAttackCanceler(void);
enum CancelerResult __wrap_DoAttackCanceler(void)
{
    if (sTrial && !(sSeen & (1u << gBattlerAttacker)))
    {
        bool32 actor = gBattlerAttacker == sActor;
        if (!sSeen)
        {
            sCalls = 0;
            gProtectDraws = 0;
            gProtectEffect = 0;
        }
        if ((!sSeen && actor == sTrial->last) || gCurrentMove != (actor ? sTrial->move : sTrial->other))
            gProtectErrors++;
        sSeen |= 1u << gBattlerAttacker;
        if (actor && sTrial->flinch)
            gBattleMons[sActor].volatiles.flinched = TRUE;
        if (!actor)
        {
            if (gProtectStructs[sActor].protected == PROTECT_NORMAL)
                gProtectEffect |= 1;
            if (gBattleMons[sActor].volatiles.endured)
                gProtectEffect |= 2;
        }
    }
    return __real_DoAttackCanceler();
}

void __real_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item);
void __wrap_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item)
{
    if (sTrial && battler == B_BATTLER_0)
    {
        struct BattlePokemon *actor = &gBattleMons[sActor];
        struct BattlePokemon *target = &gBattleMons[GetOppositeBattler(sActor)];
        if (!sSeen && !gProtectTurns)
        {
            actor->ability = target->ability = ABILITY_NO_GUARD;
            actor->item = target->item = ITEM_NONE;
            actor->volatiles.consecutiveMoveUses = sTrial->prior;
        }
        else
        {
            bool32 attempted = !sTrial->flinch && !sTrial->last && sTrial->move != MOVE_SPLASH;
            if (sSeen != 3 || sCalls != attempted)
                gProtectErrors++;
            gProtectChain = actor->volatiles.consecutiveMoveUses;
            gProtectHP = actor->hp;
            gProtectPP[0] = actor->pp[0];
            gProtectPP[1] = target->pp[0];
            gProtectTurns++;
            sSeen = 0;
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
    StartSleepTalkTestBattle(&sTrial->move, 1, sTrial->trainer, !sTrial->last);
    gPartiesCount[B_TRAINER_OPPONENT_A] = 1;
    struct Pokemon *actor = &gParties[sTrial->trainer ? B_TRAINER_OPPONENT_A : B_TRAINER_PLAYER][0];
    struct Pokemon *target = &gParties[sTrial->trainer ? B_TRAINER_PLAYER : B_TRAINER_OPPONENT_A][0];
    SetMonData(actor, MON_DATA_PP1, &(u8){10});
    SetMonData(actor, MON_DATA_STATUS, &(u32){0});
    if (sTrial->other == MOVE_SEISMIC_TOSS)
        SetMonData(actor, MON_DATA_HP, &(u16){20});
    SetMonMoveSlot(target, sTrial->other, 0);
    SetMonData(target, MON_DATA_PP1, &(u8){10});
}
