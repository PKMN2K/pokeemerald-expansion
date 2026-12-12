#include "global.h"
#include "daycare.h"
#include "event_data.h"
#include "overworld.h"
#include "pokemon.h"
#include "polished_falkner.h"
#include "constants/flags.h"
#include "constants/vars.h"

u16 PolishedFalknerFlashLevel(void)
{
    return GetFlashLevel();
}

void PolishedFalknerPrepareBadges(void)
{
#if POLISHED_JOHTO_DEMO
    // Earlier demo saves gave the fifth badge solely to demonstrate Surf.
    // Field-move access now handles that separately; retain legitimately earned badges.
    if (!(VarGet(VAR_POLISHED_EARNED_BADGES) & (1 << 4)))
        FlagClear(FLAG_BADGE05_GET);
#endif
}

void PolishedFalknerAwardBadge(void)
{
    PolishedFalknerPrepareBadges();
    FlagSet(FLAG_POLISHED_ZEPHYR_BADGE);
    FlagSet(FLAG_BADGE01_GET);
    VarSet(VAR_POLISHED_EARNED_BADGES, VarGet(VAR_POLISHED_EARNED_BADGES) | 1);
}

u16 PolishedFalknerGiveEgg(void)
{
    struct Pokemon egg;
    u16 result;
    if (!FlagGet(FLAG_POLISHED_EGG_CALL) || !FlagGet(FLAG_POLISHED_ZEPHYR_BADGE)
        || FlagGet(FLAG_POLISHED_EGG_GIVEN))
        return MON_CANT_GIVE;

    CreateEgg(&egg, SPECIES_TOGEPI, TRUE);
    result = GiveCapturedMonToPlayer(&egg);
    if (result != MON_CANT_GIVE)
    {
        FlagSet(FLAG_POLISHED_EGG_GIVEN);
        VarSet(VAR_POLISHED_ELM_EGG_STAGE, POLISHED_ELM_EGG_WAITING);
        FlagClear(FLAG_POLISHED_AIDE_IN_VIOLET);
    }
    return result;
}

u16 PolishedElmRecognizesTogepi(void)
{
    static const enum Species line[] = {SPECIES_TOGEPI, SPECIES_TOGETIC, SPECIES_TOGEKISS};
    u16 player = (u16)READ_OTID_FROM_SAVE;
    u16 stage = VarGet(VAR_POLISHED_ELM_EGG_STAGE);
    for (u32 i = 0; i < ARRAY_COUNT(line); i++)
    {
        for (u32 slot = 0; slot < gPartiesCount[B_TRAINER_PLAYER]; slot++)
        {
            struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][slot];
            if (GetMonData(mon, MON_DATA_SPECIES) != line[i])
                continue;
            // FindThatSpeciesYourTrainerID only checks the first match of
            // each species. It ignores the Secret ID and the traded-as-OT option.
            if ((u16)GetMonData(mon, MON_DATA_OT_ID) == player)
            {
                // Older Johto saves recorded hatching in the mon's met data.
                if (stage >= POLISHED_ELM_EGG_HATCHED || (stage == 0
                 && !GetMonData(mon, MON_DATA_IS_EGG) && GetMonData(mon, MON_DATA_MET_LEVEL) == 0))
                    return TRUE;
            }
            break;
        }
    }
    return FALSE;
}

u16 PolishedElmBadgeCount(void)
{
    return __builtin_popcount((u32)VarGet(VAR_POLISHED_EARNED_BADGES));
}
