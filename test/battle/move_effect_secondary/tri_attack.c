#include "global.h"
#include "test/battle.h"
#include "test/tri_attack.h"

ASSUMPTIONS
{
    ASSUME(MoveHasAdditionalEffect(MOVE_TRI_ATTACK, MOVE_EFFECT_RANDOM_FROM_LIST) == TRUE);
}

#if B_USE_FROSTBITE == TRUE
SINGLE_BATTLE_TEST("Tri Attack can inflict paralysis, burn or frostbite")
#else
SINGLE_BATTLE_TEST("Tri Attack can inflict paralysis, burn or freeze")
#endif
{
    u8 statusAnim;
    PARAMETRIZE { statusAnim = B_ANIM_STATUS_PRZ; }
    PARAMETRIZE { statusAnim = B_ANIM_STATUS_BRN; }
    PARAMETRIZE { statusAnim = (B_USE_FROSTBITE ? B_ANIM_STATUS_FRB : B_ANIM_STATUS_FRZ); }
    PASSES_RANDOMLY(1, 3, RNG_RANDOM_FROM_LIST);
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, MOVE_TRI_ATTACK); }
        TURN {}
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_TRI_ATTACK, player);
        HP_BAR(opponent);
        ANIMATION(ANIM_TYPE_STATUS, statusAnim, opponent);
        if (statusAnim == B_ANIM_STATUS_BRN) {
            STATUS_ICON(opponent, burn: TRUE);
        } else if (statusAnim == (B_USE_FROSTBITE ? B_ANIM_STATUS_FRB : B_ANIM_STATUS_FRZ)) {
            FREEZE_OR_FROSTBURN_STATUS(opponent, TRUE);
        } else if (statusAnim == B_ANIM_STATUS_PRZ) {
            STATUS_ICON(opponent, paralysis: TRUE);
        }
    }
}

#if B_USE_FROSTBITE == TRUE
SINGLE_BATTLE_TEST("Tri Attack cannot paralyze/burn/frostbite electric/fire/ice types respectively")
#else
SINGLE_BATTLE_TEST("Tri Attack cannot paralyze/burn/freeze electric/fire/ice types respectively")
#endif
{
    u8 statusAnim;
    enum Species species;
    u32 rng;
    PARAMETRIZE { statusAnim = B_ANIM_STATUS_PRZ; rng = TRI_PARALYSIS_INDEX; species = SPECIES_RAICHU; }
    PARAMETRIZE { statusAnim = B_ANIM_STATUS_BRN; rng = TRI_BURN_INDEX; species = SPECIES_ARCANINE; }
    PARAMETRIZE { statusAnim = B_ANIM_STATUS_FRZ; rng = TRI_FREEZE_INDEX; species = SPECIES_GLALIE; }
    GIVEN {
        WITH_CONFIG(B_PARALYZE_ELECTRIC, GEN_6);
        PLAYER(SPECIES_WOBBUFFET);
        OPPONENT(species);
    } WHEN {
        TURN { MOVE(player, MOVE_TRI_ATTACK, WITH_RNG(RNG_RANDOM_FROM_LIST, rng)); }
        TURN {}
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_TRI_ATTACK, player);
        HP_BAR(opponent);
        NONE_OF {
            ANIMATION(ANIM_TYPE_STATUS, statusAnim, opponent);
            if (statusAnim == B_ANIM_STATUS_BRN) {
                STATUS_ICON(opponent, burn: TRUE);
            } else if (statusAnim == B_ANIM_STATUS_FRZ) {
                FREEZE_OR_FROSTBURN_STATUS(opponent, TRUE);
            } else if (statusAnim == B_ANIM_STATUS_PRZ) {
                STATUS_ICON(opponent, paralysis: TRUE);
            }
        }
    }
}

