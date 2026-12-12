#ifndef GUARD_POLISHED_TOWN_MAP_H
#define GUARD_POLISHED_TOWN_MAP_H
#include "main.h"
struct BoxPokemon;
u8 PolishedMapLandmark(u32 group, u32 map);
bool32 PolishedGetMetLocationName(u8 *dest, u32 size, u8 landmark);
void PolishedSetCurrentMetLocation(struct BoxPokemon *mon);
bool32 PolishedTownMapApplies(void);
void PolishedTownMapInit(MainCallback callback);
#endif
