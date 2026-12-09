#include "global.h"
#include "test/battle.h"

SINGLE_BATTLE_TEST("Polished Forewarn uses the source listed power for dynamic and fixed damage moves")
{
    enum Move move = MOVE_RETURN;
    PARAMETRIZE { move = MOVE_RETURN; }
    PARAMETRIZE { move = MOVE_LOW_KICK; }
    PARAMETRIZE { move = MOVE_NIGHT_SHADE; }
    PARAMETRIZE { move = MOVE_SONIC_BOOM; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Ability(ABILITY_FOREWARN); }
        OPPONENT(SPECIES_WOBBUFFET) { Moves(move, MOVE_GUST, MOVE_SPLASH); }
    } WHEN { TURN { MOVE(opponent, MOVE_SPLASH); } }
    SCENE {
        ABILITY_POPUP(player, ABILITY_FOREWARN);
        if (B_POLISHED_MOVE_BALANCE) MESSAGE("Forewarn alerted Wobbuffet to the opposing Wobbuffet's Gust!");
        else {
            if (move == MOVE_RETURN) MESSAGE("Forewarn alerted Wobbuffet to the opposing Wobbuffet's Return!");
            if (move == MOVE_LOW_KICK) MESSAGE("Forewarn alerted Wobbuffet to the opposing Wobbuffet's Low Kick!");
            if (move == MOVE_NIGHT_SHADE) MESSAGE("Forewarn alerted Wobbuffet to the opposing Wobbuffet's Night Shade!");
            if (move == MOVE_SONIC_BOOM) MESSAGE("Forewarn alerted Wobbuffet to the opposing Wobbuffet's Sonic Boom!");
        }
    }
}

SINGLE_BATTLE_TEST("Polished Forewarn compares Counter at 120 despite the source comment saying 160")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Ability(ABILITY_FOREWARN); }
        OPPONENT(SPECIES_WOBBUFFET) { Moves(MOVE_COUNTER, MOVE_HYPER_BEAM, MOVE_SPLASH); }
    } WHEN { TURN { MOVE(opponent, MOVE_SPLASH); } }
    SCENE {
        ABILITY_POPUP(player, ABILITY_FOREWARN);
        MESSAGE("Forewarn alerted Wobbuffet to the opposing Wobbuffet's Hyper Beam!");
    }
}

SINGLE_BATTLE_TEST("Polished Forewarn does not activate against only status moves")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Ability(ABILITY_FOREWARN); }
        OPPONENT(SPECIES_WOBBUFFET) { Moves(MOVE_GROWL, MOVE_SPLASH); }
    } WHEN { TURN { MOVE(opponent, MOVE_SPLASH); } }
    SCENE {
        if (B_POLISHED_MOVE_BALANCE) NOT ABILITY_POPUP(player, ABILITY_FOREWARN);
        else ABILITY_POPUP(player, ABILITY_FOREWARN);
    }
}

SINGLE_BATTLE_TEST("Polished Forewarn chooses equal source powers uniformly")
{
    u32 count = 2;
    PARAMETRIZE { count = 2; }
    PARAMETRIZE { count = 3; }
    PARAMETRIZE { count = 4; }
    PASSES_RANDOMLY(1, count, RNG_FOREWARN);
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Ability(ABILITY_FOREWARN); }
        OPPONENT(SPECIES_WOBBUFFET) {
            Moves(MOVE_RETURN, MOVE_LOW_KICK, count >= 3 ? MOVE_NIGHT_SHADE : MOVE_SPLASH,
                  count == 4 ? MOVE_SEISMIC_TOSS : MOVE_NONE);
        }
    } WHEN { TURN { MOVE(opponent, MOVE_LOW_KICK); } }
    SCENE { MESSAGE("Forewarn alerted Wobbuffet to the opposing Wobbuffet's Return!"); }
}

SINGLE_BATTLE_TEST("Polished Forewarn retains native handling when optional moves are present")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Ability(ABILITY_FOREWARN); }
        OPPONENT(SPECIES_WOBBUFFET) { Moves(MOVE_FISSURE, MOVE_OVERHEAT, MOVE_SPLASH); }
    } WHEN { TURN { MOVE(opponent, MOVE_SPLASH); } }
    SCENE { MESSAGE("Forewarn alerted Wobbuffet to the opposing Wobbuffet's Fissure!"); }
}

