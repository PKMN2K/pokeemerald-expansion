#include "global.h"
#include "polished_johto_palette.h"
#include "palette.h"
#include "sprite.h"
#include "rtc.h"
#include "tilesets.h"
#include "constants/event_objects.h"
#include "constants/layouts.h"

// Source-generated, pinned RGB555 data; no custom/redrawn colors.
#include "data/tilesets/polished_johto_palette_tables.h"

static const u16 sJohtoRedSpritePalettes[] = INCBIN_U16("graphics/object_events/polished_pokefan/time_palettes.bin");
static const u16 sJohtoBlueSpritePalettes[] = INCBIN_U16("graphics/object_events/polished_npc_palettes/blue_time.bin");
static const u16 sJohtoGreenSpritePalettes[] = INCBIN_U16("graphics/object_events/polished_npc_palettes/green_time.bin");
static const u16 sJohtoPinkSpritePalettes[] = INCBIN_U16("graphics/object_events/polished_npc_palettes/pink_time.bin");
static const u16 sJohtoPurpleSpritePalettes[] = INCBIN_U16("graphics/object_events/polished_npc_palettes/purple_time.bin");
static const u16 sJohtoBrownSpritePalettes[] = INCBIN_U16("graphics/object_events/polished_npc_palettes/brown_time.bin");

// The Violet/Ecruteak palette and Violet roof use source group 10.
// New Bark and Cherrygrove use groups 24 and 26. Interiors have fixed palettes without an override.
// Source roof groups are never interpreted as Emerald map groups.
struct PolishedJohtoMapPaletteRegistration
{
    u16 emeraldLayoutId;
    const struct Tileset *primaryTileset;
    const struct Tileset *secondaryTileset;
    u8 sourceMapGroup;
    u8 family;
    u8 overcastIndex; // Original GetOvercastIndex: 0 = normal, 1..3 overcast
};

static const struct PolishedJohtoMapPaletteRegistration sJohtoMapRegistrations[] =
{
    {LAYOUT_POLISHED_VIOLET_OUTSKIRTS,
     &gTileset_PolishedVioletOutdoorPrimary,
     &gTileset_PolishedNewBarkOutdoorSecondary,
     10, JOHTO_PALETTE_STANDARD, 0},
    {LAYOUT_POLISHED_VIOLET_CITY,
     &gTileset_PolishedVioletOutdoorPrimary,
     &gTileset_PolishedNewBarkOutdoorSecondary,
     10, JOHTO_PALETTE_VIOLET_ECRUTEAK, 0},
    {LAYOUT_POLISHED_ROUTE_31,
     &gTileset_PolishedNewBarkOutdoorPrimary,
     &gTileset_PolishedNewBarkOutdoorSecondary,
     26, JOHTO_PALETTE_STANDARD, 0},
    {LAYOUT_POLISHED_ROUTE_30,
     &gTileset_PolishedNewBarkOutdoorPrimary,
     &gTileset_PolishedNewBarkOutdoorSecondary,
     26, JOHTO_PALETTE_STANDARD, 0},
    {LAYOUT_POLISHED_CHERRYGROVE_CITY,
     &gTileset_PolishedNewBarkOutdoorPrimary,
     &gTileset_PolishedNewBarkOutdoorSecondary,
     26, JOHTO_PALETTE_STANDARD, 0},
    {LAYOUT_POLISHED_JOHTO_DEMO_OUTDOOR,
     &gTileset_PolishedJohtoDemoOutdoorPrimary,
     &gTileset_PolishedJohtoDemoOutdoorSecondary,
     24, JOHTO_PALETTE_STANDARD, 0},
    {LAYOUT_POLISHED_NEW_BARK_TOWN,
     &gTileset_PolishedNewBarkOutdoorPrimary,
     &gTileset_PolishedNewBarkOutdoorSecondary,
     24, JOHTO_PALETTE_STANDARD, 0},
    {LAYOUT_POLISHED_ROUTE_29,
     &gTileset_PolishedNewBarkOutdoorPrimary,
     &gTileset_PolishedNewBarkOutdoorSecondary,
     24, JOHTO_PALETTE_STANDARD, 0},
};

