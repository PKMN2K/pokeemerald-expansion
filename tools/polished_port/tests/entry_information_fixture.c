#include "global.h"
#include "battle.h"
#include "battle_controllers.h"
#include "battle_main.h"
#include "battle_message.h"
#include "battle_setup.h"
#include "battle_util.h"
#include "constants/opponents.h"
#include "event_data.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "pokemon.h"
#include "polished_trainers.h"
#include "save.h"
#include "tools/polished_port/tests/controlled_rng.h"
#include "tools/polished_port/tests/sleep_talk_fixture.h"

struct EntryTrial
{
    u32 seed;
    enum Species user;
    enum Move moves[MAX_MON_MOVES];
    bool8 trainer, depleted, inverse;
    u8 abilitySlot;
    enum Item item;
};

static const enum Ability sAbility = /* ABILITY */;
static const struct EntryTrial sTrials[] = {/* TRIALS */};
static const u16 sGroupEnds[] = {0, /* GROUP ENDS */};
static EWRAM_DATA const struct EntryTrial *sTrial = NULL;
static EWRAM_DATA u8 sGroup = 0;
static EWRAM_DATA bool8 sInitialized = FALSE, sActivated = FALSE;
EWRAM_DATA volatile struct
{
    u8 entries, errors, slot, count, draws[8], shuddered;
} gEntryInfo = {};

static u8 MovePP(u32 slot)
{
    return sTrial->depleted || sTrial->moves[slot] == MOVE_NONE ? 0 : 10;
}

// Forewarn can draw before a stronger move overrides the tie. Anticipation
// only reads the matchup. Measure the whole dispatch for either ability.
u32 __real_AbilityBattleEffects(enum AbilityEffect effect, enum BattlerId battler, enum Ability ability, enum Move move, bool32 trigger);
u32 __wrap_AbilityBattleEffects(enum AbilityEffect effect, enum BattlerId battler, enum Ability ability, enum Move move, bool32 trigger)
{
    if (effect != ABILITYEFFECT_ON_SWITCHIN || ability != sAbility || !trigger)
        return __real_AbilityBattleEffects(effect, battler, ability, move, trigger);

    if (gEntryInfo.entries++ || battler != (sTrial->trainer ? B_BATTLER_1 : B_BATTLER_0))
        gEntryInfo.errors++;
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue, start = LocalRandomSeed(sTrial->seed);
    gRngValue = start;
    u32 result = __real_AbilityBattleEffects(effect, battler, ability, move, trigger);
    if (memcmp(&start, &gRngValue, sizeof(start)))
        gEntryInfo.count = RecordDrawsUpTo(start, ambient, gEntryInfo.draws, ARRAY_COUNT(gEntryInfo.draws), &gEntryInfo.errors);
    else
        gRngValue = ambient;
    REG_IME = ime;
    sActivated = result != 0;
    return result;
}

void __real_BtlController_EmitPrintString(enum BattlerId battler, u32 buffer, enum StringID id);
void __wrap_BtlController_EmitPrintString(enum BattlerId battler, u32 buffer, enum StringID id)
{
    if (id == STRINGID_ANTICIPATIONACTIVATES)
    {
        if (sAbility != ABILITY_ANTICIPATION || !sActivated || gEntryInfo.shuddered
         || gBattleScripting.battler != (sTrial->trainer ? B_BATTLER_1 : B_BATTLER_0))
            gEntryInfo.errors++;
        gEntryInfo.shuddered++;
    }
    if (id == STRINGID_FOREWARNACTIVATES)
    {
        enum BattlerId actor = sTrial->trainer ? B_BATTLER_1 : B_BATTLER_0;
        enum Move revealed = gBattleTextBuff1[2] | (gBattleTextBuff1[3] << 8);
        if (sAbility != ABILITY_FOREWARN || !sActivated || gEntryInfo.slot || gBattleScripting.battler != actor || gEffectBattler != GetOppositeBattler(actor)
         || gBattleTextBuff1[1] != B_BUFF_MOVE || revealed == MOVE_NONE)
            gEntryInfo.errors++;
        for (u32 i = 0; i < MAX_MON_MOVES; i++)
        {
            if (sTrial->moves[i] == revealed)
            {
                gEntryInfo.slot = i + 1;
                break;
            }
        }
    }
    __real_BtlController_EmitPrintString(battler, buffer, id);
}

void __real_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item);
void __wrap_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item)
{
    if (battler == B_BATTLER_0)
    {
        enum BattlerId actor = sTrial->trainer ? B_BATTLER_1 : B_BATTLER_0;
        const struct BattlePokemon *target = &gBattleMons[GetOppositeBattler(actor)];
        if (sActivated != (gEntryInfo.slot != 0 || gEntryInfo.shuddered != 0)
         || gBattleMons[actor].item != sTrial->item || GetMonData(GetBattlerMon(actor), MON_DATA_HELD_ITEM) != sTrial->item)
            gEntryInfo.errors++;
        for (u32 i = 0; i < MAX_MON_MOVES; i++)
            if (target->moves[i] != sTrial->moves[i] || target->pp[i] != MovePP(i) || gPolishedPlayerUsedMoves[i] != MOVE_NONE)
                gEntryInfo.errors++;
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
    struct Pokemon *user = &gParties[sTrial->trainer ? B_TRAINER_OPPONENT_A : B_TRAINER_PLAYER][0];
    struct Pokemon *target = &gParties[sTrial->trainer ? B_TRAINER_PLAYER : B_TRAINER_OPPONENT_A][0];
    SetSleepTalkTestMon(user, sTrial->user, 150, MOVE_SPLASH);
    SetMonData(user, MON_DATA_ABILITY_NUM, &sTrial->abilitySlot);
    SetMonData(user, MON_DATA_HELD_ITEM, &sTrial->item);
    SetSleepTalkTestMon(target, SPECIES_PSYDUCK, 150, MOVE_SPLASH);
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        SetMonMoveSlot(target, sTrial->moves[i], i);
        SetMonData(target, MON_DATA_PP1 + i, &(u8){MovePP(i)});
    }
    gPartiesCount[B_TRAINER_PLAYER] = gPartiesCount[B_TRAINER_OPPONENT_A] = 1;
    gSaveBlock2Ptr->optionsTextSpeed = OPTIONS_TEXT_SPEED_FAST;
    gSaveBlock2Ptr->optionsBattleSceneOff = TRUE;
    TRAINER_BATTLE_PARAM.opponentA = sTrial->inverse ? TRAINER_PC_INVER_1 : TRAINER_POLISHED_JOEY;
    gBattleTypeFlags = BATTLE_TYPE_TRAINER;
    SetMainCallback2(CB2_InitBattle);
}
