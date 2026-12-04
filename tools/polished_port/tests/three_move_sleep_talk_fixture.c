#include "global.h"
#include "battle.h"
#include "battle_main.h"
#include "battle_setup.h"
#include "battle_util.h"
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

const u16 gThreeTalkMoveIds[] = { /* PARTNERS */ };
static const u8 sLayouts[][3] = { /* LAYOUTS */ };
struct TripleTrial
{
    enum Move moves[3];
    bool8 trainer, first;
};

static const struct TripleTrial sTrials[] = { /* TRIALS */ };

EWRAM_DATA volatile u8 gThreeTalkSlots[ARRAY_COUNT(sLayouts)][2][2][ARRAY_COUNT(gThreeTalkMoveIds)] = {};
EWRAM_DATA volatile u32 gThreeTalkChecks[3] = {};
EWRAM_DATA volatile u16 gThreeTalkAnnouncements[20] = {};
EWRAM_DATA volatile u32 gThreeTalkCount = 0;
static EWRAM_DATA enum BattlerId sCaller = 0;
const volatile u32 gThreeTalkLayout[] = {
    sizeof(struct BattlePokemon), offsetof(struct BattlePokemon, hp), offsetof(struct BattlePokemon, pp),
    offsetof(struct BattlePokemon, status1), offsetof(struct BattlePokemon, moves),
};

// Observe the actual battle announcement before the controller formats it.
void __real_PrepareStringBattle(enum StringID stringId, enum BattlerId battler);
void __wrap_PrepareStringBattle(enum StringID stringId, enum BattlerId battler)
{
    if (stringId == STRINGID_USEDMOVE && battler == sCaller && gThreeTalkCount < ARRAY_COUNT(gThreeTalkAnnouncements))
        gThreeTalkAnnouncements[gThreeTalkCount++] = gCurrentMove;
    __real_PrepareStringBattle(stringId, battler);
}

u32 __real_RandomUniformExcept(enum RandomTag tag, u32 lo, u32 hi, bool32 (*reject)(u32));
u32 __wrap_RandomUniformExcept(enum RandomTag tag, u32 lo, u32 hi, bool32 (*reject)(u32))
{
    // Feed the same accepted release byte to nested Metronome on both cartridges.
    // Short-list selection still uses the production random stream.
    if (tag == RNG_METRONOME && gChosenMove == MOVE_SLEEP_TALK && !reject(/* TOSS ID */))
        return /* TOSS ID */;
    return __real_RandomUniformExcept(tag, lo, hi, reject);
}

static void CheckTripleSlots(void)
{
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t saved = gRngValue, before[2], after[2];
    u32 found = 0;
    for (u32 seed = 1; found != 3; seed++)
    {
        rng_value_t state = LocalRandomSeed(seed), next = state;
        u32 parity = LocalRandom(&next) & 1;
        before[parity] = state;
        after[parity] = next;
        found |= 1u << parity;
    }
    for (u32 layout = 0; layout < ARRAY_COUNT(sLayouts); layout++)
    {
        enum Move moves[MAX_MON_MOVES] = {};
        moves[sLayouts[layout][0]] = MOVE_SLEEP_TALK;
        moves[sLayouts[layout][1]] = MOVE_SCRATCH;
        for (u32 i = 0; i < ARRAY_COUNT(gThreeTalkMoveIds); i++)
        {
            moves[sLayouts[layout][2]] = gThreeTalkMoveIds[i];
            for (u32 disabled = 0; disabled < 2; disabled++)
                for (u32 roll = 0; roll < 2; roll++)
                {
                    struct PolishedSleepTalkChoice choice = {MAX_MON_MOVES, FALSE};
                    gRngValue = before[roll];
                    if (!TryPolishedSleepTalkShort(moves, disabled ? gThreeTalkMoveIds[i] : MOVE_NONE, &choice))
                        gThreeTalkChecks[1]++;
                    bool32 picked = choice.slot < MAX_MON_MOVES;
                    if (memcmp(&gRngValue, picked ? &after[roll] : &before[roll], sizeof(saved)))
                        gThreeTalkChecks[2]++;
                    gThreeTalkSlots[layout][disabled][roll][i] = (picked ? choice.slot + 1 : 0) | (choice.onlyCallsItself << 3);
                }
        }
    }
    gRngValue = saved;
    REG_IME = ime;
    gThreeTalkChecks[0] = 1;
}

