#include "global.h"
#include "battle.h"
#include "battle_main.h"
#include "battle_setup.h"
#include "constants/opponents.h"
#include "event_data.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "pokemon.h"
#include "polished_moves.h"
#include "random.h"
#include "save.h"

static const enum Move sPartnerMoves[] = { /* PARTNER MOVES */ };
static const struct ShortTalkCase {
    bool8 trainer, second, callerFirst;
    enum { ORDINARY, NO_GUARD, EXCLUDED, SOLO } kind;
} sCases[] = { /* LIVE CASES */ };

EWRAM_DATA volatile u8 gShortTalkSlots[2][ARRAY_COUNT(sPartnerMoves)] = {};
EWRAM_DATA volatile u32 gShortTalkChecks[4] = {};
const volatile u32 gShortTalkLayout[] = {
    sizeof(struct BattlePokemon), offsetof(struct BattlePokemon, hp), offsetof(struct BattlePokemon, pp),
    offsetof(struct BattlePokemon, status1), offsetof(struct BattlePokemon, ability), offsetof(struct BattlePokemon, statStages[STAT_ATK]),
    offsetof(struct BattlePokemon, speed), ITEM_EJECT_PACK, ABILITY_REGENERATOR, ABILITY_NO_GUARD, ABILITY_INTIMIDATE, MOVE_SLEEP_TALK, MOVE_SPLASH,
};

static void CheckSlots(void)
{
    u16 ime = REG_IME;
    REG_IME = 0; // Keep the VBlank RNG advance outside the measured call.
    rng_value_t saved = gRngValue;
    for (u32 position = 0; position < 2; position++)
    {
        for (u32 i = 0; i < ARRAY_COUNT(sPartnerMoves); i++)
        {
            enum Move moves[MAX_MON_MOVES] = {};
            moves[position] = MOVE_SLEEP_TALK;
            moves[1 - position] = sPartnerMoves[i];
            for (u32 disabled = 0; disabled < 2; disabled++)
            {
                u32 slot = MAX_MON_MOVES;
                rng_value_t expected = gRngValue;
                if (!TryPolishedSleepTalkPair(moves, disabled ? sPartnerMoves[i] : MOVE_NONE, &slot))
                    gShortTalkChecks[1]++;
                if (slot < MAX_MON_MOVES)
                    LocalRandom(&expected);
                if (memcmp(&expected, &gRngValue, sizeof(expected)))
                    gShortTalkChecks[2]++;
                if (!disabled)
                    gShortTalkSlots[position][i] = slot == MAX_MON_MOVES ? 0 : slot + 1;
                else if (slot == MAX_MON_MOVES)
                    gShortTalkChecks[3]++;
            }
        }
    }
    gRngValue = saved;
    REG_IME = ime;
    gShortTalkChecks[0] = 1;
}

static void SetMon(struct Pokemon *mon, enum Species species, u16 hp, enum Move move)
{
    CreateMon(mon, species, 50, 42, OTID_STRUCT_PRESET(0));
    SetMonData(mon, MON_DATA_DYNAMAX_LEVEL, &(u8){BLOCK_AI_DYNAMAX});
    SetMonData(mon, MON_DATA_TERA_TYPE, &(u8){TYPE_MYSTERY});
    SetMonData(mon, MON_DATA_MAX_HP, &(u16){150});
    SetMonData(mon, MON_DATA_HP, &hp);
    SetMonData(mon, MON_DATA_ABILITY_NUM, &(u8){0});
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
        SetMonMoveSlot(mon, i == 0 ? move : MOVE_NONE, i);
}

void CB2_MoveMachineAudit(void)
{
    (void)gShortTalkLayout[0];
    if (!gShortTalkChecks[0])
    {
        SetSaveBlocksPointers(0);
        ResetMenuAndMonGlobals();
        Save_ResetSaveCounters();
        Sav2_ClearSetDefault();
        MoveSaveBlocks_ResetHeap();
        NewGameInitData();
        CheckSlots();
    }
    u16 keys = gMain.newKeys;
    u32 index = (keys & 7) | (keys & R_BUTTON ? 8 : 0) | (keys & L_BUTTON ? 16 : 0);
    if (!index || index > ARRAY_COUNT(sCases))
        return;
    const struct ShortTalkCase *trial = &sCases[index - 1];
    struct Pokemon *player = gParties[B_TRAINER_PLAYER];
    struct Pokemon *foe = gParties[B_TRAINER_OPPONENT_A];
    struct Pokemon *caller = trial->trainer ? foe : player;
    SetMon(player, trial->kind == NO_GUARD ? SPECIES_MACHOP : SPECIES_SLOWBRO, 150, MOVE_SPLASH);
    SetMonData(player, MON_DATA_ABILITY_NUM, &(u8){trial->kind == NO_GUARD ? 1 : 2});
    SetMon(foe, SPECIES_STANTLER, 150, MOVE_SPLASH);
    SetMonData(foe, MON_DATA_HELD_ITEM, &(enum Item){ITEM_EJECT_PACK});
    SetMon(&foe[1], SPECIES_RATTATA, 0, MOVE_SPLASH);
    SetMon(&foe[2], SPECIES_RATTATA, 150, MOVE_TACKLE);
    SetMon(&foe[3], SPECIES_POLIWAG, 150, MOVE_BITE);
    SetMonMoveSlot(caller, MOVE_SLEEP_TALK, trial->second);
    SetMonMoveSlot(caller, trial->kind == SOLO ? MOVE_NONE : trial->kind == EXCLUDED ? MOVE_DIG : MOVE_SKILL_SWAP, !trial->second);
    SetMonData(caller, MON_DATA_PP1 + trial->second, &(u8){10});
    SetMonData(caller, MON_DATA_PP1 + !trial->second, &(u8){0});
    SetMonData(caller, MON_DATA_STATUS, &(u32){3});
    SetMonData(player, MON_DATA_SPEED, &(u16){100});
    SetMonData(foe, MON_DATA_SPEED, &(u16){trial->trainer == trial->callerFirst ? 240 : 1});
    gPartiesCount[B_TRAINER_PLAYER] = 1;
    gPartiesCount[B_TRAINER_OPPONENT_A] = 4;
    VarSet(VAR_POLISHED_EARNED_BADGES, 0xffff);
    gSaveBlock2Ptr->optionsTextSpeed = OPTIONS_TEXT_SPEED_FAST;
    gSaveBlock2Ptr->optionsBattleSceneOff = TRUE;
    TRAINER_BATTLE_PARAM.opponentA = TRAINER_POLISHED_JOEY;
    gBattleTypeFlags = BATTLE_TYPE_TRAINER;
    SetMainCallback2(CB2_InitBattle);
}