SINGLE_BATTLE_TEST("Polished Anticipation ignores Thunder Wave despite its super effective type")
{
    GIVEN {
        PLAYER(SPECIES_MAGIKARP) { Ability(ABILITY_ANTICIPATION); }
        OPPONENT(SPECIES_WOBBUFFET) { Moves(MOVE_THUNDER_WAVE, MOVE_SPLASH); }
    } WHEN { TURN { MOVE(opponent, MOVE_SPLASH); } }
    SCENE {
        if (B_POLISHED_MOVE_BALANCE) NOT ABILITY_POPUP(player, ABILITY_ANTICIPATION);
        else ABILITY_POPUP(player, ABILITY_ANTICIPATION);
    }
}

SINGLE_BATTLE_TEST("Polished Anticipation accounts for Iron Ball on a Flying holder")
{
    enum Item item;
    PARAMETRIZE { item = ITEM_NONE; }
    PARAMETRIZE { item = ITEM_IRON_BALL; }
    GIVEN {
        PLAYER(SPECIES_ZUBAT) { Ability(ABILITY_ANTICIPATION); Item(item); Moves(MOVE_SPLASH); }
        OPPONENT(SPECIES_PSYDUCK) { Moves(MOVE_EARTHQUAKE, MOVE_SPLASH); }
    } WHEN { TURN { MOVE(opponent, MOVE_SPLASH); } }
    SCENE {
        if (B_POLISHED_MOVE_BALANCE && item == ITEM_IRON_BALL) MESSAGE("Zubat shuddered!");
        else NOT MESSAGE("Zubat shuddered!");
    }
}

SINGLE_BATTLE_TEST("Polished Anticipation checks Air Balloon immediately after Skill Swap")
{
    enum Item item;
    PARAMETRIZE { item = ITEM_NONE; }
    PARAMETRIZE { item = ITEM_AIR_BALLOON; }
    GIVEN {
        PLAYER(SPECIES_JOLTEON) { Ability(ABILITY_VOLT_ABSORB); Item(item); Moves(MOVE_SKILL_SWAP); Speed(100); }
        OPPONENT(SPECIES_EEVEE) { Ability(ABILITY_ANTICIPATION); Moves(MOVE_EARTHQUAKE, MOVE_SPLASH); Speed(50); }
    } WHEN { TURN { MOVE(player, MOVE_SKILL_SWAP); MOVE(opponent, MOVE_SPLASH); } }
    SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_SKILL_SWAP, player);
        if (B_POLISHED_MOVE_BALANCE && item == ITEM_AIR_BALLOON) NOT MESSAGE("Jolteon shuddered!");
        else MESSAGE("Jolteon shuddered!");
        ANIMATION(ANIM_TYPE_MOVE, MOVE_SPLASH, opponent);
    }
}

SINGLE_BATTLE_TEST("Polished Anticipation sees Fighting threats from Scrappy and Mind's Eye against Ghost")
{
    enum Species attacker;
    enum Ability ability;
    PARAMETRIZE { attacker = SPECIES_MILTANK; ability = ABILITY_THICK_FAT; }
    PARAMETRIZE { attacker = SPECIES_MILTANK; ability = ABILITY_SCRAPPY; }
    PARAMETRIZE { attacker = SPECIES_URSALUNA_BLOODMOON; ability = ABILITY_MINDS_EYE; }
    GIVEN {
        PLAYER(SPECIES_SPIRITOMB) { Ability(ABILITY_ANTICIPATION); Moves(MOVE_SPLASH); }
        OPPONENT(attacker) { Ability(ability); Moves(MOVE_BRICK_BREAK, MOVE_SPLASH); }
    } WHEN { TURN { MOVE(opponent, MOVE_SPLASH); } }
    SCENE {
        if (B_POLISHED_MOVE_BALANCE && ability != ABILITY_THICK_FAT) MESSAGE("Spiritomb shuddered!");
        else NOT MESSAGE("Spiritomb shuddered!");
    }
}
