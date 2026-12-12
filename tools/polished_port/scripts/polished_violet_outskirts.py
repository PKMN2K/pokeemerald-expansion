"""The cemetery shrine encounter, beside Violet City's northern connection."""
import re
import struct
import tempfile
from pathlib import Path

from convert_player_walking import _read_png_2bit_grayscale, _write_indexed_4bit_png
from polished_route29 import object_at
from polished_route30 import palette

MAPS = {"VioletOutskirts": "VIOLET_OUTSKIRTS", "VioletOutskirtsHouse": "VIOLET_OUTSKIRTS_HOUSE"}


def assets(files, palette_rows):
    from build_mon_pictures import source_frames, tile_bytes
    colors = files["gfx/items/key_items.pal"].decode().split("; SILPHSCOPE2\n")[1].split(";")[0]
    shades = [tuple(map(int, rgb)) for rgb in re.findall(r"RGB\s+(\d+),\s*(\d+),\s*(\d+)", colors)]
    assert len(shades) == 2
    with tempfile.TemporaryDirectory() as tmp:
        src, pic = Path(tmp)/"source.png", Path(tmp)/"icon.png"
        src.write_bytes(files["gfx/items/silphscope2.png"])
        w, h, pixels = _read_png_2bit_grayscale(src)
        assert (w, h) == (24, 24)
        _write_indexed_4bit_png(pic, [[3 - pixel for pixel in row] for row in pixels])
        icon = pic.read_bytes()
    colors = re.findall(r"^\s*ow_npc_pal_const (\w+)", files["constants/sprite_data_constants.asm"].decode(), re.M)
    objects = palette_rows(files["gfx/overworld/npc_sprites.pal"].decode())
    output = {"graphics/items/icons/polished_silphscope2.png": icon,
              "graphics/items/icon_palettes/polished_silphscope2.pal": palette(shades)}
    ghost, = source_frames(files["gfx/battle/ghost.png"], True)
    output["graphics/pokemon/polished_shrine_ghost/front.bin"] = b"".join(tile_bytes(ghost))
    for name in ("GRAY", "TEAL"):
        start = colors.index(name)
        output[f"graphics/object_events/polished_npc_palettes/{name.lower()}_time.bin"] = b"".join(
            struct.pack("<16H", *objects[time * 20 + start], *([0] * 12)) for time in range(4))
    return output


def wild_entries(files):
    from build_pokemon_forms import wild_mon
    from polished_sprout import SLOT_ASSIGNMENT
    grass = files["data/wild/johto_grass.asm"].decode().split("def_grass_wildmons VIOLET_OUTSKIRTS\n")[1].split("end_grass_wildmons")[0]
    assert "10 percent, 10 percent, 10 percent" in grass
    slots = []
    for sign, magnitude, species in re.findall(r"wildmon LEVEL_FROM_BADGES ([+-]) (\d+), (\w+)", grass):
        offset = int(sign + magnitude)
        slots.append(dict(wild_mon(max(2, 4 + offset), species), polished_badge_level=178 + offset))
    assert len(slots) == 21
    return [dict(map="MAP_POLISHED_VIOLET_OUTSKIRTS", base_label="gPolishedVioletOutskirts_" + period,
                 always_time_of_day=True, land_mons=dict(encounter_rate=18, mons=[slots[7*i + j] for j in SLOT_ASSIGNMENT]))
            for i, period in enumerate(("Morning", "Day", "Night"))]