void CB2_MoveMachineAudit(void)
{
    (void)gThreeTalkLayout[0];
    if (!gThreeTalkChecks[0])
    {
        SetSaveBlocksPointers(0);
        ResetMenuAndMonGlobals();
        Save_ResetSaveCounters();
        Sav2_ClearSetDefault();
        MoveSaveBlocks_ResetHeap();
        NewGameInitData();
        CheckTripleSlots();
    }
    u16 keys = gMain.newKeys;
    u32 index = (keys & 7) | (keys & R_BUTTON ? 8 : 0) | (keys & L_BUTTON ? 16 : 0) | (keys & DPAD_UP ? 32 : 0);
    if (!index || index > ARRAY_COUNT(sTrials))
        return;
    const struct TripleTrial *trial = &sTrials[index - 1];
    struct Pokemon *player = gParties[B_TRAINER_PLAYER], *foe = gParties[B_TRAINER_OPPONENT_A];
    struct Pokemon *caller = trial->trainer ? foe : player;
    SetSleepTalkTestMon(player, SPECIES_SLOWBRO, 150, MOVE_SPLASH);
    SetMonData(player, MON_DATA_ABILITY_NUM, &(u8){2});
    SetSleepTalkTestMon(foe, SPECIES_STANTLER, 150, MOVE_SPLASH);
    SetMonData(foe, MON_DATA_HELD_ITEM, &(enum Item){ITEM_EJECT_PACK});
    SetSleepTalkTestMon(&foe[1], SPECIES_RATTATA, 0, MOVE_SPLASH);
    SetSleepTalkTestMon(&foe[2], SPECIES_RATTATA, 150, MOVE_TACKLE);
    SetSleepTalkTestMon(&foe[3], SPECIES_POLIWAG, 150, MOVE_BITE);
    for (u32 i = 0; i < 3; i++)
    {
        SetMonMoveSlot(caller, trial->moves[i], i);
        SetMonData(caller, MON_DATA_PP1 + i, &(u8){trial->moves[i] == MOVE_SLEEP_TALK ? 10 : 0});
    }
    if (trial->moves[2] == MOVE_STRUGGLE)
    {
        // The release recalculates the player's stats on entry. Use its
        // resulting Slowbro and the trainer's recorded stats on the GBA.
        SetMonData(player, MON_DATA_HP, &(u16){155});
        SetMonData(player, MON_DATA_MAX_HP, &(u16){155});
        SetMonData(player, MON_DATA_ATK, &(u16){80});
        SetMonData(player, MON_DATA_DEF, &(u16){125});
        SetMonData(foe, MON_DATA_ATK, &(u16){1});
        SetMonData(foe, MON_DATA_DEF, &(u16){240});
    }
    SetMonData(caller, MON_DATA_STATUS, &(u32){3});
    SetMonData(player, MON_DATA_SPEED, &(u16){100});
    SetMonData(foe, MON_DATA_SPEED, &(u16){trial->trainer == trial->first ? 240 : 1});
    sCaller = trial->trainer ? B_BATTLER_1 : B_BATTLER_0;
    gPartiesCount[B_TRAINER_PLAYER] = 1;
    gPartiesCount[B_TRAINER_OPPONENT_A] = 4;
    VarSet(VAR_POLISHED_EARNED_BADGES, 0xffff);
    gSaveBlock2Ptr->optionsTextSpeed = OPTIONS_TEXT_SPEED_FAST;
    gSaveBlock2Ptr->optionsBattleSceneOff = TRUE;
    TRAINER_BATTLE_PARAM.opponentA = TRAINER_POLISHED_JOEY;
    gBattleTypeFlags = BATTLE_TYPE_TRAINER;
    SetMainCallback2(CB2_InitBattle);
}
