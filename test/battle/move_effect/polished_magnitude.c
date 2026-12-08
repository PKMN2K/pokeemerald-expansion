#include "global.h"
#include "test/battle.h"

SINGLE_BATTLE_TEST("Polished Magnitude uses inclusive byte thresholds on both sides")
{
    static const u8 lastByte[] = {13, 38, 89, 166, 217, 242, 255};
    static const u8 nativeLast[] = {4, 14, 34, 64, 84, 94, 99};
    struct BattlePokemon *user = player;
    u32 level = 0, roll = 0;
    for (u32 side = 0; side < 2; side++)
        for (u32 row = 0; row < ARRAY_COUNT(lastByte); row++)
            for (u32 end = 0; end < 2; end++)
                PARAMETRIZE {
                    user = side ? opponent : player;
                    level = row + 4;
                    const u8 *last = B_POLISHED_MOVE_BALANCE ? lastByte : nativeLast;
                    roll = end ? last[row] : (row ? last[row - 1] + 1 : 0);
                }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(user, MOVE_MAGNITUDE, WITH_RNG(RNG_MAGNITUDE, roll)); }
    } SCENE {
        if (level == 4) MESSAGE("Magnitude 4!");
        if (level == 5) MESSAGE("Magnitude 5!");
        if (level == 6) MESSAGE("Magnitude 6!");
        if (level == 7) MESSAGE("Magnitude 7!");
        if (level == 8) MESSAGE("Magnitude 8!");
        if (level == 9) MESSAGE("Magnitude 9!");
        if (level == 10) MESSAGE("Magnitude 10!");
        ANIMATION(ANIM_TYPE_MOVE, MOVE_MAGNITUDE, user);
    }
}

SINGLE_BATTLE_TEST("Polished Magnitude announces its strength before Protect and discards the blocked critical")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Speed(100); MovesWithPP({MOVE_MAGNITUDE, 10}); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(50); }
    } WHEN {
        TURN { MOVE(opponent, MOVE_PROTECT); MOVE(player, MOVE_MAGNITUDE, criticalHit: TRUE, WITH_RNG(RNG_MAGNITUDE, 13)); }
        TURN { MOVE(player, MOVE_MAGNITUDE, criticalHit: FALSE, WITH_RNG(RNG_MAGNITUDE, 14)); }
    } SCENE {
        if (B_POLISHED_MOVE_BALANCE) MESSAGE("Magnitude 4!");
        else MESSAGE("Magnitude 5!");
        NOT HP_BAR(opponent);
        MESSAGE("Magnitude 5!");
        HP_BAR(opponent);
        NOT MESSAGE("A critical hit!");
    } THEN {
        EXPECT_EQ(player->pp[0], 8);
        EXPECT_EQ(gPartyCriticalHits[0], 0);
    }
}

SINGLE_BATTLE_TEST("Polished Magnitude rerolls and announces the second Parental Bond strike")
{
    GIVEN {
        PLAYER(SPECIES_KANGASKHAN) { Ability(ABILITY_PARENTAL_BOND); MovesWithPP({MOVE_MAGNITUDE, 10}); }
        OPPONENT(SPECIES_WOBBUFFET) { MaxHP(500); HP(500); }
    } WHEN {
        TURN { MOVE(player, MOVE_MAGNITUDE, WITH_RNG(RNG_MAGNITUDE, 0), WITH_RNG_AFTER_FIRST_HIT(RNG_MAGNITUDE, 99)); }
    } SCENE {
        MESSAGE("Magnitude 4!");
        HP_BAR(opponent);
        if (B_POLISHED_MOVE_BALANCE) MESSAGE("Magnitude 7!");
        else NOT MESSAGE("Magnitude 7!");
        HP_BAR(opponent);
    } THEN {
        EXPECT_EQ(player->pp[0], 9);
    }
}

DOUBLE_BATTLE_TEST("Polished Magnitude retains native spread rolls in optional doubles")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET);
        PLAYER(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(playerLeft, MOVE_MAGNITUDE, WITH_RNG(RNG_MAGNITUDE, 99)); }
    } SCENE {
        MESSAGE("Magnitude 10!");
        ANIMATION(ANIM_TYPE_MOVE, MOVE_MAGNITUDE, playerLeft);
        NOT MESSAGE("Magnitude 10!");
    }
}
