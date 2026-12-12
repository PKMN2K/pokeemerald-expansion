#include "global.h"
#include "event_data.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "pokemon.h"
#include "random.h"
#include "wild_encounter.h"
#include "constants/maps.h"

static const enum Species sReleaseSpecies[3][7] = { /* SPECIES */ };
static const u8 sReleaseLevels[17][3][7] = { /* LEVELS */ };
static const u8 sPeriods[] = {TIME_MORNING, TIME_DAY, TIME_NIGHT};
static const u8 sSourceSlot[] = {0, 1, 0, 1, 2, 2, 3, 3, 4, 5, 6, 6};
static const struct {
    u16 seed;
    u8 sourceSlot;
    u16 next;
} sSelection[] = { /* DRAWS */ };
EWRAM_DATA volatile u32 gGrassResult[2] = {0};
EWRAM_DATA volatile bool8 gGrassReady = FALSE;

void CB2_MoveMachineAudit(void)
{
    if (gGrassReady)
        return;
    SetSaveBlocksPointers(0);
    ResetMenuAndMonGlobals();
    Sav2_ClearSetDefault();
    MoveSaveBlocks_ResetHeap();
    NewGameInitData();
    gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(MAP_POLISHED_VIOLET_OUTSKIRTS);
    gSaveBlock1Ptr->location.mapNum = MAP_NUM(MAP_POLISHED_VIOLET_OUTSKIRTS);
    u16 header = GetCurrentMapWildMonHeaderId();
    if (header != 0xFFFF)
    {
        for (u32 count = 0; count < ARRAY_COUNT(sReleaseLevels); count++)
        {
            // Start with Kanto badges so this also detects a Johto-only count.
            VarSet(VAR_POLISHED_EARNED_BADGES, (0xFFFFu << (16 - count)) & 0xFFFF);
            for (u32 period = 0; period < ARRAY_COUNT(sPeriods); period++)
            {
                const struct WildPokemonInfo *land = gWildMonHeaders[header].encounterTypes[sPeriods[period]].landMonsInfo;
                if (land == NULL)
                    continue;
                for (u32 slot = 0; slot < ARRAY_COUNT(sSourceSlot); slot++)
                {
                    const struct WildPokemon *table = land->wildPokemon;
                    u32 original = sSourceSlot[slot];
                    if (table[slot].species == sReleaseSpecies[period][original]
                        && ChooseWildMonLevel(table, slot, WILD_AREA_LAND) == sReleaseLevels[count][period][original])
                        gGrassResult[0]++;
                }
            }
        }
    }
    for (u32 i = 0; i < ARRAY_COUNT(sSelection); i++)
    {
        gRngValue = LocalRandomSeed(sSelection[i].seed);
        u32 slot = ChooseWildMonIndex_Land();
        u16 next = Random();
        if (slot < ARRAY_COUNT(sSourceSlot) && sSourceSlot[slot] == sSelection[i].sourceSlot && next == sSelection[i].next)
            gGrassResult[1]++;
    }
    gGrassReady = TRUE;
}