static const struct PolishedJohtoMapPaletteRegistration *FindJohtoMapRegistration(const struct MapLayout *layout)
{
    u32 i;

    if (layout == NULL || gMapHeader.mapLayout != layout)
        return NULL;

    // Using the layout *and* both tileset identities prevents a Hoenn map
    // with a similar numeric map-group/map-number from matching by accident.
    for (i = 0; i < ARRAY_COUNT(sJohtoMapRegistrations); i++)
    {
        const struct PolishedJohtoMapPaletteRegistration *registration = &sJohtoMapRegistrations[i];

        if (registration->emeraldLayoutId == 0
         || registration->primaryTileset == NULL
         || registration->secondaryTileset == NULL)
            continue;

        if (registration->emeraldLayoutId == gMapHeader.mapLayoutId
         && registration->primaryTileset == layout->primaryTileset
         && registration->secondaryTileset == layout->secondaryTileset)
            return registration;
    }

    return NULL;
}

bool8 PolishedJohtoIsRegisteredMapLayout(const struct MapLayout *mapLayout)
{
    return FindJohtoMapRegistration(mapLayout) != NULL;
}

// Polished Crystal's clock switches at 05:00, 09:00, 17:00 and 21:00.
enum TimeOfDay PolishedJohtoTimeFromHour(u32 hour)
{
    if (hour < 5 || hour >= 21)
        return TIME_NIGHT;
    if (hour < 9)
        return TIME_MORNING;
    if (hour < 17)
        return TIME_DAY;
    return TIME_EVENING;
}

static enum TimeOfDay GetJohtoTimeOfDay(void)
{
    RtcCalcLocalTime();
    return PolishedJohtoTimeFromHour(gLocalTime.hours);
}

// Emerald enum: MORNING, DAY, EVENING, NIGHT.
// Pinned Polished Crystal palette order: morn, day, nite, eve.
// Do NOT use enum TimeOfDay directly as the source palette array index.
static bool8 GetJohtoTimeIndices(enum TimeOfDay time, u8 *sourcePeriod, u8 *roofPeriod)
{
    switch (time)
    {
    case TIME_MORNING:
        *sourcePeriod = 0;
        *roofPeriod = 0;
        return TRUE;
    case TIME_DAY:
        *sourcePeriod = 1;
        *roofPeriod = 0; // Source roof colors: morn/day share one pair
        return TRUE;
    case TIME_NIGHT:
        *sourcePeriod = 2;
        *roofPeriod = 1;
        return TRUE;
    case TIME_EVENING:
        *sourcePeriod = 3;
        *roofPeriod = 2;
        return TRUE;
    default:
        return FALSE;
    }
}

bool8 PolishedJohtoComposePalette(enum PolishedJohtoPaletteFamily family,
                                enum TimeOfDay time, u8 sourceMapGroup,
                                u8 sourceOvercastIndex,
                                u16 output[JOHTO_GBA_PALETTE_COUNT][JOHTO_GBA_PALETTE_COLORS])
{
    const u16 (*roofPairs)[2];
    u8 sourcePeriod, roofPeriod;
    u32 bank, color;

    if (output == NULL || family >= JOHTO_PALETTE_FAMILY_COUNT
     || sourceMapGroup == 0 || sourceMapGroup > JOHTO_SOURCE_MAP_GROUP_COUNT
     || sourceOvercastIndex > JOHTO_SOURCE_OVERCAST_COUNT)
        return FALSE;

    // Overcast is selected ONLY by a verified original weather result.
    if ((sourceOvercastIndex > 0 && family != JOHTO_PALETTE_OVERCAST)
     || (sourceOvercastIndex == 0 && family == JOHTO_PALETTE_OVERCAST))
        return FALSE;

    if (!GetJohtoTimeIndices(time, &sourcePeriod, &roofPeriod))
        return FALSE;

    // GBA's 16-color banks: preserve all four original CGB RGB555 colors
    // exactly in slots 0..3, duplicate opaque CGB color 0 into slot 4,
    // and zero-pad the eleven unused slots.
    for (bank = 0; bank < JOHTO_GBA_PALETTE_COUNT; bank++)
    {
        for (color = 0; color < JOHTO_GBA_PALETTE_COLORS; color++)
        {
            if (color < 4)
                output[bank][color] = sPolishedJohtoPaletteColors[family][sourcePeriod][bank][color];
            else if (color == 4)
                // GBC BG color 0 is opaque, unlike GBA pixel index 0.
                // The authentic color is duplicated in GBA slot 4 so PNG
                // source color-0 pixels never turn transparent.
                output[bank][color] = sPolishedJohtoPaletteColors[family][sourcePeriod][bank][0];
            else
                output[bank][color] = 0;
        }
    }

    // Polished Crystal replaces ONLY colors 1 and 2 of BG palette 6.
    // Other source colors, including roof colors 0 and 3, remain untouched.
    if (sourceOvercastIndex > 0)
        roofPairs = sPolishedJohtoOvercastRoofColors[sourceOvercastIndex - 1];
    else
        roofPairs = sPolishedJohtoRoofColors[sourceMapGroup];

    output[6][1] = roofPairs[roofPeriod][0];
    output[6][2] = roofPairs[roofPeriod][1];
    return TRUE;
}

