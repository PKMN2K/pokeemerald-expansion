#include "global.h"
#include "polished_moves.h"
#include "test/battle.h"

TEST("Polished Soundproof recognizes the three damaging sound moves in the source roster")
{
    for (enum Move move = MOVE_NONE; move < MOVES_COUNT; move++)
    {
        if (gPolishedMovePP[move] && !IsBattleMoveStatus(move))
        {
            bool32 sound = move == MOVE_BUG_BUZZ || move == MOVE_DISARMING_VOICE || move == MOVE_HYPER_VOICE;
            EXPECT_EQ(IsSoundMove(move), sound);
        }
    }
}

SINGLE_BATTLE_TEST("Soundproof makes sound moves fail against the ability user")
{
    GIVEN {
        ASSUME(IsSoundMove(MOVE_BOOMBURST));
        PLAYER(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_EXPLOUD) { Ability(ABILITY_SOUNDPROOF); }
    } WHEN {
        TURN { MOVE(player, MOVE_BOOMBURST); }
    } SCENE {
        ABILITY_POPUP(opponent, ABILITY_SOUNDPROOF);
        MESSAGE("It doesn't affect the opposing Exploud…");
        NONE_OF {
            ANIMATION(ANIM_TYPE_MOVE, MOVE_BOOMBURST, player);
            HP_BAR(opponent);
        }
    }
}

SINGLE_BATTLE_TEST("Polished Soundproof resolves Hyper Voice on consecutive turns of Protect, an open attack and Growl")
{
    enum Ability attackerAbility;
    PARAMETRIZE { attackerAbility = ABILITY_NONE; }
    PARAMETRIZE { attackerAbility = ABILITY_PRANKSTER; }
    GIVEN {
        ASSUME(B_POLISHED_MOVE_BALANCE);
        PLAYER(SPECIES_WIGGLYTUFF) { Ability(attackerAbility); Item(ITEM_BLUNDER_POLICY); }
        OPPONENT(SPECIES_EXPLOUD) { Ability(ABILITY_SOUNDPROOF); HP(200); MaxHP(200); }
    } WHEN {
        TURN { MOVE(player, MOVE_HYPER_VOICE); MOVE(opponent, MOVE_PROTECT); }
        TURN { MOVE(player, MOVE_HYPER_VOICE); MOVE(opponent, MOVE_SPLASH); }
        TURN { MOVE(player, MOVE_GROWL); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        MESSAGE("Wigglytuff used Hyper Voice!");
        if (attackerAbility == ABILITY_PRANKSTER) {
            ABILITY_POPUP(opponent, ABILITY_SOUNDPROOF);
            MESSAGE("It doesn't affect the opposing Exploud!");
        } else {
            NOT ABILITY_POPUP(opponent, ABILITY_SOUNDPROOF);
            MESSAGE("The opposing Exploud is protecting itself!");
        }
        MESSAGE("Wigglytuff used Hyper Voice!");
        ABILITY_POPUP(opponent, ABILITY_SOUNDPROOF);
        MESSAGE("It doesn't affect the opposing Exploud!");
        MESSAGE("Wigglytuff used Growl!");
        if (attackerAbility == ABILITY_PRANKSTER)
            NOT ABILITY_POPUP(opponent, ABILITY_SOUNDPROOF);
        else
            ABILITY_POPUP(opponent, ABILITY_SOUNDPROOF);
    } THEN {
        EXPECT_EQ(opponent->hp, 200);
        EXPECT_EQ(player->item, ITEM_BLUNDER_POLICY);
        EXPECT_EQ(opponent->statStages[STAT_ATK], DEFAULT_STAT_STAGE - (attackerAbility == ABILITY_PRANKSTER));
    }
}

SINGLE_BATTLE_TEST("Polished Soundproof keeps native protection and immunity text for Expansion-only Boomburst")
{
    GIVEN {
        PLAYER(SPECIES_WIGGLYTUFF) { Ability(ABILITY_PRANKSTER); }
        OPPONENT(SPECIES_EXPLOUD) { Ability(ABILITY_SOUNDPROOF); HP(200); MaxHP(200); }
    } WHEN {
        TURN { MOVE(player, MOVE_BOOMBURST); MOVE(opponent, MOVE_PROTECT); }
        TURN { MOVE(player, MOVE_BOOMBURST); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        MESSAGE("Wigglytuff used Boomburst!");
        NOT ABILITY_POPUP(opponent, ABILITY_SOUNDPROOF);
        MESSAGE("Wigglytuff used Boomburst!");
        ABILITY_POPUP(opponent, ABILITY_SOUNDPROOF);
        MESSAGE("It doesn't affect the opposing Exploud…");
    } THEN {
        EXPECT_EQ(opponent->hp, 200);
    }
}
