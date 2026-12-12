@ Generated from pinned VioletOutskirts.asm: geography, static text and ambient residents.
PolishedVioletOutskirts_MapScripts::
	map_script MAP_SCRIPT_ON_LOAD, PolishedOutskirts_Setup
	map_script MAP_SCRIPT_ON_RETURN_TO_FIELD, PolishedOutskirts_Setup
	.byte 0

PolishedVioletOutskirts_VioletOutskirtsCemeterySignText::
	msgbox PolishedVioletOutskirts_VioletOutskirtsCemeterySignText_Text, MSGBOX_SIGN
	end

PolishedVioletOutskirts_VioletOutskirtsCemeterySignText_Text:
	.string "Violet Cemetery\nCaretaker's House$"

PolishedVioletOutskirts_VioletOutskirtsHeadstoneText::
	msgbox PolishedVioletOutskirts_VioletOutskirtsHeadstoneText_Text, MSGBOX_SIGN
	end

PolishedVioletOutskirts_VioletOutskirtsHeadstoneText_Text:
	.string "It's too faded\nto read…$"

PolishedOutskirts_Setup::
    special PolishedFruitRefreshAll
    end
PolishedOutskirts_Rawst::
    setvar VAR_0x8005, 5
    goto PolishedFruit_Interact
PolishedOutskirts_PPUp::
    finditem ITEM_PP_UP
    end