static const u16 sShrineCaretakerPalettes[] = INCBIN_U16("graphics/object_events/polished_npc_palettes/gray_time.bin");
static const u16 sOutskirtsFruitPalettes[] = INCBIN_U16("graphics/object_events/polished_npc_palettes/teal_time.bin");

bool8 PolishedJohtoTryApplySpritePalette(u8 paletteNum)
{
    u16 tag;
    u8 sourcePeriod, roofPeriod;
    const u16 *palettes;

    if (paletteNum >= 16)
        return FALSE;
    tag = GetSpritePaletteTagByPaletteNum(paletteNum);
    if (gMapHeader.mapLayoutId == LAYOUT_POLISHED_VIOLET_OUTSKIRTS_HOUSE && tag == OBJ_EVENT_PAL_TAG_POLISHED_NPC_BROWN)
    {
        LoadPaletteFast(&sShrineCaretakerPalettes[2 * 16], OBJ_PLTT_ID(paletteNum), PLTT_SIZE_4BPP);
        return TRUE;
    }
    if (!PolishedJohtoIsRegisteredMapLayout(gMapHeader.mapLayout))
        return FALSE;
    switch (tag)
    {
    case OBJ_EVENT_PAL_TAG_POLISHED_BG_GREEN:
        // Source COPY_BG_GREEN copies background palette 2 for Cut trees.
        LoadPaletteFast(&gPlttBufferUnfaded[2 * 16], OBJ_PLTT_ID(paletteNum), PLTT_SIZE_4BPP);
        return TRUE;
    case OBJ_EVENT_PAL_TAG_POLISHED_CHRIS:
    case OBJ_EVENT_PAL_TAG_POLISHED_POKEFAN:
        palettes = sJohtoRedSpritePalettes;
        break;
    case OBJ_EVENT_PAL_TAG_POLISHED_NPC_BLUE:
        palettes = sJohtoBlueSpritePalettes;
        break;
    case OBJ_EVENT_PAL_TAG_POLISHED_NPC_GREEN:
        palettes = sJohtoGreenSpritePalettes;
        break;
    case OBJ_EVENT_PAL_TAG_POLISHED_NPC_PINK:
        palettes = sJohtoPinkSpritePalettes;
        break;
    case OBJ_EVENT_PAL_TAG_POLISHED_NPC_PURPLE:
        palettes = sJohtoPurpleSpritePalettes;
        break;
    case OBJ_EVENT_PAL_TAG_POLISHED_NPC_BROWN:
        palettes = sJohtoBrownSpritePalettes;
        break;
    default:
        return FALSE;
    }
    if (!GetJohtoTimeIndices(GetJohtoTimeOfDay(), &sourcePeriod, &roofPeriod))
        return FALSE;

    if (gMapHeader.mapLayoutId == LAYOUT_POLISHED_VIOLET_OUTSKIRTS && tag == OBJ_EVENT_PAL_TAG_POLISHED_NPC_BLUE)
        palettes = sOutskirtsFruitPalettes;
    LoadPaletteFast(&palettes[sourcePeriod * 16], OBJ_PLTT_ID(paletteNum), PLTT_SIZE_4BPP);
    return TRUE;
}

// The renderer hooks call this only after the ordinary map palette loader.
// With NO registration this is a strict no-op. Future registration must
// resolve source map-specific special palettes, weather, priority layers,
// and GBA palette-0 backdrop policy first.
bool8 PolishedJohtoTryApplyRegisteredMapPalette(const struct MapLayout *mapLayout, bool8 skipFaded)
{
    const struct PolishedJohtoMapPaletteRegistration *registration = FindJohtoMapRegistration(mapLayout);
    u16 ALIGNED(4) palette[JOHTO_GBA_PALETTE_COUNT][JOHTO_GBA_PALETTE_COLORS];

    if (registration == NULL)
        return FALSE;

    if (!PolishedJohtoComposePalette((enum PolishedJohtoPaletteFamily)registration->family,
                                     GetJohtoTimeOfDay(), registration->sourceMapGroup,
                                     registration->overcastIndex, palette))
        return FALSE;

    if (skipFaded)
        CpuCopy16(palette, gPlttBufferUnfaded, sizeof(palette));
    else
        LoadPaletteFast(palette, 0, sizeof(palette));

    return TRUE;
}
