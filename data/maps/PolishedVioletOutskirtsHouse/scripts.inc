@ Generated from pinned VioletOutskirtsHouse.asm: geography, static text and ambient residents.
PolishedVioletOutskirtsHouse_MapScripts::
	map_script MAP_SCRIPT_ON_LOAD, PolishedShrine_Setup
	map_script MAP_SCRIPT_ON_FRAME_TABLE, PolishedShrine_EntryTable
	.byte 0

PolishedVioletOutskirtsHouse_VioletOutskirtsHouseDustText::
	msgbox PolishedVioletOutskirtsHouse_VioletOutskirtsHouseDustText_Text, MSGBOX_SIGN
	end

PolishedVioletOutskirtsHouse_VioletOutskirtsHouseDustText_Text:
	.string "It's covered in a\nthick layer of\ldust.$"

PolishedVioletOutskirtsHouse_VioletOutskirtsHouseRadioText::
	msgbox PolishedVioletOutskirtsHouse_VioletOutskirtsHouseRadioText_Text, MSGBOX_SIGN
	end

PolishedVioletOutskirtsHouse_VioletOutskirtsHouseRadioText_Text:
	.string "It doesn't seem\nto work.$"

PolishedShrine_Setup::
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
PolishedShrine_FirstThanks:
	.string "…… ……\pYou found my\nfriend…\pIt would guide\ndeparted spirits\lto the next life…\pAs I tended to\ntheir graves…\p…… ……\pThat was so\nlong ago…\pNo one visits\nany more…\pThe graves are\nleft untended…\pBut you… still\ncame here…\p…… ……\pThank you…\pPlease take care\nof my… friend…$"

PolishedShrine_NotAlone:
	.string "You have a sense\nthat something\lis watching you…$"

PolishedShrine_OldShrine:
	.string "It's a very old\nshrine.$"

PolishedShrine_Ah:
	.string "…… …… ……\p…… …… ……\pAh!$"

PolishedShrine_StillAPresence:
	.string "The spirit is\ngone, but there's\lstill a presence…$"

PolishedShrine_NotSafeHere:
	.string "There's still a\nstrong presence.\pIt's not safe here!$"

PolishedShrine_CaretakerThankYou:
	.string "…… ……\pThank you…\ndear…$"
