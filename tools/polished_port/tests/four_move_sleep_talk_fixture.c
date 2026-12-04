#include "global.h"
#include "battle.h"
#include "battle_controllers.h"
#include "battle_main.h"
#include "battle_setup.h"
#include "constants/battle_string_ids.h"
#include "constants/opponents.h"
#include "event_data.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "pokemon.h"
#include "polished_moves.h"
#include "random.h"
#include "save.h"
#include "tools/polished_port/tests/sleep_talk_fixture.h"

const u16 gFourTalkMoveIds[] = { /* PARTNERS */ };
static const u8 sLayouts[][4] = { /* LAYOUTS */ };
struct TalkTrial
{
    enum Move moves[MAX_MON_MOVES];
    u8 trainer, first, byte, oneRetry, disabledSlot;
};
static const struct TalkTrial sTrials[] = { /* TRIALS */ };
static EWRAM_DATA const struct TalkTrial *sTrial = NULL;
static EWRAM_DATA enum BattlerId sCaller = 0;
static EWRAM_DATA bool8 sPrepared = FALSE;
EWRAM_DATA volatile u8 gFourTalkRow[4 * ARRAY_COUNT(gFourTalkMoveIds) * 3] = {};
EWRAM_DATA volatile u32 gFourTalkGroup = 0, gFourTalkErrors = 0;
EWRAM_DATA volatile u32 gFourTalkCalled = 0, gFourTalkRead = 0, gFourTalkCount = 0;
EWRAM_DATA volatile u8 gFourTalkBytes[3] = {};
EWRAM_DATA volatile u16 gFourTalkAnnouncements[2] = {};
const volatile u32 gFourTalkLayout[] = {
    sizeof(struct BattlePokemon), offsetof(struct BattlePokemon, hp), offsetof(struct BattlePokemon, pp),
    offsetof(struct BattlePokemon, status1), offsetof(struct BattlePokemon, moves),
    offsetof(struct BattlePokemon, statStages[STAT_DEF]), offsetof(struct BattlePokemon, statStages[STAT_SPDEF]),
};

bool32 __real_TryPolishedSleepTalk(const enum Move *moves, enum Move disabled, struct PolishedSleepTalkChoice *choice);

// Set the input bytes, run the unmodified selector, then observe how many real
// RNG calls it made. Advance the ambient stream by the same number of draws.
static u8 MeasureSelection(const enum Move *moves, enum Move disabled, u8 byte, bool32 oneRetry,
                           struct PolishedSleepTalkChoice *choice, bool32 *handled)
{
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    // These seeds begin FF 01 and FF FF 02 respectively. The other initial
    // states set only the first output byte, which is sufficient below FF.
    rng_value_t expected = byte == 255 ? LocalRandomSeed(oneRetry ? 30985 : 29903771)
                                       : (rng_value_t){ .a = (u32)byte << 16, .ctr = 1 };
    gRngValue = expected;
    *handled = __real_TryPolishedSleepTalk(moves, disabled, choice);
    const u8 inputs[] = {byte, oneRetry ? 1 : 255, 2};
    u32 draws = 0;
    while (draws < ARRAY_COUNT(gFourTalkBytes) && memcmp(&gRngValue, &expected, sizeof(expected)))
    {
        u8 actual = LocalRandom(&expected);
        if (actual != inputs[draws])
            gFourTalkErrors++;
        gFourTalkBytes[draws++] = actual;
        LocalRandom(&ambient);
    }
    if (memcmp(&gRngValue, &expected, sizeof(expected)) || (*handled && choice->onlyCallsItself))
        gFourTalkErrors++;
    gRngValue = ambient;
    REG_IME = ime;
    return (draws << 3) | (*handled && choice->slot < MAX_MON_MOVES ? choice->slot + 1 : 0);
}

static u8 ReadSlot(enum Move *moves, enum Move disabled, u8 byte)
{
    struct PolishedSleepTalkChoice choice = {MAX_MON_MOVES, FALSE};
    bool32 handled;
    u8 result = MeasureSelection(moves, disabled, byte, FALSE, &choice, &handled);
    if (!handled)
        gFourTalkErrors++;
    return result;
}

bool32 __wrap_TryPolishedSleepTalk(const enum Move *moves, enum Move disabled, struct PolishedSleepTalkChoice *choice)
{
    if (sTrial == NULL || gBattlerAttacker != sCaller)
        return __real_TryPolishedSleepTalk(moves, disabled, choice);
    bool32 handled;
    gFourTalkCalled++;
    gFourTalkRead = MeasureSelection(moves, disabled, sTrial->byte, sTrial->oneRetry, choice, &handled);
    if (!handled || disabled != (sTrial->disabledSlot ? moves[sTrial->disabledSlot - 1] : MOVE_NONE))
        gFourTalkErrors++;
    return handled;
}

