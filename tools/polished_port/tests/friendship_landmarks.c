#include "global.h"
#include "daycare.h"
#include "egg_hatch.h"
#include "event_data.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "overworld.h"
#include "pokemon.h"
#include "pokemon_storage_system.h"
#include "save.h"
#include "constants/maps.h"

static const struct {
    u8 map;
    u8 landmark;
} sLocations[] = {
    /* RELEASE_MAPS */
};

static const u8 sAwards[][ARRAY_COUNT(sLocations)] = {
    /* RELEASE_AWARDS */
};

EWRAM_DATA volatile u32 gLandmarkChecks[6] = {0};
EWRAM_DATA volatile u32 gLandmarkReady = 0;

static void Visit(u32 index)
{
    gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(MAP_POLISHED_NEW_BARK_TOWN);
    gSaveBlock1Ptr->location.mapNum = sLocations[index].map;
}

static bool32 Gained(struct Pokemon *mon, u8 expected)
{
    u8 start = 90;
    SetMonData(mon, MON_DATA_FRIENDSHIP, &start);
    AdjustFriendship(mon, FRIENDSHIP_EVENT_GROW_LEVEL);
    return GetMonData(mon, MON_DATA_FRIENDSHIP) == expected;
}

void CB2_MoveMachineAudit(void)
{
    if (gLandmarkReady)
        return;
    SetSaveBlocksPointers(0);
    ResetMenuAndMonGlobals();
    Save_ResetSaveCounters();
    Sav2_ClearSetDefault();
    MoveSaveBlocks_ResetHeap();
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][0];
    if (LoadGameSave(SAVE_NORMAL) == SAVE_STATUS_OK)
    {
        gLandmarkChecks[4] = GetMonData(mon, MON_DATA_POLISHED_MET_LANDMARK);
        gLandmarkChecks[5] = GetBoxMonDataAt(0, 0, MON_DATA_POLISHED_MET_LANDMARK);
        gLandmarkReady = 2;
        return;
    }
    NewGameInitData();
    ZeroPlayerPartyMons();
    for (u32 origin = 0; origin < ARRAY_COUNT(sLocations); origin++)
    {
        Visit(origin);
        CreateRandomMon(mon, SPECIES_CHIKORITA, 5);
        if (GetMonData(mon, MON_DATA_POLISHED_MET_LANDMARK) == sLocations[origin].landmark)
            gLandmarkChecks[0]++;
        for (u32 dest = 0; dest < ARRAY_COUNT(sLocations); dest++)
        {
            Visit(dest);
            if (Gained(mon, sAwards[sLocations[origin].landmark][dest]))
                gLandmarkChecks[1]++;
        }
    }

    Visit(0);
    CreateEgg(mon, SPECIES_TOGEPI, TRUE);
    CalculatePlayerPartyCount();
    Visit(ARRAY_COUNT(sLocations) - 1);
    gSpecialVar_0x8004 = 0;
    ScriptHatchMon();
    u8 home = sLocations[ARRAY_COUNT(sLocations) - 1].landmark;
    gLandmarkChecks[2] = GetMonData(mon, MON_DATA_POLISHED_MET_LANDMARK) == home && Gained(mon, 96);
    SetBoxMonAt(0, 0, &mon->box);

    // Old saves and explicit in-game-trade overrides have no source landmark.
    u16 location = GetCurrentRegionMapSectionId();
    SetMonData(mon, MON_DATA_MET_LOCATION, &location);
    if (!GetMonData(mon, MON_DATA_POLISHED_MET_LANDMARK) && Gained(mon, 93))
        gLandmarkChecks[3]++;
    location = METLOC_IN_GAME_TRADE;
    SetMonData(mon, MON_DATA_MET_LOCATION, &location);
    if (!GetMonData(mon, MON_DATA_POLISHED_MET_LANDMARK) && Gained(mon, 93))
        gLandmarkChecks[3]++;
    // The source masks bit 7 of the caught location for the home check.
    u8 encoded = home | 0x80;
    SetMonData(mon, MON_DATA_POLISHED_MET_LANDMARK, &encoded);
    if (Gained(mon, 96))
        gLandmarkChecks[3]++;
    Visit(0);
    CreateRandomMon(mon, SPECIES_CHIKORITA, 5);
    gLandmarkReady = TrySavingData(SAVE_NORMAL) == SAVE_STATUS_OK ? 1 : 3;
}
