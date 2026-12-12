#include "global.h"
#include "daycare.h"
#include "egg_hatch.h"
#include "event_data.h"
#include "field_screen_effect.h"
#include "item.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "overworld.h"
#include "play_time.h"
#include "pokemon.h"
#include "polished_growth.h"
#include "save.h"
#include "constants/maps.h"
#include "constants/characters.h"
#include "constants/trainers.h"

const volatile u32 gElmFixtureIds[] = {ITEM_POLISHED_ODD_SOUVENIR, ITEM_MASTER_BALL,
    TRAINER_PC_PROF_ELM_1, TRAINER_PC_PROF_ELM_2, TRAINER_PC_PROF_ELM_3, TRAINER_PC_PROF_ELM_4,
    VAR_POLISHED_ELM_EGG_STAGE, VAR_POLISHED_ELM_BATTLE, SPECIES_RATTATA, SPECIES_RATICATE};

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
    struct Pokemon *party = gParties[B_TRAINER_PLAYER];
    CreateRandomMon(&party[0], SPECIES_FERALIGATR, 100);
    SetMonMoveSlot(&party[0], MOVE_STRENGTH, 0);
    enum { SCENARIO = /* CASE */, BADGES = /* BADGES */ };
    CreateEgg(&party[1], SPECIES_TOGEPI, TRUE);
    gPartiesCount[B_TRAINER_PLAYER] = 2;
    FlagSet(FLAG_SYS_POKEMON_GET);
    FlagSet(FLAG_POLISHED_FALKNER);
    FlagSet(FLAG_POLISHED_ZEPHYR_BADGE);
    FlagSet(FLAG_POLISHED_GAVE_MYSTERY_EGG);
    FlagSet(FLAG_POLISHED_ELM_THEFT_REPORTED);
    FlagSet(FLAG_POLISHED_EGG_GIVEN);
    VarSet(gElmFixtureIds[6], POLISHED_ELM_EGG_WAITING);
    VarSet(VAR_POLISHED_EARNED_BADGES, (1u << BADGES) - 1);
    if (BADGES >= 8)
        FlagSet(FLAG_POLISHED_RISING_BADGE);
    if (SCENARIO != 5)
    {
        gSpecialVar_0x8004 = 1;
        ScriptHatchMon();
    }
    if (SCENARIO == 1 || SCENARIO == 2)
    {
        enum Species evolved = SCENARIO == 1 ? SPECIES_TOGETIC : SPECIES_TOGEKISS;
        SetMonData(&party[1], MON_DATA_SPECIES, &evolved);
        if (SCENARIO == 1)
            VarSet(VAR_POLISHED_ELM_EGG_STAGE, 0); // Old save, hatched mon.
        else
        {
            u32 ot = READ_OTID_FROM_SAVE ^ 0xabcd0000;
            SetMonData(&party[1], MON_DATA_OT_ID, &ot);
        }
    }
    if (SCENARIO == 4)
    {
        // The original checks the OT of only the first copy of each species.
        party[2] = party[1];
        gPartiesCount[B_TRAINER_PLAYER] = 3;
        u32 ot = READ_OTID_FROM_SAVE ^ 1;
        SetMonData(&party[1], MON_DATA_OT_ID, &ot);
        FlagSet(FLAG_POLISHED_TRADED_AS_OT);
    }
    if (SCENARIO == 6 || SCENARIO == 7)
    {
        enum Item filler = SCENARIO == 6 ? ITEM_POTION : ITEM_POKE_BALL;
        struct BagPocket *pocket = &gBagPockets[GetItemPocket(filler)];
        for (u32 i = 0; i < pocket->capacity; i++)
            BagPocket_SetSlotItemIdAndCount(pocket, i, filler, 1);
    }
    if (SCENARIO >= 9)
    {
        if (SCENARIO < 12)
            CreateRandomMon(&party[1], SPECIES_TOGETIC, 50);
        else
        {
            CreateMonWithIVs(&party[1], SPECIES_RATTATA, 19, 0, OTID_STRUCT_PLAYER_ID, 0);
            SetMonMoveSlot(&party[1], MOVE_TACKLE, 0);
            u32 exp = GetSpeciesExperienceAtLevel(SPECIES_RATTATA, 20) - 1;
            SetMonData(&party[1], MON_DATA_EXP, &exp);
            if (SCENARIO >= 14)
                FlagSet(FLAG_POLISHED_DEFER_EVOLUTION);
        }
        enum Item share = ITEM_EXP_SHARE;
        SetMonData(&party[1], MON_DATA_HELD_ITEM, &share);
        if (SCENARIO == 10)
            FlagSet(FLAG_POLISHED_SCALED_EXP);
        if (SCENARIO == 11)
            FlagSet(FLAG_POLISHED_NO_EXP);
    }
    if (SCENARIO >= 8)
        VarSet(VAR_POLISHED_ELM_EGG_STAGE, POLISHED_ELM_EGG_SHOWN); // Resume a pending gift.
    VarSet(VAR_POLISHED_MR_POKEMON_SCENE, 1);
    VarSet(VAR_POLISHED_STARTER, 2);
    VarSet(VAR_POLISHED_ELMS_LAB_SCENE, 2);
    SetWarpDestination(MAP_GROUP(MAP_POLISHED_ELMS_LAB), MAP_NUM(MAP_POLISHED_ELMS_LAB), WARP_ID_NONE, 5, 3);
    WarpIntoMap();
    ResetInitialPlayerAvatarState();
    PlayTimeCounter_Start();
    gFieldCallback = FieldCB_WarpExitFadeFromBlack;
    gFieldCallback2 = NULL;
    SetMainCallback2(CB2_LoadMap);
}