void __real_BtlController_EmitChooseAction(enum BattlerId battler, u32 bufferId, u8 action, enum Item item);
void __wrap_BtlController_EmitChooseAction(enum BattlerId battler, u32 bufferId, u8 action, enum Item item)
{
    if (sTrial != NULL && !sPrepared)
    {
        if (sTrial->disabledSlot)
        {
            gBattleMons[sCaller].volatiles.disabledMove = sTrial->moves[sTrial->disabledSlot - 1];
            gBattleMons[sCaller].volatiles.disableTimer = 4;
        }
        sPrepared = TRUE;
    }
    __real_BtlController_EmitChooseAction(battler, bufferId, action, item);
}

void __real_PrepareStringBattle(enum StringID stringId, enum BattlerId battler);
void __wrap_PrepareStringBattle(enum StringID stringId, enum BattlerId battler)
{
    if (sTrial != NULL && stringId == STRINGID_USEDMOVE && battler == sCaller)
    {
        if (gFourTalkCount < ARRAY_COUNT(gFourTalkAnnouncements))
            gFourTalkAnnouncements[gFourTalkCount] = gCurrentMove;
        gFourTalkCount++;
    }
    __real_PrepareStringBattle(stringId, battler);
}

static void CheckGroup(u32 group)
{
    enum Move moves[MAX_MON_MOVES] = {};
    if (group < ARRAY_COUNT(sLayouts))
    {
        const u8 *pos = sLayouts[group];
        moves[pos[0]] = MOVE_SLEEP_TALK;
        moves[pos[1]] = MOVE_SCRATCH;
        moves[pos[2]] = MOVE_SEISMIC_TOSS;
        u32 n = 0;
        for (u32 disable = 0; disable < 4; disable++)
            for (u32 i = 0; i < ARRAY_COUNT(gFourTalkMoveIds); i++)
            {
                moves[pos[3]] = gFourTalkMoveIds[i];
                enum Move disabled = disable ? moves[pos[disable]] : MOVE_NONE;
                for (u32 byte = 0; byte < 3; byte++)
                    gFourTalkRow[n++] = ReadSlot(moves, disabled, byte);
            }
    }
    else
    {
        u32 mask = group - ARRAY_COUNT(sLayouts);
        bool32 hasSleepTalk = FALSE;
        for (u32 slot = 0; slot < MAX_MON_MOVES; slot++)
        {
            if (mask & (1u << slot))
                moves[slot] = MOVE_SCRATCH;
            else if (hasSleepTalk)
                moves[slot] = MOVE_DIG;
            else
            {
                moves[slot] = MOVE_SLEEP_TALK;
                hasSleepTalk = TRUE;
            }
        }
        for (u32 byte = 0; byte < 256; byte++)
            gFourTalkRow[byte] = ReadSlot(moves, MOVE_NONE, byte);
    }
}

static void CheckFallback(void)
{
    enum Move moves[] = { MOVE_SLEEP_TALK, MOVE_CELEBRATE, MOVE_TACKLE, MOVE_DIG };
    struct PolishedSleepTalkChoice choice = {MAX_MON_MOVES, FALSE};
    bool32 handled;
    if (MeasureSelection(moves, MOVE_NONE, 0, FALSE, &choice, &handled) != 0 || handled)
        gFourTalkErrors++;
    moves[0] = MOVE_SEISMIC_TOSS;
    moves[1] = MOVE_SCRATCH;
    if (MeasureSelection(moves, MOVE_NONE, 0, FALSE, &choice, &handled) != 0 || handled)
        gFourTalkErrors++;
    moves[0] = MOVE_SLEEP_TALK;
    moves[2] = MOVE_NONE;
    if (MeasureSelection(moves, MOVE_NONE, 0, FALSE, &choice, &handled) != 0 || handled)
        gFourTalkErrors++;
}

void CB2_MoveMachineAudit(void)
{
    (void)gFourTalkLayout[0];
    const u32 groups = ARRAY_COUNT(sLayouts) + 15;
    if (gFourTalkGroup == 0)
    {
        SetSaveBlocksPointers(0);
        ResetMenuAndMonGlobals();
        Save_ResetSaveCounters();
        Sav2_ClearSetDefault();
        MoveSaveBlocks_ResetHeap();
        NewGameInitData();
        CheckFallback();
        CheckGroup(0);
        gFourTalkGroup = 1;
        return;
    }
    if (gFourTalkGroup <= groups)
    {
        // A held direction acknowledges exactly one row, even across slow frames.
        if (gMain.heldKeys == (gFourTalkGroup & 1 ? DPAD_RIGHT : DPAD_LEFT))
        {
            if (gFourTalkGroup < groups)
                CheckGroup(gFourTalkGroup);
            gFourTalkGroup++;
        }
        return;
    }
    u16 keys = gMain.newKeys;
    u32 index = (keys & 7) | (keys & R_BUTTON ? 8 : 0) | (keys & L_BUTTON ? 16 : 0)
              | (keys & DPAD_UP ? 32 : 0) | (keys & DPAD_DOWN ? 64 : 0);
    if (!index || index > ARRAY_COUNT(sTrials))
        return;
    sTrial = &sTrials[index - 1];
    sCaller = sTrial->trainer ? B_BATTLER_1 : B_BATTLER_0;
    StartSleepTalkTestBattle(sTrial->moves, MAX_MON_MOVES, sTrial->trainer, sTrial->first);
}
