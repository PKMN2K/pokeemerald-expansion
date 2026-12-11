#include "global.h"
#include "test/battle.h"

SINGLE_BATTLE_TEST("Bulletproof makes ballistic moves fail against the ability user")
{
    GIVEN {
        ASSUME(IsBallisticMove(MOVE_ELECTRO_BALL));
        PLAYER(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_CHESPIN) { Ability(ABILITY_BULLETPROOF); }
    } WHEN {
        TURN { MOVE(player, MOVE_ELECTRO_BALL); }
    } SCENE {
        ABILITY_POPUP(opponent, ABILITY_BULLETPROOF);
        MESSAGE("It doesn't affect the opposing Chespin…");
        NONE_OF {
            ANIMATION(ANIM_TYPE_MOVE, MOVE_ELECTRO_BALL, player);
            HP_BAR(opponent);
        }
    }
}

SINGLE_BATTLE_TEST("Polished Bulletproof overrides Protect and a missed Focus Blast against Mold Breaker")
{
    GIVEN {
        ASSUME(B_POLISHED_MOVE_BALANCE);
        PLAYER(SPECIES_HERACROSS) { Ability(ABILITY_MOLD_BREAKER); Item(ITEM_BLUNDER_POLICY); }
        OPPONENT(SPECIES_CHESPIN) { Ability(ABILITY_BULLETPROOF); HP(160); MaxHP(160); }
    } WHEN {
        TURN { MOVE(player, MOVE_ROCK_BLAST); MOVE(opponent, MOVE_PROTECT); }
        TURN { MOVE(player, MOVE_FOCUS_BLAST, WITH_RNG(RNG_ACCURACY, FALSE)); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        MESSAGE("The opposing Chespin protected itself!");
        MESSAGE("Heracross used Rock Blast!");
        ABILITY_POPUP(opponent, ABILITY_BULLETPROOF);
        MESSAGE("It doesn't affect the opposing Chespin!");
        MESSAGE("Heracross used Focus Blast!");
        ABILITY_POPUP(opponent, ABILITY_BULLETPROOF);
        MESSAGE("It doesn't affect the opposing Chespin!");
    } THEN {
        EXPECT_EQ(opponent->hp, 160);
        EXPECT_EQ(player->item, ITEM_BLUNDER_POLICY);
        EXPECT_EQ(player->statStages[STAT_SPEED], DEFAULT_STAT_STAGE);
    }
}

SINGLE_BATTLE_TEST("Polished Bulletproof blocks Gyro Ball during Fly or Dig and permits Bullet Punch after landing")
{
    enum Move dodge;
    PARAMETRIZE { dodge = MOVE_FLY; }
    PARAMETRIZE { dodge = MOVE_DIG; }
    GIVEN {
        ASSUME(B_POLISHED_MOVE_BALANCE);
        PLAYER(SPECIES_CROBAT) { Ability(ABILITY_BULLETPROOF); Speed(100); HP(250); MaxHP(250); }
        OPPONENT(SPECIES_FORRETRESS) { Ability(ABILITY_STURDY); Speed(50); HP(500); MaxHP(500); }
    } WHEN {
        TURN { MOVE(player, dodge); MOVE(opponent, MOVE_GYRO_BALL); }
        TURN { SKIP_TURN(player); MOVE(opponent, MOVE_SPLASH); }
        TURN { MOVE(opponent, MOVE_BULLET_PUNCH); MOVE(player, MOVE_SPLASH); }
    } SCENE {
        MESSAGE("The opposing Forretress used Gyro Ball!");
        ABILITY_POPUP(player, ABILITY_BULLETPROOF);
        MESSAGE("It doesn't affect Crobat!");
        MESSAGE("The opposing Forretress used Bullet Punch!");
        NOT ABILITY_POPUP(player, ABILITY_BULLETPROOF);
        HP_BAR(player);
    } THEN { EXPECT_LT(player->hp, 250); }
}

SINGLE_BATTLE_TEST("Polished Bulletproof follows Ghost immunity and Scrappy on a missed projectile")
{
    enum Ability ability;
    PARAMETRIZE { ability = ABILITY_NONE; }
    PARAMETRIZE { ability = ABILITY_SCRAPPY; }
    GIVEN {
        ASSUME(B_POLISHED_MOVE_BALANCE);
        PLAYER(SPECIES_KANGASKHAN) { Ability(ability); Item(ITEM_BLUNDER_POLICY); }
        OPPONENT(SPECIES_GENGAR) { Ability(ABILITY_BULLETPROOF); HP(160); MaxHP(160); }
    } WHEN {
        TURN { MOVE(player, MOVE_FOCUS_BLAST, WITH_RNG(RNG_ACCURACY, FALSE)); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        MESSAGE("Kangaskhan used Focus Blast!");
        if (ability == ABILITY_SCRAPPY) {
            ABILITY_POPUP(opponent, ABILITY_BULLETPROOF);
            MESSAGE("It doesn't affect the opposing Gengar!");
        } else {
            NOT ABILITY_POPUP(opponent, ABILITY_BULLETPROOF);
            MESSAGE("Kangaskhan's attack missed!");
        }
    } THEN {
        EXPECT_EQ(opponent->hp, 160);
        EXPECT_EQ(player->item, ability == ABILITY_SCRAPPY ? ITEM_BLUNDER_POLICY : ITEM_NONE);
        EXPECT_EQ(player->statStages[STAT_SPEED], DEFAULT_STAT_STAGE + (ability == ABILITY_SCRAPPY ? 0 : 2));
    }
}

SINGLE_BATTLE_TEST("Polished Bulletproof keeps native Protect priority for Expansion-only Electro Ball")
{
    GIVEN {
        PLAYER(SPECIES_RAICHU);
        OPPONENT(SPECIES_CHESPIN) { Ability(ABILITY_BULLETPROOF); HP(160); MaxHP(160); }
    } WHEN {
        TURN { MOVE(player, MOVE_ELECTRO_BALL); MOVE(opponent, MOVE_PROTECT); }
        TURN { MOVE(player, MOVE_ELECTRO_BALL); MOVE(opponent, MOVE_SPLASH); }
    } SCENE {
        MESSAGE("Raichu used Electro Ball!");
        NOT ABILITY_POPUP(opponent, ABILITY_BULLETPROOF);
        MESSAGE("Raichu used Electro Ball!");
        ABILITY_POPUP(opponent, ABILITY_BULLETPROOF);
        MESSAGE("It doesn't affect the opposing Chespin…");
    } THEN { EXPECT_EQ(opponent->hp, 160); }
}
