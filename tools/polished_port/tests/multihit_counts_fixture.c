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

struct CountTrial
{
    enum Move move;
    enum Type targetType;
    u8 first, second;
    bool8 trainer, skill, dice, unnerve, protect, flinch;
};

static const struct CountTrial sTrials[] = {/* TRIALS */};
static const u16 sGroupEnds[] = {0, /* GROUP ENDS */};
static EWRAM_DATA const struct CountTrial *sTrial = NULL;
static EWRAM_DATA enum BattlerId sActor = 0;
static EWRAM_DATA u8 sGroup = 0, sSeen = 0;
static EWRAM_DATA bool8 sInitialized = FALSE;
static EWRAM_DATA u16 sTargetHP = 0;
EWRAM_DATA volatile u8 gCountErrors = 0, gCountComplete = 0;
EWRAM_DATA volatile u8 gCountDraws = 0, gCountBytes[3] = {};
EWRAM_DATA volatile u8 gCountPlanned = 0, gCountStrikes = 0, gCountMessage = 0;
EWRAM_DATA volatile u8 gCountActorPP = 0, gCountTargetPP = 0;

u32 __real_PolishedMultiHitSlot(bool32 loadedDice);
u32 __wrap_PolishedMultiHitSlot(bool32 loadedDice)
{
    if (!sTrial)
        return __real_PolishedMultiHitSlot(loadedDice);
    if (gBattlerAttacker != sActor || gCurrentMove != sTrial->move || gCountDraws || gCountPlanned
     || loadedDice != sTrial->dice || sTrial->skill)
        gCountErrors++;
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    rng_value_t expected = ControlledSeed(sTrial->first, sTrial->second);
    gRngValue = expected;
    u32 slot = __real_PolishedMultiHitSlot(loadedDice);
    gCountDraws = RecordDraws(expected, ambient, gCountBytes, &gCountErrors);
    REG_IME = ime;
    return slot;
}

enum CancelerResult __real_DoAttackCanceler(void);
enum CancelerResult __wrap_DoAttackCanceler(void)
{
    if (sTrial && !(sSeen & (1u << gBattlerAttacker)))
    {
        bool32 actor = gBattlerAttacker == sActor;
        if ((!sSeen && !actor) || gCurrentMove != (actor ? sTrial->move : MOVE_SPLASH))
            gCountErrors++;
        sSeen |= 1u << gBattlerAttacker;
        if (actor)
        {
            enum BattlerId target = GetOppositeBattler(sActor);
            sTargetHP = gBattleMons[target].hp;
            gBattleMons[target].types[0] = gBattleMons[target].types[1] = sTrial->targetType;
            gBattleMons[sActor].statStages[STAT_ACC] = MAX_STAT_STAGE;
            if (sTrial->protect)
                gProtectStructs[target].protected = PROTECT_NORMAL;
            if (sTrial->flinch)
                gBattleMons[sActor].volatiles.flinched = TRUE;
        }
    }
    return __real_DoAttackCanceler();
}

// Observe the count at entry to target checks, even if the move is blocked.
enum MoveTarget __real_GetBattlerMoveTargetType(enum BattlerId battler, enum Move move);
enum MoveTarget __wrap_GetBattlerMoveTargetType(enum BattlerId battler, enum Move move)
{
    if (sTrial && battler == sActor && move == sTrial->move && !gCountPlanned
     && gBattleStruct->eventState.atkCanceler == CANCELER_MULTIHIT_MOVES)
        gCountPlanned = gMultiHitCounter;
    return __real_GetBattlerMoveTargetType(battler, move);
}

void __real_BtlController_EmitHealthBarUpdate(enum BattlerId battler, u32 buffer, u16 hpValue);
void __wrap_BtlController_EmitHealthBarUpdate(enum BattlerId battler, u32 buffer, u16 hpValue)
{
    if (sTrial && battler == GetOppositeBattler(sActor))
    {
        if (!hpValue || hpValue >= sTargetHP || gBattleMons[battler].hp != sTargetHP
         || gMultiHitCounter + gCountStrikes != gCountPlanned)
            gCountErrors++;
        sTargetHP -= hpValue;
        gCountStrikes++;
    }
    __real_BtlController_EmitHealthBarUpdate(battler, buffer, hpValue);
}

void __real_BtlController_EmitPrintString(enum BattlerId battler, u32 buffer, enum StringID stringId);
void __wrap_BtlController_EmitPrintString(enum BattlerId battler, u32 buffer, enum StringID stringId)
{
    if (sTrial && stringId == STRINGID_POLISHED_HIT_TIMES)
    {
        if (gCountMessage || !gBattleTextBuff1[4])
            gCountErrors++;
        gCountMessage = gBattleTextBuff1[4];
    }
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
            actor->ability = sTrial->skill ? ABILITY_SKILL_LINK : ABILITY_NO_GUARD;
            actor->item = sTrial->dice ? ITEM_LOADED_DICE : ITEM_NONE;
            target->ability = sTrial->unnerve ? ABILITY_UNNERVE : ABILITY_BATTLE_ARMOR;
            target->item = ITEM_NONE;
        }
        else
        {
            if (sSeen != 3 || target->hp != sTargetHP || gMultiHitCounter || gSpecialStatuses[sActor].multiHitOn)
                gCountErrors++;
            gCountActorPP = actor->pp[0];
            gCountTargetPP = target->pp[0];
            gCountComplete++;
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
    SetMonData(target, MON_DATA_PP1, &(u8){10});
    SetMonData(target, MON_DATA_DEF, &(u16){125});
}