def events(name, script, header, text, define):
    if name == "VioletOutskirts":
        header["connections"] = [dict(map="MAP_POLISHED_VIOLET_CITY", offset=0, direction="down")]
        header["object_events"].append(object_at("LOCALID_OUTSKIRTS_RAWST", "VAR_A", 2, 10, "PolishedOutskirts_Rawst"))
        header["object_events"].append(object_at("LOCALID_OUTSKIRTS_PP_UP", "POLISHED_BALL_RED", 14, 24,
                                                "PolishedOutskirts_PPUp", "FLAG_POLISHED_VIOLET_PP_UP"))
        return ("\tmap_script MAP_SCRIPT_ON_LOAD, PolishedOutskirts_Setup\n"
                "\tmap_script MAP_SCRIPT_ON_RETURN_TO_FIELD, PolishedOutskirts_Setup\n"), """PolishedOutskirts_Setup::
    special PolishedFruitRefreshAll
    end
PolishedOutskirts_Rawst::
    setvar VAR_0x8005, 5
    goto PolishedFruit_Interact
PolishedOutskirts_PPUp::
    finditem ITEM_PP_UP
    end
""", {"shrine": "VioletOutskirtsHouse", "deferred": ["Hidden Grotto", "Route 42 connection"]}
    header["bg_events"].append(dict(type="sign", x=0, y=1, elevation=0, player_facing_dir="BG_EVENT_PLAYER_FACING_ANY",
                                    script="PolishedShrine_Investigate"))
    npc = object_at("LOCALID_SHRINE_CARETAKER", "POLISHED_GRANNY", 2, 3, "PolishedShrine_Caretaker",
                    "FLAG_TEMP_1")
    npc["movement_type"] = "MOVEMENT_TYPE_FACE_RIGHT"
    header["object_events"].append(npc)
    assert "loadvar VAR_BATTLETYPE, BATTLETYPE_GHOST\n\tloadwildmon TYPHLOSION, HISUIAN_FORM, 60" in script
    hooks = ("\tmap_script MAP_SCRIPT_ON_LOAD, PolishedShrine_Setup\n"
             "\tmap_script MAP_SCRIPT_ON_FRAME_TABLE, PolishedShrine_EntryTable\n")
    code = """PolishedShrine_Setup::
    clearflag FLAG_TEMP_1
    goto_if_set FLAG_POLISHED_CAUGHT_SHRINE_GHOST, PolishedShrine_End
    setflag FLAG_TEMP_1
PolishedShrine_End::
    end
PolishedShrine_EntryTable::
    map_script_2 VAR_TEMP_0, 0, PolishedShrine_Entry
    .2byte 0
PolishedShrine_Entry::
    setvar VAR_TEMP_0, 1
    goto_if_set FLAG_POLISHED_CAUGHT_SHRINE_GHOST, PolishedShrine_End
    msgbox PolishedShrine_NotAlone, MSGBOX_DEFAULT
    end
PolishedShrine_Investigate::
    lockall
    goto_if_eq VAR_TEMP_1, 1, PolishedShrine_StillHere
    goto_if_eq VAR_TEMP_1, 2, PolishedShrine_Unsafe
    msgbox PolishedShrine_OldShrine, MSGBOX_DEFAULT
    goto_if_set FLAG_POLISHED_CAUGHT_SHRINE_GHOST, PolishedShrine_Done
    msgbox PolishedShrine_Ah, MSGBOX_DEFAULT
    closemessage
    setwildbattle SPECIES_TYPHLOSION_HISUI, 60
    special StartPolishedShrineBattle
    waitstate
    specialvar VAR_RESULT, GetBattleOutcome
    goto_if_eq VAR_RESULT, B_OUTCOME_CAUGHT, PolishedShrine_Caught
    checkitem ITEM_POLISHED_SILPHSCOPE2
    goto_if_eq VAR_RESULT, FALSE, PolishedShrine_NotIdentified
    setvar VAR_TEMP_1, 1
PolishedShrine_StillHere::
    msgbox PolishedShrine_StillAPresence, MSGBOX_DEFAULT
    goto PolishedShrine_Done
PolishedShrine_NotIdentified::
    setvar VAR_TEMP_1, 2
PolishedShrine_Unsafe::
    msgbox PolishedShrine_NotSafeHere, MSGBOX_DEFAULT
    goto PolishedShrine_Done
PolishedShrine_Caught::
    setflag FLAG_POLISHED_CAUGHT_SHRINE_GHOST
    clearflag FLAG_TEMP_1
    addobject LOCALID_SHRINE_CARETAKER
PolishedShrine_Done::
    releaseall
    end
PolishedShrine_Caretaker::
    lock
    faceplayer
    goto_if_set FLAG_POLISHED_MET_SHRINE_CARETAKER, PolishedShrine_AfterThanks
    setflag FLAG_POLISHED_MET_SHRINE_CARETAKER
    msgbox PolishedShrine_FirstThanks, MSGBOX_DEFAULT
    goto PolishedShrine_Done
PolishedShrine_AfterThanks::
    msgbox PolishedShrine_CaretakerThankYou, MSGBOX_DEFAULT
    goto PolishedShrine_Done
"""
    first = script.split("jumpthistextfaceplayer\n", 1)[1].split("VioletOutskirtsHouseOldShrineText:", 1)[0]
    code += define("PolishedShrine_FirstThanks", text("FirstThanks:\n" + first, "FirstThanks"))
    for label in ("NotAlone", "OldShrine", "Ah", "StillAPresence", "NotSafeHere", "CaretakerThankYou"):
        code += define("PolishedShrine_" + label, text(script, "VioletOutskirtsHouse" + label + "Text"))
    return hooks, code, dict(species="TYPHLOSION_HISUI", level=60, reveal="SILPHSCOPE2", retry="map reentry")
