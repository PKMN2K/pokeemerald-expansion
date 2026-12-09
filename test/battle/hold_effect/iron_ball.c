#include "global.h"
#include "test/battle.h"

ASSUMPTIONS{
    ASSUME(gItemsInfo[ITEM_IRON_BALL].holdEffect == HOLD_EFFECT_IRON_BALL);
}

SINGLE_BATTLE_TEST("Ground-type moves do neutral damage to non-grounded Flying types holding Iron Ball regardless of other typings (Gen5+)")
{
    u32 config;
    enum Move move;
    PARAMETRIZE { config = GEN_4; move = MOVE_EARTHQUAKE; }
    PARAMETRIZE { config = GEN_5; move = MOVE_EARTHQUAKE; }
    PARAMETRIZE { config = GEN_5; move = MOVE_HIGH_HORSEPOWER; }
    GIVEN {
        WITH_CONFIG(B_IRON_BALL, config);
        PLAYER(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_SKARMORY) { Item(ITEM_IRON_BALL); }
    } WHEN {
        TURN { MOVE(player, move); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, move, player);
        if (config >= GEN_5 && !(B_POLISHED_MOVE_BALANCE && move == MOVE_EARTHQUAKE)) {
            NONE_OF {
                MESSAGE("It's super effective!");
            }
        } else {
            MESSAGE("It's super effective!");
        }
    }
}

SINGLE_BATTLE_TEST("Polished Dig keeps the other type's matchup after an Iron Ball grounds the target")
{
    enum Species species;
    PARAMETRIZE { species = SPECIES_ZUBAT; }
    PARAMETRIZE { species = SPECIES_SCYTHER; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Speed(100); }
        OPPONENT(species) { Speed(50); Item(ITEM_IRON_BALL); Moves(MOVE_SPLASH); }
    } WHEN {
        TURN { MOVE(player, MOVE_DIG); MOVE(opponent, MOVE_SPLASH); }
        TURN { SKIP_TURN(player); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_DIG, player);
        NOT HP_BAR(opponent);
        ANIMATION(ANIM_TYPE_MOVE, MOVE_SPLASH, opponent);
        MESSAGE("Wobbuffet used Dig!");
        ANIMATION(ANIM_TYPE_MOVE, MOVE_DIG, player);
        HP_BAR(opponent);
        if (B_POLISHED_MOVE_BALANCE) {
            if (species == SPECIES_ZUBAT)
                MESSAGE("It's super effective!");
            else
                MESSAGE("It's not very effective…");
        } else {
            NONE_OF {
                MESSAGE("It's super effective!");
                MESSAGE("It's not very effective…");
            }
        }
    }
}