#if B_USE_FROSTBITE == TRUE
SINGLE_BATTLE_TEST("Tri Attack cannot paralyze/burn/frostbite Pokémon with abilities preventing respective statuses")
#else
SINGLE_BATTLE_TEST("Tri Attack cannot paralyze/burn/freeze Pokémon with abilities preventing respective statuses")
#endif
{
    u8 statusAnim;
    enum Species species;
    enum Ability ability;
    u32 rng;
    PARAMETRIZE { statusAnim = B_ANIM_STATUS_PRZ; rng = TRI_PARALYSIS_INDEX; species = SPECIES_PERSIAN; ability = ABILITY_LIMBER; }
    PARAMETRIZE { statusAnim = B_ANIM_STATUS_PRZ; rng = TRI_PARALYSIS_INDEX; species = SPECIES_KOMALA; ability = ABILITY_COMATOSE; }
    PARAMETRIZE { statusAnim = B_ANIM_STATUS_BRN; rng = TRI_BURN_INDEX; species = SPECIES_DEWPIDER; ability = ABILITY_WATER_BUBBLE; }
    PARAMETRIZE { statusAnim = B_ANIM_STATUS_BRN; rng = TRI_BURN_INDEX; species = SPECIES_SEAKING; ability = ABILITY_WATER_VEIL; }
    PARAMETRIZE { statusAnim = B_ANIM_STATUS_BRN; rng = TRI_BURN_INDEX; species = SPECIES_KOMALA; ability = ABILITY_COMATOSE; }
    PARAMETRIZE { statusAnim = B_ANIM_STATUS_FRZ; rng = TRI_FREEZE_INDEX; species = SPECIES_CAMERUPT; ability = ABILITY_MAGMA_ARMOR; }
    PARAMETRIZE { statusAnim = B_ANIM_STATUS_FRZ; rng = TRI_FREEZE_INDEX; species = SPECIES_KOMALA; ability = ABILITY_COMATOSE; }

    GIVEN {
        PLAYER(SPECIES_WOBBUFFET);
        OPPONENT(species) { Ability(ability); }
    } WHEN {
        TURN { MOVE(player, MOVE_TRI_ATTACK, WITH_RNG(RNG_RANDOM_FROM_LIST, rng)); }
        TURN {}
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_TRI_ATTACK, player);
        HP_BAR(opponent);
        NONE_OF {
            ANIMATION(ANIM_TYPE_STATUS, statusAnim, opponent);
            if (statusAnim == B_ANIM_STATUS_BRN) {
                STATUS_ICON(opponent, burn: TRUE);
            } else if (statusAnim == B_ANIM_STATUS_FRZ) {
                FREEZE_OR_FROSTBURN_STATUS(opponent, TRUE);
            } else if (statusAnim == B_ANIM_STATUS_PRZ) {
                STATUS_ICON(opponent, paralysis: TRUE);
            }
        }
    }
}

#if B_USE_FROSTBITE == TRUE
SINGLE_BATTLE_TEST("Tri Attack cannot paralyze/burn/frostbite a mon which is already statused")
#else
SINGLE_BATTLE_TEST("Tri Attack cannot paralyze/burn/freeze a mon which is already statused")
#endif
{
    u8 statusAnim;
    u32 rng;
    PARAMETRIZE { statusAnim = B_ANIM_STATUS_PRZ; rng = TRI_PARALYSIS_INDEX; }
    PARAMETRIZE { statusAnim = B_ANIM_STATUS_BRN; rng = TRI_BURN_INDEX; }
    PARAMETRIZE { statusAnim = B_ANIM_STATUS_FRZ; rng = TRI_FREEZE_INDEX; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_WOBBUFFET) { Status1(STATUS1_SLEEP); }
    } WHEN {
        TURN { MOVE(player, MOVE_TRI_ATTACK, WITH_RNG(RNG_RANDOM_FROM_LIST, rng)); }
        TURN {}
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_TRI_ATTACK, player);
        HP_BAR(opponent);
        NONE_OF {
            ANIMATION(ANIM_TYPE_STATUS, statusAnim, opponent);
            if (statusAnim == B_ANIM_STATUS_BRN) {
                STATUS_ICON(opponent, burn: TRUE);
            } else if (statusAnim == B_ANIM_STATUS_FRZ) {
                FREEZE_OR_FROSTBURN_STATUS(opponent, TRUE);
            } else if (statusAnim == B_ANIM_STATUS_PRZ) {
                STATUS_ICON(opponent, paralysis: TRUE);
            }
        }
    }
}

SINGLE_BATTLE_TEST("Polished Tri Attack applies the selected status only after a successful chance check")
{
    static const u32 source[] = {STATUS1_PARALYSIS, STATUS1_FREEZE, STATUS1_BURN};
    static const u32 native[] = {STATUS1_BURN, STATUS1_PARALYSIS, B_USE_FROSTBITE ? STATUS1_FROSTBITE : STATUS1_FREEZE};
    u32 index = 0;
    bool32 passed = FALSE;
    struct BattlePokemon *user = player, *target = opponent;
    for (u32 side = 0; side < 2; side++)
        for (u32 i = 0; i < ARRAY_COUNT(source); i++)
            for (u32 roll = 0; roll < 2; roll++)
                PARAMETRIZE { user = side ? opponent : player; target = side ? player : opponent; index = i; passed = roll; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Ability(ABILITY_NONE); Speed(user == player ? 50 : 100); }
        OPPONENT(SPECIES_WOBBUFFET) { Ability(ABILITY_NONE); Speed(user == opponent ? 50 : 100); }
    } WHEN {
        TURN { MOVE(target, MOVE_SPLASH); MOVE(user, MOVE_TRI_ATTACK, secondaryEffect: passed, WITH_RNG(RNG_RANDOM_FROM_LIST, index)); }
    } THEN {
        EXPECT_EQ(target->status1, passed ? (B_POLISHED_MOVE_BALANCE ? source[index] : native[index]) : STATUS1_NONE);
        EXPECT_EQ(user->status1, STATUS1_NONE);
    }
}
