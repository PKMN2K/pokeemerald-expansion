#include "global.h"
#include "battle.h"
#include "event_data.h"
#include "field_screen_effect.h"
#include "item.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "overworld.h"
#include "play_time.h"
#include "pokemon.h"
#include "save.h"
#include "sprite.h"
#include "constants/characters.h"
#include "constants/maps.h"
#include "constants/pokedex.h"

const volatile u32 gShrineFixtureIds[] = {
    ITEM_MASTER_BALL, SPECIES_TYPHLOSION_HISUI, FLAG_POLISHED_CAUGHT_SHRINE_GHOST,
    FLAG_POLISHED_MET_SHRINE_CARETAKER, BATTLE_TYPE_GHOST, NATIONAL_DEX_TYPHLOSION,
    offsetof(struct SaveBlock1, dexSeen), offsetof(struct SaveBlock1, dexCaught),
    VAR_FRIENDSHIP_STEP_COUNTER, sizeof(struct Sprite)
};

void CB2_MoveMachineAudit(void)
{
    SetSaveBlocksPointers(0);
    ResetMenuAndMonGlobals();
    Save_ResetSaveCounters();
    LoadGameSave(SAVE_NORMAL);
    if (gSaveFileStatus == SAVE_STATUS_OK)
    {
        SetMainCallback2(CB2_ContinueSavedGame);
        return;
    }
    Sav2_ClearSetDefault();
    MoveSaveBlocks_ResetHeap();
    NewGameInitData();
    gSaveBlock2Ptr->optionsTextSpeed = OPTIONS_TEXT_SPEED_FAST;
    memset(gSaveBlock2Ptr->playerName, EOS, sizeof(gSaveBlock2Ptr->playerName));
    gSaveBlock2Ptr->playerName[0] = CHAR_E;
    ZeroPlayerPartyMons();
    struct Pokemon *lead = &gParties[B_TRAINER_PLAYER][0];
    CreateRandomMon(lead, SPECIES_FERALIGATR, 100);
    SetMonMoveSlot(lead, MOVE_CRUNCH, 0);
    u8 friendship = 98;
    SetMonData(lead, MON_DATA_FRIENDSHIP, &friendship);
    CalculatePlayerPartyCount();
    FlagSet(FLAG_SYS_POKEMON_GET);
    FlagSet(FLAG_POLISHED_FALKNER);
    FlagSet(FLAG_POLISHED_EGG_CALL);
    FlagSet(FLAG_POLISHED_ZEPHYR_BADGE);
    FlagSet(FLAG_POLISHED_GAVE_MYSTERY_EGG);
    VarSet(VAR_POLISHED_MR_POKEMON_SCENE, 1);
    VarSet(VAR_POLISHED_EARNED_BADGES, 1);
    VarSet(VAR_REPEL_STEP_COUNT, 255);
    AddBagItem(gShrineFixtureIds[0], 2);
    if (/* SCOPE */)
        AddBagItem(ITEM_POLISHED_SILPHSCOPE2, 1);
    else
    {
        VarSet(VAR_REPEL_STEP_COUNT, 1);
        VarSet(VAR_FRIENDSHIP_STEP_COUNTER, 254);
    }
    SetWarpDestination(MAP_GROUP(MAP_POLISHED_VIOLET_CITY), MAP_NUM(MAP_POLISHED_VIOLET_CITY), WARP_ID_NONE, 10, 1);
    WarpIntoMap();
    ResetInitialPlayerAvatarState();
    PlayTimeCounter_Start();
    gFieldCallback = FieldCB_WarpExitFadeFromBlack;
    gFieldCallback2 = NULL;
    SetMainCallback2(CB2_LoadMap);
}
