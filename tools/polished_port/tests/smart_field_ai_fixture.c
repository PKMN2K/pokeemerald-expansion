#include "global.h"
#include "data.h"
#include "battle.h"
#include "battle_main.h"
#include "battle_setup.h"
#include "event_data.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "party_menu.h"
#include "pokemon.h"
#include "polished_trainers.h"
#include "random.h"
#include "save.h"
#include "constants/opponents.h"

struct TacticsInput {
    u32 targetStatus;
    enum Move selected, last, seen0, seen1, seen2, seen3;
    u16 damage, matchup;
    u8 cached, best;
    bool8 userGhost, userReserve, targetReserve, shell, trapped, charged, cursed, perish;
    enum Type type1, type2;
    enum Ability userAbility, targetAbility;
    bool8 powerHerb, ring, inverse, seenProtection, targetSeeded;
    s8 userEvasion, targetAccuracy;
    u8 spikes, hidden, stat;
    s8 userOffset, targetOffset;
    bool8 ghost, partyStatus, safeguard, reflect, lightScreen, ownSafeguard;
    u8 targetConfused, targetSpikes, toxicSpikes;
    bool8 focusEnergy, transformed, substitute, disabled, encored, meanLook, futureSight, destinyBond, oppositeGender;
    bool8 targetWrapped, targetInLove, targetIdentified, targetRolling, targetLockOn;
    bool8 userWrapped, userSeeded, userRage, userProtected, userInLove, userConfused;
};

static const struct {
    enum Move moves[4];
    u16 hp, maxHP, targetHP, seed, next;
    u16 weather, userWeather;
    u8 mask, basicDiscouraged;
    s8 delta[4];
    u16 userSpeed, targetSpeed;
    bool8 trickRoom, targetFirstTurn;
    u16 targetMaxHP;
    u8 attackStage;
    bool8 lastMonAgainstReserve;
    s8 accuracy, evasion, spDefense; // Stage offsets from neutral.
    bool8 minimized, earlyBird;
    u32 status;
    struct TacticsInput tactics;
} sCases[] = {
/* SOURCE CASES */
};

EWRAM_DATA volatile u32 gSmartAudit[3] = {0};
const volatile u32 gSmartLayout[] = {
    offsetof(struct AiBattleData, finalScore[B_BATTLER_1][B_BATTLER_0]),
    offsetof(struct BattleResults, battleTurnCounter),
    MOVE_RECOVER, MOVE_RAIN_DANCE, MOVE_POLISHED_HEALING_LIGHT, MOVE_TRICK_ROOM, MOVE_SPLASH, MOVE_EXPLOSION, MOVE_PAIN_SPLIT,
    MOVE_SLEEP_TALK, MOVE_SACRED_FIRE, MOVE_SPORE, MOVE_DREAM_EATER, MOVE_HEAL_BELL, MOVE_DESTINY_BOND, MOVE_SOLAR_BEAM, MOVE_GIGA_DRAIN, MOVE_GUST, MOVE_EARTHQUAKE,
    offsetof(struct BattleStruct, polishedChoiceMove[B_BATTLER_1]),
    MOVE_QUICK_ATTACK, MOVE_ROAR, MOVE_PERISH_SONG, MOVE_ENCORE, MOVE_COUNTER, MOVE_MIRROR_COAT,
    MOVE_REFLECT, MOVE_LIGHT_SCREEN, MOVE_CONFUSE_RAY, MOVE_SWAGGER, MOVE_SUNNY_DAY,
    MOVE_ICE_BEAM, MOVE_CRUNCH, MOVE_FOCUS_ENERGY, MOVE_LEECH_SEED, MOVE_BATON_PASS,
    MOVE_FORESIGHT, MOVE_BRICK_BREAK, MOVE_PSYCHIC, MOVE_SHADOW_BALL,
    MOVE_POISONPOWDER, MOVE_DARK_PULSE, MOVE_BUG_BUZZ, MOVE_CUT, MOVE_HIDDEN_POWER, MOVE_AERIAL_ACE, MOVE_ROCK_SLIDE,
    MOVE_DRAGON_RAGE, MOVE_DRAGON_CLAW, MOVE_HYPER_VOICE, MOVE_MOONBLAST, MOVE_SPIKES, MOVE_SURF, MOVE_HYPNOSIS,
    MOVE_THUNDER_WAVE, MOVE_WILL_O_WISP, MOVE_TOXIC, MOVE_WATER_PULSE, MOVE_DOUBLE_KICK, MOVE_BONEMERANG, MOVE_MAGNITUDE,
    MOVE_SEISMIC_TOSS, MOVE_NIGHT_SHADE, MOVE_SUPER_FANG, MOVE_KNOCK_OFF,
};

static void CheckScores(void)
{
    u16 ime = REG_IME;
    REG_IME = 0;
    for (u32 i = 0; i < ARRAY_COUNT(sCases); i++)
    {
        struct BattlePokemon user = {.hp = sCases[i].hp, .maxHP = sCases[i].maxHP};
        struct BattlePokemon target = {.hp = sCases[i].targetHP, .maxHP = sCases[i].targetMaxHP};
        s32 scores[] = {100, 100, 100, 100};
        const struct TacticsInput *t = &sCases[i].tactics;
        for (u32 stat = STAT_ATK; stat <= STAT_EVASION; stat++)
            user.statStages[stat] = target.statStages[stat] = DEFAULT_STAT_STAGE;
        user.statStages[STAT_ATK] = sCases[i].attackStage;
        user.statStages[STAT_ACC] = DEFAULT_STAT_STAGE + sCases[i].accuracy;
        user.statStages[STAT_SPDEF] = DEFAULT_STAT_STAGE + sCases[i].spDefense;
        user.status1 = sCases[i].status;
        target.statStages[STAT_EVASION] = DEFAULT_STAT_STAGE + sCases[i].evasion;
        target.volatiles.minimize = sCases[i].minimized;
        if (t->stat != STAT_HP)
        {
            user.statStages[t->stat] = DEFAULT_STAT_STAGE + t->userOffset;
            target.statStages[t->stat] = DEFAULT_STAT_STAGE + t->targetOffset;
        }
        user.volatiles.wrapTurns = t->userWrapped;
        user.volatiles.leechSeed = t->userSeeded;
        user.volatiles.rage = t->userRage;
        user.volatiles.consecutiveMoveUses = t->userProtected;
        user.volatiles.infatuation = t->userInLove;
        user.volatiles.confusionTimer = t->userConfused;
        user.statStages[STAT_EVASION] += t->userEvasion;
        target.statStages[STAT_ACC] += t->targetAccuracy;
        target.volatiles.leechSeed = t->targetSeeded;
        target.volatiles.confusionTimer = t->targetConfused;
        user.volatiles.focusEnergy = t->focusEnergy;
        user.volatiles.transformed = t->transformed;
        user.volatiles.substituteHP = t->substitute;
        user.volatiles.destinyBond = t->destinyBond;
        target.volatiles.disableTimer = t->disabled;
        target.volatiles.encoreTimer = t->encored;
        target.volatiles.escapePrevention = t->meanLook;
        target.status1 = t->targetStatus;
        target.volatiles.wrapTurns = t->targetWrapped;
        target.volatiles.infatuation = t->targetInLove;
        target.volatiles.cursed = t->cursed;
        target.volatiles.perishSong = t->perish;
        target.volatiles.foresight = t->targetIdentified;
        target.volatiles.rolloutTimer = t->targetRolling;
        target.volatiles.lockOn = t->targetLockOn;
        target.volatiles.semiInvulnerable = t->hidden;
        memcpy(user.moves, sCases[i].moves, sizeof(user.moves));
        const enum Move seen[] = {t->seen0, t->seen1, t->seen2, t->seen3};
        memcpy(gPolishedPlayerUsedMoves, seen, sizeof(seen));
        SeedRng(sCases[i].seed);
        struct PolishedSmartAiContext context = {
            .targetTypes = {t->type1 ? t->type1 : TYPE_NORMAL, t->type2 ? t->type2 : TYPE_NORMAL, TYPE_MYSTERY},
            .targetLastMove = t->last, .targetMatchup = t->matchup, .switchScore = t->cached, .bestReserveScore = t->best,
            .priorityDamage = {t->damage, t->damage, t->damage, t->damage},
            .userGhost = t->userGhost, .userReserve = t->userReserve, .targetReserve = t->targetReserve,
            .targetShedShell = t->shell, .targetTrapped = t->trapped, .targetCharging = t->charged,
            .targetSelectedMove = t->selected, .userAbility = t->userAbility, .targetAbility = t->targetAbility,
            .powerHerb = t->powerHerb, .targetRing = t->ring, .seenProtection = t->seenProtection,
            .earlyBird = sCases[i].earlyBird, .spikes = t->spikes,
            .targetGhost = t->ghost, .partyHasStatus = t->partyStatus,
            .weather = sCases[i].weather, .userWeather = sCases[i].userWeather,
            .userSpeed = sCases[i].userSpeed, .targetSpeed = sCases[i].targetSpeed,
            .trickRoom = sCases[i].trickRoom, .targetFirstTurn = sCases[i].targetFirstTurn,
            .lastMonAgainstReserve = sCases[i].lastMonAgainstReserve,
        };
        gMain.inBattle = t->inverse;
        gBattleTypeFlags = t->inverse ? BATTLE_TYPE_TRAINER : 0;
        TRAINER_BATTLE_PARAM.opponentA = t->inverse ? TRAINER_PC_INVER_1 : 0;
        u32 userSide = (t->reflect ? SIDE_STATUS_REFLECT : 0) | (t->lightScreen ? SIDE_STATUS_LIGHTSCREEN : 0)
                    | (t->ownSafeguard ? SIDE_STATUS_SAFEGUARD : 0);
        struct PolishedBasicAiContext basic = {
            .userSide = userSide, .targetSide = t->safeguard ? SIDE_STATUS_SAFEGUARD : 0, .weather = context.weather,
            .userSpeed = context.userSpeed, .targetSpeed = context.targetSpeed, .trickRoom = context.trickRoom,
            .userGhost = t->userGhost, .oppositeGender = t->oppositeGender, .futureSight = t->futureSight,
            .userPartyHP = t->userReserve, .targetPartyHP = t->targetReserve,
            .spikes = t->targetSpikes, .toxicSpikes = t->toxicSpikes,
        };
        PolishedScoreBasicMoves(&user, &target, sCases[i].mask, &basic, scores);
        for (u32 slot = 0; slot < MAX_MON_MOVES; slot++)
            if (scores[slot] != ((sCases[i].basicDiscouraged & (1u << slot)) ? 90 : 100))
            {
                gSmartAudit[1] = i + 1;
                gSmartAudit[2] = slot + MAX_MON_MOVES + 1;
                REG_IME = ime;
                return;
            }
        PolishedScoreSmartMoves(&user, &target, sCases[i].mask, &context, scores);
        u16 next = Random();
        for (u32 slot = 0; slot < MAX_MON_MOVES; slot++)
            if (scores[slot] != 100 + sCases[i].delta[slot] || next != sCases[i].next)
            {
                gSmartAudit[1] = i + 1;
                gSmartAudit[2] = slot + 1;
                REG_IME = ime;
                return;
            }
    }
    memset(gPolishedPlayerUsedMoves, 0, sizeof(gPolishedPlayerUsedMoves));
    // A duplicate keeps its original position; a fifth distinct move evicts the oldest.
    const enum Move observed[] = {MOVE_PROTECT, MOVE_ENDURE, MOVE_SPLASH, MOVE_GUST, MOVE_PROTECT, MOVE_DIG};
    const enum Move expected[] = {MOVE_ENDURE, MOVE_SPLASH, MOVE_GUST, MOVE_DIG};
    for (u32 i = 0; i < ARRAY_COUNT(observed); i++)
        PolishedRecordPlayerMove(observed[i]);
    if (memcmp(gPolishedPlayerUsedMoves, expected, sizeof(expected)))
        gSmartAudit[1] = ARRAY_COUNT(sCases) + 1;
    static const struct
    {
        enum Move third, fourth;
        bool8 canScore;
    } knownMoves[] = {
        {MOVE_LEER, MOVE_BATON_PASS, TRUE},
        {MOVE_HIDDEN_POWER, MOVE_BATON_PASS, TRUE},
        {MOVE_HIDDEN_POWER, MOVE_STRUGGLE, TRUE},
        {MOVE_STRUGGLE, MOVE_LEER, FALSE},
        {MOVE_HIDDEN_POWER, MOVE_NONE, FALSE},
        {MOVE_HIDDEN_POWER, MOVE_SONIC_BOOM, FALSE},
        {MOVE_CELEBRATE, MOVE_HIDDEN_POWER, FALSE},
    };
    gPolishedPlayerUsedMoves[0] = MOVE_SPLASH;
    gPolishedPlayerUsedMoves[1] = MOVE_GROWL;
    for (u32 i = 0; i < ARRAY_COUNT(knownMoves); i++)
    {
        gPolishedPlayerUsedMoves[2] = knownMoves[i].third;
        gPolishedPlayerUsedMoves[3] = knownMoves[i].fourth;
        if (PolishedCanScoreReserveWithoutBaseTypes() != knownMoves[i].canScore)
            gSmartAudit[1] = ARRAY_COUNT(sCases) + 2 + i;
    }
    gMain.inBattle = FALSE;
    gBattleTypeFlags = 0;
    REG_IME = ime;
}

static void SetMon(struct Pokemon *mon, enum Species species, u32 hp, enum Move first, enum Move second)
{
    CreateMon(mon, species, 50, 42, OTID_STRUCT_PRESET(0));
    u32 maximum = 150, dynamax = BLOCK_AI_DYNAMAX, tera = TYPE_MYSTERY;
    SetMonData(mon, MON_DATA_MAX_HP, &maximum);
    SetMonData(mon, MON_DATA_HP, &hp);
    SetMonData(mon, MON_DATA_DYNAMAX_LEVEL, &dynamax);
    SetMonData(mon, MON_DATA_TERA_TYPE, &tera);
    SetMonMoveSlot(mon, first, 0);
    SetMonMoveSlot(mon, second, 1);
    SetMonMoveSlot(mon, MOVE_NONE, 2);
    SetMonMoveSlot(mon, MOVE_NONE, 3);
}

static void SetFieldParties(u16 keys, bool32 sun)
{
    SetMon(&gParties[B_TRAINER_PLAYER][0], sun ? SPECIES_NINETALES : SPECIES_MAGIKARP, 150, MOVE_SPLASH, MOVE_NONE);
    if (sun)
    {
        u32 drought = 2;
        SetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_ABILITY_NUM, &drought);
    }
    bool32 lowHP = sun || (!(keys & START_BUTTON) && (keys & (A_BUTTON | DPAD_UP)));
    SetMon(&gParties[B_TRAINER_OPPONENT_A][0], SPECIES_STARYU, lowHP ? 20 : 150,
           sun ? MOVE_POLISHED_HEALING_LIGHT : MOVE_RECOVER, MOVE_RAIN_DANCE);
    if (keys & START_BUTTON)
    {
        struct Pokemon *player = &gParties[B_TRAINER_PLAYER][0];
        struct Pokemon *trainer = &gParties[B_TRAINER_OPPONENT_A][0];
        u32 playerSpeed = 100, trainerSpeed = 120;
        SetMonData(player, MON_DATA_SPEED, &playerSpeed);
        SetMonData(trainer, MON_DATA_SPEED, &trainerSpeed);
        SetMonMoveSlot(trainer, MOVE_TRICK_ROOM, 0);
        SetMonMoveSlot(trainer, MOVE_SPLASH, 1);
        if (keys & B_BUTTON)
        {
            enum Item scarf = ITEM_CHOICE_SCARF;
            SetMonData(player, MON_DATA_HELD_ITEM, &scarf);
        }
    }
    if (keys & DPAD_RIGHT)
    {
        enum Item umbrella = ITEM_UTILITY_UMBRELLA;
        SetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_HELD_ITEM, &umbrella);
    }
}

static void SetTypeParties(struct Pokemon *player, struct Pokemon *trainer, u16 keys)
{
    switch (keys & (DPAD_UP | DPAD_DOWN | DPAD_LEFT | DPAD_RIGHT | A_BUTTON | B_BUTTON))
    {
    case DPAD_UP:
        SetMon(player, SPECIES_ANNIHILAPE, 150, MOVE_SPLASH, MOVE_NONE);
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_FORESIGHT, MOVE_BRICK_BREAK);
        break;
    case DPAD_DOWN:
    case DPAD_DOWN | B_BUTTON:
    case DPAD_LEFT:
    case DPAD_LEFT | B_BUTTON:
        if (keys & DPAD_DOWN)
        {
            SetMon(player, SPECIES_UMBREON, 150, MOVE_SPLASH, MOVE_NONE);
            SetMon(trainer, SPECIES_STARYU, 150, MOVE_PSYCHIC, MOVE_SHADOW_BALL);
        }
        else
        {
            SetMon(player, SPECIES_WYRDEER, 150, MOVE_SPLASH, MOVE_NONE);
            SetMon(trainer, SPECIES_STARYU, 150, MOVE_SHADOW_BALL, MOVE_BRICK_BREAK);
        }
        if (keys & B_BUTTON)
        {
            enum Item ring = ITEM_RING_TARGET;
            SetMonData(player, MON_DATA_HELD_ITEM, &ring);
        }
        break;
    case DPAD_RIGHT:
    case DPAD_RIGHT | B_BUTTON:
        SetMon(player, SPECIES_UMBREON, 150, MOVE_SPLASH, MOVE_NONE);
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_POISONPOWDER, MOVE_DARK_PULSE);
        SetMonMoveSlot(trainer, MOVE_PSYCHIC, 2);
        if (keys & B_BUTTON)
        {
            enum Item goggles = ITEM_SAFETY_GOGGLES;
            SetMonData(player, MON_DATA_HELD_ITEM, &goggles);
        }
        break;
    case DPAD_LEFT | A_BUTTON:
    case DPAD_UP | A_BUTTON:
        SetMon(player, (keys & DPAD_UP) ? SPECIES_CLEFABLE : SPECIES_UMBREON, 150, MOVE_SPLASH, MOVE_NONE);
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_BUG_BUZZ, MOVE_CUT);
        break;
    case DPAD_RIGHT | A_BUTTON:
    {
        // Six odd source DVs give Hidden Power the Fairy type when used.
        u32 iv = 31;
        SetMon(player, SPECIES_HERACROSS, 150, MOVE_SPLASH, MOVE_NONE);
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_HIDDEN_POWER, MOVE_AERIAL_ACE);
        for (u32 i = 0; i < NUM_STATS; i++)
            SetMonData(trainer, MON_DATA_HP_IV + i, &iv);
        break;
    }
    case DPAD_UP | B_BUTTON:
        SetMon(player, SPECIES_SCYTHER, 150, MOVE_SPLASH, MOVE_NONE);
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_ROCK_SLIDE, MOVE_CUT);
        break;
    case DPAD_UP | DPAD_LEFT:
    case DPAD_UP | DPAD_LEFT | A_BUTTON:
    case DPAD_UP | DPAD_LEFT | B_BUTTON:
    {
        u32 quagsireSlot = (keys & A_BUTTON) != 0; // Damp or Water Absorb.
        u32 pinsirSlot = (keys & B_BUTTON) != 0; // Hyper Cutter or Mold Breaker.
        SetMon(player, SPECIES_QUAGSIRE, 150, MOVE_SPLASH, MOVE_NONE);
        SetMonData(player, MON_DATA_ABILITY_NUM, &quagsireSlot);
        SetMon(trainer, SPECIES_PINSIR, 150, MOVE_EXPLOSION, MOVE_ROCK_SLIDE);
        SetMonData(trainer, MON_DATA_ABILITY_NUM, &pinsirSlot);
        break;
    }
    case DPAD_UP | DPAD_RIGHT:
    case DPAD_UP | DPAD_RIGHT | A_BUTTON:
        SetMon(player, SPECIES_CLEFABLE, 150, MOVE_SPLASH, MOVE_NONE);
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_DRAGON_RAGE, MOVE_BUG_BUZZ);
        if (keys & A_BUTTON)
        {
            enum Item ring = ITEM_RING_TARGET;
            SetMonData(player, MON_DATA_HELD_ITEM, &ring);
        }
        break;
    case DPAD_DOWN | DPAD_LEFT:
    case DPAD_DOWN | DPAD_LEFT | A_BUTTON:
    {
        u32 sapSipper = 2;
        SetMon(player, SPECIES_MARILL, 150, MOVE_SPLASH, MOVE_NONE);
        SetMonData(player, MON_DATA_ABILITY_NUM, &sapSipper);
        if (keys & A_BUTTON)
        {
            enum Item goggles = ITEM_SAFETY_GOGGLES;
            SetMonData(player, MON_DATA_HELD_ITEM, &goggles);
        }
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_SPORE, MOVE_BUG_BUZZ);
        SetMonMoveSlot(trainer, MOVE_DRAGON_CLAW, 2);
        break;
    }
    case DPAD_DOWN | DPAD_RIGHT:
    {
        u32 pixilate = 2;
        SetMon(player, SPECIES_ANNIHILAPE, 150, MOVE_SPLASH, MOVE_NONE);
        SetMon(trainer, SPECIES_SYLVEON, 150, MOVE_HYPER_VOICE, MOVE_MOONBLAST);
        SetMonData(trainer, MON_DATA_ABILITY_NUM, &pixilate);
        break;
    }
    default:
        SetMon(player, (keys & A_BUTTON) ? SPECIES_DRAGONITE : SPECIES_SLOWPOKE, 150, MOVE_SPLASH, MOVE_NONE);
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_ICE_BEAM, MOVE_CRUNCH);
        break;
    }
}

static void SetAbsorptionAndStatusParties(u16 keys)
{
    struct Pokemon *player = &gParties[B_TRAINER_PLAYER][0];
    struct Pokemon *trainer = &gParties[B_TRAINER_OPPONENT_A][0];
    if (keys & (DPAD_UP | DPAD_DOWN))
    {
        u32 waterAbsorb = (keys & DPAD_UP) != 0;
        SetMon(player, SPECIES_QUAGSIRE, 150, MOVE_PROTECT, MOVE_SPLASH);
        SetMonData(player, MON_DATA_ABILITY_NUM, &waterAbsorb);
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_SURF, MOVE_ROCK_SLIDE);
    }
    else
    {
        enum Species target = (keys & DPAD_LEFT) ? SPECIES_DROWZEE : (keys & DPAD_RIGHT) ? SPECIES_SLOWPOKE : SPECIES_UMBREON;
        u32 abilitySlot = target == SPECIES_SLOWPOKE; // Own Tempo on Slowpoke, Insomnia on Drowzee.
        SetMon(player, target, 150, MOVE_SPLASH, MOVE_NONE);
        SetMonData(player, MON_DATA_ABILITY_NUM, &abilitySlot);
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_HYPNOSIS, MOVE_CONFUSE_RAY);
    }
}

static void SetDamagingEffectParties(u16 keys)
{
    struct Pokemon *player = &gParties[B_TRAINER_PLAYER][0];
    struct Pokemon *trainer = &gParties[B_TRAINER_OPPONENT_A][0];
    u32 stat = 100;
    u32 ability = 0;
    if (keys & DPAD_RIGHT)
    {
        // Water Pulse predicts 42 damage with Torrent at full HP, 54 with Sheer Force.
        u32 hp = (keys & DPAD_DOWN) ? 53 : 54;
        ability = (keys & A_BUTTON) ? 2 : 0;
        SetMon(player, SPECIES_SMEARGLE, hp, MOVE_SPLASH, MOVE_NONE);
    }
    else
    {
        u32 liquidOoze = (keys & B_BUTTON) != 0;
        SetMon(player, SPECIES_TENTACOOL, 34, MOVE_SPLASH, MOVE_NONE);
        SetMonData(player, MON_DATA_ABILITY_NUM, &liquidOoze);
    }
    SetMon(trainer, SPECIES_FERALIGATR, 150, MOVE_WATER_PULSE, MOVE_GIGA_DRAIN);
    SetMonData(trainer, MON_DATA_ABILITY_NUM, &ability);
    SetMonData(trainer, MON_DATA_SPATK, &stat);
    SetMonData(player, MON_DATA_SPDEF, &stat);
}

static void SetAggressiveParties(u16 keys)
{
    struct Pokemon *player = &gParties[B_TRAINER_PLAYER][0];
    struct Pokemon *trainer = &gParties[B_TRAINER_OPPONENT_A][0];
    u32 technician = 1, stat = 100;
    SetMon(player, (keys & DPAD_LEFT) ? SPECIES_GENGAR : SPECIES_SMEARGLE, 150, MOVE_SPLASH, MOVE_NONE);
    SetMon(trainer, SPECIES_PERSIAN, 150, MOVE_DOUBLE_KICK, MOVE_AERIAL_ACE);
    SetMonData(trainer, MON_DATA_ABILITY_NUM, &technician);
    SetMonData(trainer, MON_DATA_ATK, &stat);
    SetMonData(player, MON_DATA_DEF, &stat);
}

static void SetCombinedPowerParties(u16 keys)
{
    struct Pokemon *player = &gParties[B_TRAINER_PLAYER][0];
    struct Pokemon *trainer = &gParties[B_TRAINER_OPPONENT_A][0];
    bool32 technician = keys & DPAD_UP;
    u32 abilitySlot = technician ? 1 : 2;
    u32 stat = 100;
    u32 threshold = technician ? 41 : 40;
    u32 hp = (keys & DPAD_LEFT) ? threshold - 1 : threshold;
    SetMon(player, SPECIES_PSYDUCK, hp, MOVE_SPLASH, MOVE_NONE);
    SetMon(trainer, technician ? SPECIES_PERSIAN : SPECIES_KANGASKHAN, 150,
           technician ? MOVE_DOUBLE_KICK : MOVE_BONEMERANG, MOVE_MAGNITUDE);
    SetMonData(trainer, MON_DATA_ABILITY_NUM, &abilitySlot);
    SetMonData(trainer, MON_DATA_ATK, &stat);
    SetMonData(player, MON_DATA_DEF, &stat);
}

static void SetKnockoutAndStatusParties(u16 keys)
{
    struct Pokemon *player = &gParties[B_TRAINER_PLAYER][0];
    struct Pokemon *trainer = &gParties[B_TRAINER_OPPONENT_A][0];
    u32 slot = 0;
    if (keys & DPAD_UP)
    {
        // Staryu predicts 41 damage before STAB, then truncates 61.5 to 61.
        u32 stat = 100;
        SetMon(player, SPECIES_SMEARGLE, (keys & B_BUTTON) ? 61 : 60, MOVE_SPLASH, MOVE_NONE);
        SetMonData(player, MON_DATA_SPDEF, &stat);
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_SURF, MOVE_QUICK_ATTACK);
        SetMonData(trainer, MON_DATA_SPATK, &stat);
    }
    else if (keys & DPAD_DOWN)
    {
        bool32 burn = keys & B_BUTTON;
        SetMon(player, burn ? SPECIES_CHARMANDER : SPECIES_PERSIAN, 150, MOVE_SPLASH, MOVE_NONE);
        SetMonData(player, MON_DATA_ABILITY_NUM, &slot); // Limber on Persian.
        SetMon(trainer, SPECIES_STARYU, 150, burn ? MOVE_WILL_O_WISP : MOVE_THUNDER_WAVE, MOVE_CRUNCH);
    }
    else
    {
        SetMon(player, SPECIES_SKARMORY, 150, MOVE_SPLASH, MOVE_NONE);
        if (keys & B_BUTTON)
        {
            enum Item ring = ITEM_RING_TARGET;
            SetMonData(player, MON_DATA_HELD_ITEM, &ring);
        }
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_TOXIC, MOVE_CRUNCH);
    }
}

static void SetGroundParties(u16 keys)
{
    struct Pokemon *player = &gParties[B_TRAINER_PLAYER][0];
    struct Pokemon *trainer = &gParties[B_TRAINER_OPPONENT_A][0];
    u32 targetSlot = 0, trainerSlot = 0;
    enum Item item = ITEM_NONE;
    if (keys & DPAD_RIGHT)
    {
        SetMon(player, SPECIES_ANNIHILAPE, 150, MOVE_SPLASH, MOVE_NONE);
        SetMon(trainer, SPECIES_PINSIR, 150, MOVE_FOCUS_ENERGY, MOVE_RAIN_DANCE);
    }
    else if (keys & DPAD_DOWN)
    {
        SetMon(player, SPECIES_VAPOREON, 150, MOVE_SPLASH, MOVE_NONE); // Water Absorb
        SetMon(trainer, SPECIES_PINSIR, 150, MOVE_RAIN_DANCE, MOVE_EARTHQUAKE);
        if (keys & A_BUTTON)
            item = ITEM_AIR_BALLOON;
    }
    else
    {
        enum Species target = SPECIES_ZAPDOS;
        if (keys & DPAD_UP)
        {
            target = SPECIES_WEEZING; // Levitate
            trainerSlot = (keys & (A_BUTTON | B_BUTTON)) != 0; // Mold Breaker
            if (keys & B_BUTTON)
                item = ITEM_AIR_BALLOON;
        }
        else if (keys & B_BUTTON)
            item = ITEM_IRON_BALL;
        else if (keys & DPAD_LEFT)
            item = ITEM_RING_TARGET;
        SetMon(player, target, 150, MOVE_SPLASH, MOVE_NONE);
        SetMon(trainer, SPECIES_PINSIR, 150, MOVE_SPIKES, MOVE_EARTHQUAKE);
        SetMonMoveSlot(trainer, MOVE_QUICK_ATTACK, 2);
    }
    SetMonData(player, MON_DATA_HELD_ITEM, &item);
    SetMonData(player, MON_DATA_ABILITY_NUM, &targetSlot);
    SetMonData(trainer, MON_DATA_ABILITY_NUM, &trainerSlot);
}

static void SetBasicParties(u16 keys)
{
    struct Pokemon *player = &gParties[B_TRAINER_PLAYER][0];
    struct Pokemon *trainer = &gParties[B_TRAINER_OPPONENT_A][0];
    if (keys & START_BUTTON)
        SetTypeParties(player, trainer, keys);
    else if (keys & DPAD_RIGHT)
    {
        SetMon(player, SPECIES_MAGIKARP, 150, MOVE_SPLASH, MOVE_NONE);
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_FOCUS_ENERGY, MOVE_LEECH_SEED);
    }
    else if (keys & (A_BUTTON | B_BUTTON))
    {
        SetMon(player, SPECIES_MAGIKARP, 150, MOVE_SPLASH, MOVE_NONE);
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_ROAR, MOVE_BATON_PASS);
        if (keys & A_BUTTON)
        {
            // The source HP scan also sees a nonzero HP word in an Egg slot.
            u32 egg = TRUE;
            SetMon(&player[1], SPECIES_MAGIKARP, 150, MOVE_SPLASH, MOVE_NONE);
            SetMonData(&player[1], MON_DATA_IS_EGG, &egg);
            gPartiesCount[B_TRAINER_PLAYER] = 2;
        }
    }
    else if (keys & DPAD_LEFT)
    {
        u32 drought = 2;
        SetMon(player, SPECIES_NINETALES, 150, MOVE_SPLASH, MOVE_NONE);
        SetMonData(player, MON_DATA_ABILITY_NUM, &drought);
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_SUNNY_DAY, MOVE_RAIN_DANCE);
    }
    else if (keys & DPAD_DOWN)
    {
        u32 speed = 250;
        SetMon(player, SPECIES_MAGIKARP, 150, MOVE_SAFEGUARD, MOVE_NONE);
        SetMonData(player, MON_DATA_SPEED, &speed);
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_CONFUSE_RAY, MOVE_SWAGGER);
    }
    else
    {
        SetMon(player, SPECIES_MAGIKARP, 150, MOVE_REFLECT, MOVE_NONE);
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_REFLECT, MOVE_LIGHT_SCREEN);
    }
}

static void SetExplosionParties(u16 keys)
{
    SetMon(&gParties[B_TRAINER_PLAYER][0], SPECIES_MAGIKARP, 59, MOVE_SPLASH, MOVE_NONE);
    SetMon(&gParties[B_TRAINER_OPPONENT_A][0], SPECIES_STARYU, 30, MOVE_EXPLOSION, MOVE_PAIN_SPLIT);
    SetMon(&gParties[B_TRAINER_PLAYER][1], SPECIES_MAGIKARP, (keys & B_BUTTON) ? 0 : 150, MOVE_SPLASH, MOVE_NONE);
    gPartiesCount[B_TRAINER_PLAYER] = 2;
    if (keys & DPAD_LEFT)
    {
        u32 egg = TRUE;
        SetMonData(&gParties[B_TRAINER_PLAYER][1], MON_DATA_IS_EGG, &egg);
    }
    if (keys & DPAD_RIGHT)
    {
        SetMon(&gParties[B_TRAINER_OPPONENT_A][1], SPECIES_STARYU, 150, MOVE_SPLASH, MOVE_NONE);
        gPartiesCount[B_TRAINER_OPPONENT_A] = 2;
    }
}

static void SetStatusParties(u16 keys)
{
    struct Pokemon *player = &gParties[B_TRAINER_PLAYER][0];
    struct Pokemon *trainer = &gParties[B_TRAINER_OPPONENT_A][0];
    u32 status;
    if (keys & DPAD_LEFT)
    {
        SetMon(player, SPECIES_MAGIKARP, 150, MOVE_SPLASH, MOVE_NONE);
        SetMon(trainer, SPECIES_STARYU, 20, MOVE_SACRED_FIRE, MOVE_RECOVER);
        status = (keys & START_BUTTON) ? STATUS1_NONE : STATUS1_FREEZE;
    }
    else
    {
        bool32 gas = (keys & DPAD_RIGHT) != 0;
        u32 ability = gas || (keys & B_BUTTON); // Doduo's second slot is Early Bird.
        SetMon(player, SPECIES_KOFFING, 150, MOVE_SPLASH, MOVE_NONE);
        SetMonData(player, MON_DATA_ABILITY_NUM, &gas);
        SetMon(trainer, SPECIES_DODUO, 150, MOVE_SLEEP_TALK, MOVE_SPLASH);
        SetMonData(trainer, MON_DATA_ABILITY_NUM, &ability);
        status = STATUS1_SLEEP_TURN(2);
    }
    SetMonData(trainer, MON_DATA_STATUS, &status);
}

static void SetMatchupParties(u16 keys)
{
    struct Pokemon *player = &gParties[B_TRAINER_PLAYER][0];
    struct Pokemon *trainer = &gParties[B_TRAINER_OPPONENT_A][0];
    if ((keys & SELECT_BUTTON) && (keys & (DPAD_RIGHT | DPAD_LEFT)))
    {
        bool32 fly = keys & DPAD_LEFT;
        SetMon(player, SPECIES_SNORLAX, 150, fly ? MOVE_FLY : MOVE_DIG, MOVE_SPLASH);
        SetMon(trainer, SPECIES_STARYU, 150, fly ? MOVE_GUST : MOVE_EARTHQUAKE, MOVE_DESTINY_BOND);
        u32 slow = 40, fast = 160, defense = 350;
        SetMonData(player, MON_DATA_SPEED, &slow);
        SetMonData(player, MON_DATA_DEF, &defense);
        SetMonData(trainer, MON_DATA_SPEED, &fast);
    }
    else if (keys & SELECT_BUTTON)
    {
        u32 abilitySlot = (keys & B_BUTTON) ? 2 : 0; // Marill: Sap Sipper or Thick Fat.
        SetMon(player, SPECIES_MARILL, 150, MOVE_SPLASH, MOVE_NONE);
        SetMonData(player, MON_DATA_ABILITY_NUM, &abilitySlot);
        SetMon(trainer, SPECIES_STARYU, 100, MOVE_GIGA_DRAIN, MOVE_DESTINY_BOND);
    }
    else
    {
        SetMon(player, SPECIES_MAGIKARP, 150, (keys & DPAD_LEFT) ? MOVE_ENDURE : MOVE_PROTECT, MOVE_SPLASH);
        SetMon(trainer, SPECIES_STARYU, 40, MOVE_SOLAR_BEAM, MOVE_RECOVER);
        if (keys & DPAD_RIGHT)
        {
            enum Item herb = ITEM_POWER_HERB;
            SetMonData(trainer, MON_DATA_HELD_ITEM, &herb);
        }
    }
}

static void SetTacticsParties(u16 keys)
{
    struct Pokemon *player = &gParties[B_TRAINER_PLAYER][0];
    struct Pokemon *trainer = &gParties[B_TRAINER_OPPONENT_A][0];
    SetMon(player, SPECIES_MAGIKARP, 150, MOVE_SPLASH, MOVE_NONE);
    if (keys & (DPAD_LEFT | DPAD_RIGHT))
    {
        struct Pokemon *reserve = &gParties[B_TRAINER_OPPONENT_A][1];
        u32 poison = STATUS1_POISON;
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_HEAL_BELL, MOVE_DESTINY_BOND);
        SetMon(reserve, SPECIES_STARYU, (keys & DPAD_LEFT) ? 0 : 100, MOVE_SPLASH, MOVE_NONE);
        SetMonData(reserve, MON_DATA_STATUS, &poison);
        gPartiesCount[B_TRAINER_OPPONENT_A] = 2;
    }
    else
    {
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_SPORE, MOVE_DREAM_EATER);
        if (keys & (B_BUTTON | DPAD_DOWN))
        {
            u32 sleep = STATUS1_SLEEP_TURN(4);
            SetMonData(player, MON_DATA_STATUS, &sleep);
        }
        if (keys & START_BUTTON)
        {
            u32 pp = 0;
            SetMonData(trainer, MON_DATA_PP2, &pp);
        }
    }
}

static void SetReactiveParties(u16 keys)
{
    struct Pokemon *player = &gParties[B_TRAINER_PLAYER][0];
    struct Pokemon *trainer = &gParties[B_TRAINER_OPPONENT_A][0];
    SetMon(player, SPECIES_MAGIKARP, 150, MOVE_SPLASH, MOVE_NONE);
    if ((keys & SELECT_BUTTON) && (keys & (DPAD_LEFT | DPAD_RIGHT)))
    {
        bool32 grass = keys & DPAD_RIGHT;
        SetMon(&player[1], SPECIES_MAGIKARP, 150, MOVE_SPLASH, MOVE_NONE);
        gPartiesCount[B_TRAINER_PLAYER] = 2;
        SetMon(trainer, SPECIES_STARYU, 40, MOVE_ROAR, MOVE_RECOVER);
        SetMon(&trainer[1], grass ? SPECIES_BULBASAUR : SPECIES_CHARMANDER, 150, grass ? MOVE_ABSORB : MOVE_FLAMETHROWER, MOVE_NONE);
        gPartiesCount[B_TRAINER_OPPONENT_A] = 2;
    }
    else if ((keys & SELECT_BUTTON) && (keys & (DPAD_UP | DPAD_DOWN)))
    {
        u32 ability = (keys & DPAD_UP) ? 2 : 0; // Parental Bond or Early Bird.
        u32 hp = 34, stat = 100, slow = 40;
        SetMon(trainer, SPECIES_KANGASKHAN, 20, MOVE_QUICK_ATTACK, MOVE_RECOVER);
        SetMonData(player, MON_DATA_HP, &hp);
        SetMonData(player, MON_DATA_DEF, &stat);
        SetMonData(player, MON_DATA_SPEED, &stat);
        SetMonData(trainer, MON_DATA_ATK, &stat);
        SetMonData(trainer, MON_DATA_SPEED, &slow);
        SetMonData(trainer, MON_DATA_ABILITY_NUM, &ability);
    }
    else if (keys & SELECT_BUTTON)
    {
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_COUNTER, MOVE_MIRROR_COAT);
        SetMonMoveSlot(player, (keys & A_BUTTON) ? MOVE_TACKLE : MOVE_WATER_GUN, 0);
    }
    else if (keys & (DPAD_LEFT | DPAD_RIGHT | DPAD_DOWN))
    {
        bool32 roarFirst = keys & DPAD_RIGHT;
        SetMon(trainer, SPECIES_STARYU, 150, roarFirst ? MOVE_ROAR : MOVE_PERISH_SONG,
               roarFirst ? MOVE_PERISH_SONG : MOVE_ROAR);
        if (!(keys & DPAD_DOWN))
        {
            SetMon(&trainer[1], SPECIES_STARYU, 150, MOVE_SURF, MOVE_NONE);
            gPartiesCount[B_TRAINER_OPPONENT_A] = 2;
        }
    }
    else if (keys & DPAD_UP)
    {
        SetMon(trainer, SPECIES_STARYU, 150, MOVE_ENCORE, MOVE_DESTINY_BOND);
        u32 fast = 160;
        SetMonData(trainer, MON_DATA_SPEED, &fast);
    }
    else
    {
        // Level 50, 40 power and equal offensive/defensive stats give 19 damage before the roll.
        u32 hp = (keys & A_BUTTON) ? 18 : 19;
        u32 stat = 100, speed = (keys & A_BUTTON) && (keys & B_BUTTON) ? 160 : 40;
        SetMon(trainer, SPECIES_STARYU, 20, MOVE_QUICK_ATTACK, MOVE_RECOVER);
        SetMonData(player, MON_DATA_HP, &hp);
        SetMonData(player, MON_DATA_DEF, &stat);
        SetMonData(player, MON_DATA_SPEED, &stat);
        SetMonData(trainer, MON_DATA_ATK, &stat);
        SetMonData(trainer, MON_DATA_SPEED, &speed);
    }
}

// Select a case group before entering its index. L represents bit 3.
enum IndexedCases
{
    CASES_NONE, CASES_HISTORY, CASES_REPLACEMENTS, CASES_PIVOTS, CASES_PIVOT_CHOICES,
    CASES_TELEPORT, CASES_U_TURN, CASES_VOLT_SWITCH, CASES_ITEM_PIVOTS,
    CASES_OPENING_PACK, CASES_SWITCH_IN_PACK, CASES_HAZARD_PACK, CASES_TRACE_PACK, CASES_SKILL_SWAP_PACK, CASES_DELAYED_TRACE,
};
static EWRAM_DATA enum IndexedCases sIndexedCases = CASES_NONE;
static EWRAM_DATA bool8 sEntryPackScenes = FALSE;
static EWRAM_DATA u16 sHazardPackSetup = 0;
static EWRAM_DATA u8 sSkillSwapCase = 0;
static const struct SkillSwapCase
{
    bool8 trainerUsesSwap, playerIsFaster, asleep, recovered;
    enum Move caller;
} sSkillSwapPacks[] = {
    /* SKILL SWAP PACK CASES */
};
static EWRAM_DATA u8 sTracePackIndex = 0;
static const struct TracePackCase
{
    enum Species species;
    u8 abilitySlot;
    bool8 manual;
    u16 trainerSpeed;
    enum Move backupMove;
} sTracePacks[] = {
    /* TRACE PACK CASES */
};
static EWRAM_DATA u8 sItemPivotIndex = 0;
static const struct
{
    u16 keys;
    enum Item item;
    enum Move moves[MAX_MON_MOVES];
} sItemPivots[] = {
    {DPAD_UP, ITEM_EJECT_BUTTON, {MOVE_HIDDEN_POWER, MOVE_GROWL, MOVE_DEFENSE_CURL, MOVE_SPLASH}},
    {DPAD_DOWN, ITEM_EJECT_PACK, {MOVE_LEER, MOVE_GROWL, MOVE_DEFENSE_CURL, MOVE_SPLASH}},
    {DPAD_UP | A_BUTTON, ITEM_EJECT_PACK, {MOVE_SPLASH, MOVE_GROWL, MOVE_DEFENSE_CURL, MOVE_SHELL_SMASH}},
};
const volatile u16 gHistoryCalledMoves[] = { /* CALLED MOVES */ };
const u16 gTransformSets[][MAX_MON_MOVES] = {
    /* TRANSFORM SETS */
    {MOVE_SPLASH}, // Armored Mewtwo prevents both Transform and Imposter.
};
const volatile u32 gTransformLayout[] = {
    sizeof(struct BattlePokemon), offsetof(struct BattlePokemon, moves), MOVE_TRANSFORM,
    offsetof(struct BattlePokemon, types), TYPE_FIGHTING, offsetof(struct BattlePokemon, pp), MOVE_STRUGGLE,
};
const u16 gPivotSets[][MAX_MON_MOVES] = {
    /* PIVOT SETS */
};
const volatile u32 gPivotLayout[] = {
    offsetof(struct PartyMenu, slotId), MOVE_GROWL, MOVE_BATON_PASS, MOVE_SPLASH,
    offsetof(struct BattlePokemon, statStages[STAT_ATK]), TYPE_WATER,
    offsetof(struct BattleStruct, weatherDuration), B_WEATHER_RAIN_NORMAL,
    offsetof(struct BattlePokemon, hp), offsetof(struct BattlePokemon, maxHP),
    ITEM_EJECT_BUTTON, ITEM_EJECT_PACK,
    offsetof(struct BattlePokemon, ability), ABILITY_TRACE, ABILITY_INTIMIDATE, DEFAULT_STAT_STAGE, offsetof(struct BattlePokemon, speed),
    ABILITY_INSOMNIA, ABILITY_INNER_FOCUS, ABILITY_REGENERATOR, ABILITY_OWN_TEMPO, ABILITY_DRY_SKIN, ABILITY_OBLIVIOUS,
    SPECIES_SLOWBRO, SPECIES_STANTLER, SPECIES_JYNX, SPECIES_SNUBBULL,
};

const volatile struct SideTimer gHazardPackLayerUnits[] = {{.spikesAmount = 1}, {.toxicSpikesAmount = 1}};
const volatile u32 gHazardPackLayout[] = {
    sizeof(struct SideTimer), offsetof(struct BattlePokemon, status1), STATUS1_POISON, STATUS1_TOXIC_POISON,
};

static const struct ReplacementCase
{
    enum Move first, second, playerMove, hiddenMove;
    enum Species secondSpecies;
    u8 shareLevel;
    enum Species playerSpecies;
    u8 playerAbilitySlot;
    enum Item playerItem;
    enum Move firstExtraMoves[MAX_MON_MOVES - 1];
    u8 fourthPP;
    u8 secondAbilitySlot;
    bool8 inverse;
    enum Move playerExtraMoves[2];
} sReplacementCases[] = {
    /* REPLACEMENT CASES */
};

static void SetReplacementParties(const struct ReplacementCase *trial)
{
    struct Pokemon *trainer = gParties[B_TRAINER_OPPONENT_A];
    struct Pokemon *player = gParties[B_TRAINER_PLAYER];
    SetMon(player, trial->playerSpecies, 150, trial->playerMove, trial->hiddenMove);
    SetMonMoveSlot(player, trial->playerExtraMoves[0], 2);
    SetMonMoveSlot(player, trial->playerExtraMoves[1], 3);
    SetMonData(player, MON_DATA_ABILITY_NUM, &trial->playerAbilitySlot);
    SetMonData(player, MON_DATA_HELD_ITEM, &trial->playerItem);
    u32 speed = 200;
    SetMonData(player, MON_DATA_SPEED, &speed);
    SetMon(&trainer[0], SPECIES_MAGIKARP, 1, MOVE_SPLASH, MOVE_NONE);
    // Inver carries a Full Restore. Start Magikarp at full HP to isolate the KO.
    u32 magikarpMaxHP = 1;
    SetMonData(&trainer[0], MON_DATA_MAX_HP, &magikarpMaxHP);
    SetMon(&trainer[1], SPECIES_RATTATA, 0, MOVE_VINE_WHIP, MOVE_NONE);
    SetMon(&trainer[2], SPECIES_RATTATA, 150, trial->first, MOVE_NONE);
    for (u32 i = 0; i < ARRAY_COUNT(trial->firstExtraMoves); i++)
        SetMonMoveSlot(&trainer[2], trial->firstExtraMoves[i], i + 1);
    if (trial->firstExtraMoves[MAX_MON_MOVES - 2] != MOVE_NONE)
        SetMonData(&trainer[2], MON_DATA_PP4, &trial->fourthPP);
    SetMon(&trainer[3], trial->secondSpecies, 150, trial->second, MOVE_NONE);
    SetMonData(&trainer[3], MON_DATA_ABILITY_NUM, &trial->secondAbilitySlot);
    if (trial->shareLevel)
    {
        SetMon(&player[1], SPECIES_TANGELA, 150, MOVE_SPLASH, MOVE_NONE);
        enum Item item = ITEM_EXP_SHARE;
        SetMonData(&player[1], MON_DATA_HELD_ITEM, &item);
        SetMonData(&player[1], MON_DATA_LEVEL, &trial->shareLevel);
        gPartiesCount[B_TRAINER_PLAYER] = 2;
    }
    gPartiesCount[B_TRAINER_OPPONENT_A] = 4;
}

static void SetHistoryParties(enum Move called)
{
    struct Pokemon *player = &gParties[B_TRAINER_PLAYER][0];
    SetMon(player, SPECIES_SMEARGLE, 150, MOVE_SLEEP_TALK, called);
    SetMonMoveSlot(player, MOVE_FLY, 2);
    SetMonMoveSlot(player, MOVE_SOLAR_BEAM, 3);
    u32 asleep = STATUS1_SLEEP_TURN(4);
    SetMonData(player, MON_DATA_STATUS, &asleep);
    SetMon(&gParties[B_TRAINER_OPPONENT_A][0], SPECIES_STARYU, 150, MOVE_SPLASH, MOVE_NONE);
}

static void SetTransformParties(u32 index)
{
    u32 group = index / 3, mode = index % 3;
    bool32 enemyDitto = mode == 2;
    bool32 armored = group == ARRAY_COUNT(gTransformSets) - 1;
    struct Pokemon *ditto = &gParties[enemyDitto ? B_TRAINER_OPPONENT_A : B_TRAINER_PLAYER][0];
    struct Pokemon *target = &gParties[enemyDitto ? B_TRAINER_PLAYER : B_TRAINER_OPPONENT_A][0];
    u32 abilitySlot = mode == 0 ? 0 : 2, speed = 500;
    SetMon(ditto, SPECIES_DITTO, 150, MOVE_TRANSFORM, MOVE_NONE);
    SetMonData(ditto, MON_DATA_ABILITY_NUM, &abilitySlot);
    // Imposter still copies on entry. Keep the opponent from using a copied
    // move such as Sing before the player's selected move can be announced.
    if (enemyDitto && !armored)
        SetMonData(ditto, MON_DATA_STATUS, &(u32){STATUS1_SLEEP_TURN(4)});
    SetMon(target, armored ? SPECIES_MEWTWO_ARMORED : SPECIES_SMEARGLE, 150, MOVE_SPLASH, MOVE_NONE);
    SetMonData(enemyDitto ? target : ditto, MON_DATA_SPEED, &speed);
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        SetMonMoveSlot(target, gTransformSets[group][i], i);
        // Let the player exhaust all four moves through Fight before the forced Struggle.
        if (enemyDitto && gTransformSets[group][0] == MOVE_SUNNY_DAY)
            SetMonData(target, MON_DATA_PP1 + i, &(u8){1});
    }
    if (armored)
        SetMonData(target, MON_DATA_HELD_ITEM, &(enum Item){ITEM_POLISHED_ARMOR_SUIT});
}

static void SetPivotParties(u32 index)
{
    struct Pokemon *player = gParties[B_TRAINER_PLAYER];
    struct Pokemon *trainer = gParties[B_TRAINER_OPPONENT_A];
    SetMon(&player[0], SPECIES_DITTO, 150, MOVE_TRANSFORM, MOVE_NONE);
    SetMonData(&player[0], MON_DATA_ABILITY_NUM, &(u32){2});
    SetMon(&player[1], SPECIES_PSYDUCK, 150, MOVE_GROWL, MOVE_BATON_PASS);
    SetMon(&trainer[0], SPECIES_SMEARGLE, 150, MOVE_SPLASH, MOVE_NONE);
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        SetMonMoveSlot(&trainer[0], gPivotSets[index][i], i);
        if (gPivotSets[index][i] != MOVE_BATON_PASS)
            SetMonData(&trainer[0], MON_DATA_PP1 + i, &(u8){0});
    }
    SetMon(&trainer[1], SPECIES_MAGIKARP, 150, MOVE_SPLASH, MOVE_NONE);
    gPartiesCount[B_TRAINER_PLAYER] = gPartiesCount[B_TRAINER_OPPONENT_A] = 2;
}

static const struct PivotChoice
{
    enum Move firstMoves[MAX_MON_MOVES], second;
    enum Move copiedMoves[MAX_MON_MOVES];
    bool8 inverse;
    enum Species species;
    u8 abilitySlot;
    enum Item playerItem;
    u8 fourthPP;
} sPivotChoices[] = {
    /* PIVOT CHOICES */
};
static const struct PivotChoice sPairedPivotChoices[] = {
    /* PAIRED PIVOT CHOICES */
};

static void SetPackBench(u32 caseIndex, u16 hp, enum Move backupMove)
{
    struct Pokemon *trainer = gParties[B_TRAINER_OPPONENT_A];
    u32 moveIndex = (caseIndex - 1) / 2;
    enum Move move = moveIndex == ARRAY_COUNT(sPairedPivotChoices) ? MOVE_TACKLE : gPivotSets[moveIndex / 2][1 + moveIndex % 2];
    SetMonData(&trainer[0], MON_DATA_HELD_ITEM, &(enum Item){ITEM_EJECT_PACK});
    SetMon(&trainer[1], SPECIES_RATTATA, 0, MOVE_SPLASH, MOVE_NONE);
    SetMon(&trainer[2], SPECIES_RATTATA, hp, move, MOVE_NONE);
    SetMon(&trainer[3], SPECIES_POLIWAG, hp, backupMove, MOVE_NONE);
    SetMonData(&trainer[2], MON_DATA_ABILITY_NUM, &(u8){0});
    SetMonData(&trainer[3], MON_DATA_ABILITY_NUM, &(u8){0});
    gPartiesCount[B_TRAINER_OPPONENT_A] = 4;
}

static void SetCalledSkillSwapParties(const struct SkillSwapCase *trial, u32 caseIndex, bool32 immune, bool32 noReserve)
{
    struct Pokemon *player = &gParties[B_TRAINER_PLAYER][0];
    struct Pokemon *trainer = gParties[B_TRAINER_OPPONENT_A];
    bool32 talk = trial->caller == MOVE_SLEEP_TALK;
    enum Species species = talk ? SPECIES_SLOWBRO : SPECIES_JYNX;
    struct Pokemon *caller = trial->trainerUsesSwap ? trainer : player;
    SetMon(player, species, 150, trial->trainerUsesSwap ? MOVE_SEISMIC_TOSS : trial->caller, MOVE_NONE);
    SetMon(trainer, talk ? SPECIES_STANTLER : SPECIES_SNUBBULL, 150, trial->trainerUsesSwap ? trial->caller : MOVE_TACKLE, MOVE_NONE);
    if (talk)
    {
        // Zero PP prevents a direct selection. Both cartridges can still call Skill Swap or Tackle.
        SetMonMoveSlot(caller, MOVE_SKILL_SWAP, 1);
        SetMonMoveSlot(caller, trial->trainerUsesSwap ? MOVE_SOLAR_BEAM : MOVE_DIG, 2);
        SetMonMoveSlot(caller, MOVE_TACKLE, 3);
        SetMonData(caller, MON_DATA_PP2, &(u8){0});
        SetMonData(caller, MON_DATA_PP3, &(u8){0});
        SetMonData(caller, MON_DATA_PP4, &(u8){0});
    }
    SetMonData(caller, MON_DATA_PP1, &(u8){10});
    SetMonData(caller, MON_DATA_STATUS, &(u32){talk ? 3 : trial->asleep});
    SetMonData(player, MON_DATA_ABILITY_NUM, &(u8){immune ? (talk ? 1 : 0) : 2});
    SetMonData(trainer, MON_DATA_ABILITY_NUM, &(u8){0});
    SetMonData(player, MON_DATA_SPEED, &(u16){GetSpeciesBaseSpeed(species) + 5});
    SetMonData(trainer, MON_DATA_SPEED, &(u16){trial->playerIsFaster ? 1 : 240});
    SetPackBench(caseIndex, noReserve ? 0 : 150, MOVE_BITE);
    SetMonMoveSlot(&trainer[2], MOVE_TACKLE, 0);
    SetMonData(&trainer[2], MON_DATA_PP1, &(u8){10});
    SetMonData(&trainer[3], MON_DATA_PP1, &(u8){10});
    SetMonData(&trainer[3], MON_DATA_LEVEL, &(u8){51}); // Inver keeps his Full Restore for Poliwag.
    gPartiesCount[B_TRAINER_PLAYER] = 1;
}

static void SetSkillSwapPackParties(u32 caseIndex, bool32 noReserve)
{
    struct Pokemon *player = &gParties[B_TRAINER_PLAYER][0];
    struct Pokemon *trainer = &gParties[B_TRAINER_OPPONENT_A][0];
    const struct SkillSwapCase *trial = &sSkillSwapPacks[sSkillSwapCase - 1];
    bool32 immune = caseIndex > 2 * ARRAY_COUNT(sPairedPivotChoices) && !noReserve;
    if (trial->caller != MOVE_SKILL_SWAP)
    {
        SetCalledSkillSwapParties(trial, caseIndex, immune, noReserve);
        return;
    }
    enum Species species = trial->asleep ? SPECIES_SLOWBRO : SPECIES_HYPNO;
    u8 playerAbility = trial->asleep ? (immune ? 1 : 2) : (immune ? 2 : 0);
    SetMon(player, species, 150, trial->trainerUsesSwap || trial->recovered ? MOVE_SEISMIC_TOSS : MOVE_SKILL_SWAP,
           trial->recovered ? MOVE_SKILL_SWAP : MOVE_NONE);
    SetMon(trainer, SPECIES_STANTLER, 150, trial->trainerUsesSwap ? MOVE_SKILL_SWAP : MOVE_TACKLE, MOVE_NONE);
    if (trial->asleep)
        SetMonData(trial->trainerUsesSwap ? trainer : player, MON_DATA_STATUS, &(u32){2});
    SetMonData(player, MON_DATA_ABILITY_NUM, &playerAbility);
    SetMonData(trainer, MON_DATA_ABILITY_NUM, &(u8){0});
    SetMonData(player, MON_DATA_SPEED, &(u16){GetSpeciesBaseSpeed(species) + 5});
    SetMonData(trainer, MON_DATA_SPEED, &(u16){trial->playerIsFaster ? 1 : 240});
    SetPackBench(caseIndex, noReserve ? 0 : 150, MOVE_BITE);
    if (trial->asleep)
        SetMonData(&gParties[B_TRAINER_OPPONENT_A][3], MON_DATA_LEVEL, &(u8){51}); // Inver saves his Full Restore for Poliwag.
    gPartiesCount[B_TRAINER_PLAYER] = 1;
}

static void SetDelayedTraceParties(u32 caseIndex, bool32 noReserve)
{
    struct Pokemon *player = gParties[B_TRAINER_PLAYER], *trainer = gParties[B_TRAINER_OPPONENT_A];
    bool32 abra = sTracePackIndex == 1;
    bool32 uncopyable = caseIndex > 2 * ARRAY_COUNT(sPairedPivotChoices) && !noReserve;
    enum Species holder = abra ? SPECIES_ABRA : SPECIES_PORYGON2;

    SetPackBench(caseIndex, noReserve ? 0 : 150, abra ? MOVE_BITE : MOVE_LOW_KICK);
    SetMon(player, holder, 150, MOVE_SEISMIC_TOSS, MOVE_NONE);
    SetMonData(player, MON_DATA_ABILITY_NUM, &(u8){abra ? 2 : 0});
    SetMonData(player, MON_DATA_SPEED, &(u16){GetSpeciesBaseSpeed(holder) + 5});
    SetMon(&trainer[0], SPECIES_PORYGON, 40, MOVE_SPLASH, MOVE_NONE);
    SetMonData(&trainer[0], MON_DATA_MAX_HP, &(u16){40});
    SetMonData(&trainer[0], MON_DATA_ABILITY_NUM, &(u8){0});
    SetMon(&trainer[1], uncopyable ? SPECIES_PORYGON : SPECIES_ARBOK, 150, MOVE_BITE, MOVE_PSYCHIC);
    SetMonMoveSlot(&trainer[1], MOVE_LOW_KICK, 2);
    SetMonMoveSlot(&trainer[1], MOVE_SHADOW_BALL, 3);
    SetMonData(&trainer[1], MON_DATA_ABILITY_NUM, &(u8){0});
    SetMonData(&trainer[1], MON_DATA_SPEED, &(u16){abra ? 1 : 240});
    SetMonData(&trainer[1], MON_DATA_HELD_ITEM, &(enum Item){ITEM_EJECT_PACK});
}

static void SetEntryPackParties(u32 caseIndex, bool32 manualSwitch)
{
    struct Pokemon *player = gParties[B_TRAINER_PLAYER];
    struct Pokemon *trainer = gParties[B_TRAINER_OPPONENT_A];
    u32 moveIndex = (caseIndex - 1) / 2;
    bool32 control = moveIndex == ARRAY_COUNT(sPairedPivotChoices);
    const struct TracePackCase *trace = sIndexedCases == CASES_TRACE_PACK ? &sTracePacks[sTracePackIndex - 1] : NULL;
    if (manualSwitch)
    {
        bool32 trapLead = sIndexedCases == CASES_HAZARD_PACK || trace != NULL;
        SetMon(&player[0], trapLead ? SPECIES_DUGTRIO : SPECIES_PSYDUCK, 150, MOVE_SPLASH, MOVE_NONE);
        // Keep the trainer's lead on the field until the player has placed the switch order.
        // Arena Trap ends as soon as Dugtrio leaves.
        if (trapLead)
            SetMonData(&player[0], MON_DATA_ABILITY_NUM, &(u8){1});
    }
    SetMon(&player[manualSwitch], trace ? trace->species : SPECIES_GYARADOS, 150, MOVE_SPLASH, MOVE_NONE);
    SetMonData(&player[manualSwitch], MON_DATA_ABILITY_NUM, trace ? &trace->abilitySlot : &(u8){0});
    if (trace)
    {
        // The cartridge recalculates the level-50 entrant with zero DVs and EVs.
        u16 speed = GetSpeciesBaseSpeed(trace->species) + 5;
        SetMonData(&player[manualSwitch], MON_DATA_SPEED, &speed);
    }
    enum Species lead = control && !manualSwitch ? SPECIES_ZUBAT : SPECIES_GEODUDE;
    if (trace)
        lead = control && !manualSwitch ? SPECIES_PORYGON : SPECIES_ARBOK;
    SetMon(&trainer[0], lead, 150, MOVE_SPLASH, MOVE_NONE);
    if (trace)
        SetMonData(&trainer[0], MON_DATA_SPEED, &trace->trainerSpeed);
    SetMonData(&trainer[0], MON_DATA_ABILITY_NUM, &(u8){0});
    SetPackBench(caseIndex, control && manualSwitch ? 0 : 150, trace ? trace->backupMove : MOVE_THUNDERBOLT);
    gPartiesCount[B_TRAINER_PLAYER] = manualSwitch ? 2 : 1;
}

static void SetHazardPackParties(u32 caseIndex)
{
    SetEntryPackParties(caseIndex, TRUE);
    struct Pokemon *entrant = &gParties[B_TRAINER_PLAYER][1];
    struct Pokemon *trainer = &gParties[B_TRAINER_OPPONENT_A][0];
    u8 spikes = sHazardPackSetup & 3, toxic = (sHazardPackSetup >> 2) & 3;
    enum { GROUNDED, AIRBORNE, ABSORBER, BOOTS, POISONED, FAINTS } variant = sHazardPackSetup >> 5;
    if (variant == ABSORBER || variant == BOOTS)
    {
        SetMon(entrant, SPECIES_QWILFISH, 150, MOVE_SPLASH, MOVE_NONE);
        SetMonData(entrant, MON_DATA_ABILITY_NUM, &(u8){2}); // Intimidate
    }
    else if (variant != AIRBORNE)
    {
        SetMonData(entrant, MON_DATA_HELD_ITEM, &(enum Item){ITEM_IRON_BALL});
    }
    if (variant == BOOTS)
        SetMonData(entrant, MON_DATA_HELD_ITEM, &(enum Item){ITEM_HEAVY_DUTY_BOOTS});
    if (variant == POISONED)
        SetMonData(entrant, MON_DATA_STATUS, &(u32){STATUS1_POISON});
    if (variant == FAINTS)
        SetMonData(entrant, MON_DATA_HP, &(u16){1});

    // The trainer must set every requested layer through actual battle moves.
    // Limit PP so both hazards are used regardless of their selection order.
    SetMonMoveSlot(trainer, spikes ? MOVE_SPIKES : MOVE_TOXIC_SPIKES, 0);
    SetMonData(trainer, MON_DATA_PP1, spikes ? &spikes : &toxic);
    if (spikes && toxic)
    {
        SetMonMoveSlot(trainer, MOVE_TOXIC_SPIKES, 1);
        SetMonData(trainer, MON_DATA_PP2, &toxic);
    }
}

static void SetPivotChoiceParties(const struct PivotChoice *trial, enum Move hitPivot, enum Move lastReveal)
{
    struct Pokemon *player = gParties[B_TRAINER_PLAYER];
    struct Pokemon *trainer = gParties[B_TRAINER_OPPONENT_A];
    if (hitPivot != MOVE_NONE)
    {
        // The player reveals three moves while Smeargle sleeps, then moves first on its wake-up turn.
        SetMon(player, trial->species, 150, MOVE_SPLASH, MOVE_LEER);
        SetMonMoveSlot(player, MOVE_DEFENSE_CURL, 2);
        SetMonMoveSlot(player, lastReveal, 3);
        SetMonData(player, MON_DATA_ABILITY_NUM, &trial->abilitySlot);
        SetMonData(player, MON_DATA_SPEED, &(u16){250});
        SetMon(&trainer[0], SPECIES_SMEARGLE, 150, hitPivot, MOVE_NONE);
        SetMonData(&trainer[0], MON_DATA_SPDEF, &(u16){400});
        SetMonData(&trainer[0], MON_DATA_SPEED, &(u16){50});
        SetMonData(&trainer[0], MON_DATA_STATUS, &(u32){STATUS1_SLEEP_TURN(4)});
    }
    else
    {
        SetMon(player, SPECIES_DITTO, 150, MOVE_TRANSFORM, MOVE_NONE);
        SetMonData(player, MON_DATA_ABILITY_NUM, &(u8){2});
        SetMon(&trainer[0], trial->species, 150, MOVE_SPLASH, MOVE_NONE);
        SetMonData(&trainer[0], MON_DATA_ABILITY_NUM, &trial->abilitySlot);
        for (u32 i = 0; i < MAX_MON_MOVES; i++)
        {
            SetMonMoveSlot(&trainer[0], trial->copiedMoves[i], i);
            if (i != MAX_MON_MOVES - 1)
                SetMonData(&trainer[0], MON_DATA_PP1 + i, &(u8){0});
        }
    }
    SetMonData(player, MON_DATA_HELD_ITEM, &trial->playerItem);
    SetMon(&trainer[1], SPECIES_RATTATA, 0, MOVE_VINE_WHIP, MOVE_NONE);
    SetMon(&trainer[2], SPECIES_RATTATA, 150, MOVE_NONE, MOVE_NONE);
    SetMon(&trainer[3], SPECIES_TANGELA, 150, trial->second, MOVE_NONE);
    if (hitPivot != MOVE_NONE)
        SetMonData(&trainer[3], MON_DATA_LEVEL, &(u8){51}); // Inver reserves his Full Restore for his highest level.
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
        SetMonMoveSlot(&trainer[2], trial->firstMoves[i], i);
    if (trial->firstMoves[MAX_MON_MOVES - 1] != MOVE_NONE)
        SetMonData(&trainer[2], MON_DATA_PP4, &trial->fourthPP);
    gPartiesCount[B_TRAINER_OPPONENT_A] = 4;
}

void CB2_MoveMachineAudit(void)
{
    (void)gSmartLayout[0];
    (void)gTransformLayout[0];
    (void)gPivotLayout[0];
    (void)gHazardPackLayout[0];
    (void)gHazardPackLayerUnits[0].spikesAmount;
    if (!gSmartAudit[0])
    {
        SetSaveBlocksPointers(0);
        ResetMenuAndMonGlobals();
        Save_ResetSaveCounters();
        Sav2_ClearSetDefault();
        MoveSaveBlocks_ResetHeap();
        NewGameInitData();
        CheckScores();
        gSmartAudit[0] = ARRAY_COUNT(sCases);
    }
    u16 keys = gMain.newKeys;
    if (sIndexedCases == CASES_NONE && keys == (START_BUTTON | SELECT_BUTTON | DPAD_UP | DPAD_LEFT | B_BUTTON))
    {
        sIndexedCases = CASES_SKILL_SWAP_PACK;
        return;
    }
    if (sIndexedCases == CASES_SKILL_SWAP_PACK && !sSkillSwapCase)
    {
        // R can encode bit 3 so a numbered case never needs the soft-reset chord.
        u16 index = (keys & 15) | ((keys & R_BUTTON) ? 8 : 0) | ((keys & L_BUTTON) ? 16 : 0);
        if (index && index <= ARRAY_COUNT(sSkillSwapPacks))
        {
            sSkillSwapCase = index;
            sEntryPackScenes = !!(keys & DPAD_RIGHT);
        }
        return;
    }
    if (sIndexedCases == CASES_NONE && keys == (START_BUTTON | SELECT_BUTTON | DPAD_UP | DPAD_LEFT | A_BUTTON))
    {
        sIndexedCases = CASES_DELAYED_TRACE;
        return;
    }
    if (sIndexedCases == CASES_NONE && keys == (START_BUTTON | SELECT_BUTTON | DPAD_UP | DPAD_LEFT))
    {
        sIndexedCases = CASES_TRACE_PACK;
        return;
    }
    if ((sIndexedCases == CASES_TRACE_PACK || sIndexedCases == CASES_DELAYED_TRACE) && !sTracePackIndex)
    {
        u16 index = keys & ~DPAD_RIGHT;
        if (index && index <= (sIndexedCases == CASES_TRACE_PACK ? ARRAY_COUNT(sTracePacks) : 2))
        {
            sTracePackIndex = index;
            sEntryPackScenes = !!(keys & DPAD_RIGHT);
        }
        return;
    }
    if (sIndexedCases == CASES_NONE && keys == (START_BUTTON | SELECT_BUTTON | DPAD_DOWN | DPAD_LEFT | B_BUTTON))
    {
        sIndexedCases = CASES_HAZARD_PACK;
        return;
    }
    if (sIndexedCases == CASES_HAZARD_PACK && !sHazardPackSetup)
    {
        sHazardPackSetup = keys;
        sEntryPackScenes = !!(keys & DPAD_RIGHT);
        return;
    }
    if (sIndexedCases == CASES_NONE)
    {
        for (u32 i = 0; i < ARRAY_COUNT(sItemPivots); i++)
        {
            if (keys == (START_BUTTON | SELECT_BUTTON | sItemPivots[i].keys))
            {
                sIndexedCases = CASES_ITEM_PIVOTS;
                sItemPivotIndex = i;
                return;
            }
        }
    }
    if (sIndexedCases == CASES_NONE && ((keys & ~DPAD_RIGHT) == (START_BUTTON | SELECT_BUTTON | DPAD_DOWN | A_BUTTON)
                                    || (keys & ~DPAD_RIGHT) == (START_BUTTON | SELECT_BUTTON | DPAD_DOWN | B_BUTTON)))
    {
        sEntryPackScenes = !!(keys & DPAD_RIGHT);
        sIndexedCases = (keys & A_BUTTON) ? CASES_OPENING_PACK : CASES_SWITCH_IN_PACK;
        return;
    }
    if (sIndexedCases == CASES_NONE && (keys == (START_BUTTON | SELECT_BUTTON | DPAD_LEFT)
                                    || keys == (START_BUTTON | SELECT_BUTTON | DPAD_RIGHT)))
    {
        sIndexedCases = (keys & DPAD_LEFT) ? CASES_U_TURN : CASES_VOLT_SWITCH;
        return;
    }
    if (sIndexedCases == CASES_NONE && (keys == (START_BUTTON | SELECT_BUTTON | A_BUTTON)
                                    || keys == (START_BUTTON | SELECT_BUTTON | B_BUTTON)))
    {
        sIndexedCases = (keys & B_BUTTON) ? CASES_TELEPORT : CASES_PIVOT_CHOICES;
        return;
    }
    if (sIndexedCases == CASES_NONE && keys == (START_BUTTON | SELECT_BUTTON))
    {
        sIndexedCases = CASES_PIVOTS;
        return;
    }
    if (sIndexedCases == CASES_NONE && (keys == START_BUTTON || keys == SELECT_BUTTON))
    {
        sIndexedCases = keys == START_BUTTON ? CASES_HISTORY : CASES_REPLACEMENTS;
        return;
    }
    u32 caseIndex = (keys & ~L_BUTTON) | ((keys & L_BUTTON) ? 8 : 0);
    // START is never sent literally for a numbered trial. START+L selects
    // the second control without consuming one of the 510 move/chart indices.
    bool32 noPackReserve = (sIndexedCases == CASES_SKILL_SWAP_PACK || sIndexedCases == CASES_DELAYED_TRACE)
                        && keys == (START_BUTTON | L_BUTTON);
    if (noPackReserve)
        caseIndex = 2 * ARRAY_COUNT(sPairedPivotChoices) + 1;
    bool32 historyCase = sIndexedCases == CASES_HISTORY && caseIndex && caseIndex <= ARRAY_COUNT(gHistoryCalledMoves);
    bool32 transformCase = sIndexedCases == CASES_HISTORY && caseIndex > ARRAY_COUNT(gHistoryCalledMoves)
                        && caseIndex <= ARRAY_COUNT(gHistoryCalledMoves) + 3 * ARRAY_COUNT(gTransformSets);
    bool32 replacementCase = sIndexedCases == CASES_REPLACEMENTS && caseIndex && caseIndex <= ARRAY_COUNT(sReplacementCases);
    bool32 pivotCase = sIndexedCases == CASES_PIVOTS && caseIndex && caseIndex <= ARRAY_COUNT(gPivotSets);
    bool32 entryPack = (sIndexedCases == CASES_OPENING_PACK || sIndexedCases == CASES_SWITCH_IN_PACK
                   || sIndexedCases == CASES_HAZARD_PACK || sIndexedCases == CASES_TRACE_PACK
                   || sIndexedCases == CASES_SKILL_SWAP_PACK || sIndexedCases == CASES_DELAYED_TRACE)
                    && caseIndex && caseIndex <= 2 * ARRAY_COUNT(sPairedPivotChoices) + (sIndexedCases != CASES_HAZARD_PACK);
    bool32 sun = keys & (DPAD_LEFT | DPAD_RIGHT);
    const struct PivotChoice *pivotChoice = NULL;
    struct PivotChoice itemChoice;
    bool32 inversePivot = FALSE;
    enum Move hitPivot = MOVE_NONE, lastReveal = MOVE_NONE;
    if (sIndexedCases == CASES_PIVOT_CHOICES && caseIndex && caseIndex <= ARRAY_COUNT(sPivotChoices))
    {
        pivotChoice = &sPivotChoices[caseIndex - 1];
        inversePivot = pivotChoice->inverse;
    }
    else if ((sIndexedCases == CASES_TELEPORT || sIndexedCases == CASES_U_TURN || sIndexedCases == CASES_VOLT_SWITCH
           || sIndexedCases == CASES_ITEM_PIVOTS)
          && caseIndex && caseIndex <= ARRAY_COUNT(sPairedPivotChoices) * 2 + (sIndexedCases != CASES_TELEPORT))
    {
        u32 pair = (caseIndex - 1) / 2;
        bool32 control = pair == ARRAY_COUNT(sPairedPivotChoices);
        pivotChoice = &sPairedPivotChoices[control ? 0 : pair];
        inversePivot = (caseIndex % 2 == 0);
        if (sIndexedCases == CASES_ITEM_PIVOTS)
        {
            itemChoice = *pivotChoice;
            memcpy(itemChoice.copiedMoves, sItemPivots[sItemPivotIndex].moves, sizeof(itemChoice.copiedMoves));
            if (control)
            {
                if (itemChoice.copiedMoves[MAX_MON_MOVES - 1] == MOVE_SHELL_SMASH)
                    itemChoice.copiedMoves[MAX_MON_MOVES - 1] = MOVE_AGILITY;
                else
                {
                    // Imposter copies Suction Cups from the trainer's lead before the hit or stat drop.
                    itemChoice.species = SPECIES_OCTILLERY;
                    itemChoice.abilitySlot = 0;
                }
            }
            pivotChoice = &itemChoice;
        }
        else if (sIndexedCases != CASES_TELEPORT)
        {
            hitPivot = sIndexedCases == CASES_U_TURN ? MOVE_U_TURN : MOVE_VOLT_SWITCH;
            lastReveal = control ? MOVE_PROTECT : (pair % 2 ? MOVE_HIDDEN_POWER : MOVE_GROWL);
        }
    }
    if (!entryPack && !replacementCase && !historyCase && !transformCase && !pivotCase && !pivotChoice && !(keys & (A_BUTTON | B_BUTTON | DPAD_UP | DPAD_DOWN)) && !sun)
        return;
    bool32 reactive = (keys & (L_BUTTON | R_BUTTON | START_BUTTON)) == (L_BUTTON | R_BUTTON | START_BUTTON);
    bool32 knockoutTrial = reactive && (keys & SELECT_BUTTON) && (keys & (A_BUTTON | B_BUTTON))
                      && (keys & (DPAD_UP | DPAD_DOWN | DPAD_LEFT | DPAD_RIGHT));
    u16 directions = keys & (DPAD_UP | DPAD_DOWN | DPAD_LEFT | DPAD_RIGHT);
    bool32 combinedPower = reactive && (keys & SELECT_BUTTON) && !(keys & (A_BUTTON | B_BUTTON))
                        && (directions & (DPAD_UP | DPAD_DOWN)) && (directions & (DPAD_LEFT | DPAD_RIGHT));
    bool32 aggressiveTrial = knockoutTrial && (keys & B_BUTTON)
                        && (directions == DPAD_RIGHT || directions == (DPAD_UP | DPAD_LEFT));
    u16 damageKeys = L_BUTTON | R_BUTTON | START_BUTTON | A_BUTTON | B_BUTTON;
    bool32 damageTrial = directions && (keys & ~directions) == damageKeys;
    bool32 damagingEffects = knockoutTrial && (directions == DPAD_RIGHT || directions == (DPAD_DOWN | DPAD_RIGHT)
                                                || directions == (DPAD_DOWN | DPAD_LEFT));
    bool32 status = (keys & (L_BUTTON | R_BUTTON | SELECT_BUTTON | START_BUTTON)) == (L_BUTTON | SELECT_BUTTON);
    bool32 ground = (keys & (L_BUTTON | R_BUTTON | SELECT_BUTTON | START_BUTTON)) == (L_BUTTON | SELECT_BUTTON | START_BUTTON);
    bool32 basic = (keys & (L_BUTTON | R_BUTTON | SELECT_BUTTON)) == (R_BUTTON | SELECT_BUTTON);
    u32 badges = 0xffff;
    if (aggressiveTrial || damageTrial || damagingEffects || combinedPower)
        badges = 0xff;
    else if (knockoutTrial && (keys & DPAD_UP))
        badges = (keys & DPAD_LEFT) ? 0x7f : (keys & DPAD_RIGHT) ? 0 : 0xff;
    else if (knockoutTrial)
        badges = 15;
    else if (status)
        badges = (keys & B_BUTTON) ? 3 : 15;
    else if (basic || ground)
        badges = (keys & START_BUTTON) ? 3 : 0;
    else if (!reactive && (keys & (DPAD_UP | DPAD_DOWN)))
        badges = 0;
    VarSet(VAR_POLISHED_EARNED_BADGES, badges);
    gSaveBlock2Ptr->optionsTextSpeed = OPTIONS_TEXT_SPEED_FAST;
    gSaveBlock2Ptr->optionsBattleSceneOff = !sEntryPackScenes;
    gPartiesCount[B_TRAINER_PLAYER] = gPartiesCount[B_TRAINER_OPPONENT_A] = 1;
    if (entryPack)
    {
        if (sIndexedCases == CASES_SKILL_SWAP_PACK)
            SetSkillSwapPackParties(caseIndex, noPackReserve);
        else if (sIndexedCases == CASES_DELAYED_TRACE)
            SetDelayedTraceParties(caseIndex, noPackReserve);
        else if (sIndexedCases == CASES_HAZARD_PACK)
            SetHazardPackParties(caseIndex);
        else
            SetEntryPackParties(caseIndex, sIndexedCases == CASES_SWITCH_IN_PACK
                 || (sIndexedCases == CASES_TRACE_PACK && sTracePacks[sTracePackIndex - 1].manual));
        inversePivot = caseIndex % 2 == 0;
    }
    else if (pivotChoice)
    {
        SetPivotChoiceParties(pivotChoice, hitPivot, lastReveal);
        if (sIndexedCases == CASES_ITEM_PIVOTS)
        {
            struct Pokemon *lead = &gParties[B_TRAINER_OPPONENT_A][0];
            SetMonData(lead, MON_DATA_HELD_ITEM, &sItemPivots[sItemPivotIndex].item);
            SetMonData(lead, MON_DATA_SPDEF, &(u16){400});
            // Fairy Hidden Power damages every target in these battles on both charts.
            u32 ivs = TRAINER_PARTY_IVS(30, 30, 30, 30, 30, 30);
            SetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_IVS, &ivs);
            SetMonData(lead, MON_DATA_IVS, &ivs);
        }
    }
    else if (pivotCase)
        SetPivotParties(caseIndex - 1);
    else if (replacementCase)
        SetReplacementParties(&sReplacementCases[caseIndex - 1]);
    else if (historyCase)
        SetHistoryParties(gHistoryCalledMoves[caseIndex - 1]);
    else if (transformCase)
        SetTransformParties(caseIndex - ARRAY_COUNT(gHistoryCalledMoves) - 1);
    else if (combinedPower)
        SetCombinedPowerParties(keys);
    else if (damageTrial)
    {
        struct Pokemon *player = &gParties[B_TRAINER_PLAYER][0];
        struct Pokemon *trainer = &gParties[B_TRAINER_OPPONENT_A][0];
        if ((directions & DPAD_LEFT) && (directions & (DPAD_UP | DPAD_DOWN)))
        {
            enum Item item = (directions & DPAD_UP) ? ITEM_POTION : ITEM_NONE;
            SetMon(player, SPECIES_SMEARGLE, 150, MOVE_SPLASH, MOVE_NONE);
            SetMonData(player, MON_DATA_HELD_ITEM, &item);
            SetMon(trainer, SPECIES_STARYU, 150, MOVE_KNOCK_OFF, MOVE_ROCK_SLIDE);
        }
        else if (directions & (DPAD_UP | DPAD_DOWN))
        {
            SetMon(player, SPECIES_SMEARGLE, (keys & DPAD_UP) ? 100 : 99, MOVE_SPLASH, MOVE_NONE);
            SetMon(trainer, SPECIES_RATICATE, 150, MOVE_SEISMIC_TOSS, MOVE_SUPER_FANG);
        }
        else
        {
            SetMon(player, (keys & DPAD_LEFT) ? SPECIES_DROWZEE : SPECIES_SMEARGLE, 150, MOVE_SPLASH, MOVE_NONE);
            SetMon(trainer, SPECIES_GENGAR, 150, MOVE_SEISMIC_TOSS, MOVE_NIGHT_SHADE);
        }
    }
    else if (aggressiveTrial)
        SetAggressiveParties(keys);
    else if (damagingEffects)
        SetDamagingEffectParties(keys);
    else if (knockoutTrial)
        SetKnockoutAndStatusParties(keys);
    else if (status)
        SetAbsorptionAndStatusParties(keys);
    else if (ground)
        SetGroundParties(keys);
    else if (basic)
        SetBasicParties(keys);
    else if (reactive)
        SetReactiveParties(keys);
    else if ((keys & (L_BUTTON | R_BUTTON)) == (L_BUTTON | R_BUTTON))
        SetMatchupParties(keys);
    else if (keys & L_BUTTON)
        SetTacticsParties(keys);
    else if (keys & R_BUTTON)
        SetStatusParties(keys);
    else if (keys & SELECT_BUTTON)
        SetExplosionParties(keys);
    else
        SetFieldParties(keys, sun);
    // The Twins gain Status at four badges. Youngsters already have it from their class.
    TRAINER_BATTLE_PARAM.opponentA = status && (keys & DPAD_LEFT) && !(keys & A_BUTTON)
                                   ? TRAINER_PC_TWINS_AMYANDMIMI1 : TRAINER_POLISHED_JOEY;
    if (knockoutTrial && (keys & DPAD_UP) && (keys & DPAD_RIGHT))
        TRAINER_BATTLE_PARAM.opponentA = TRAINER_PC_BLACKBELT_T_KENJI1;
    if (replacementCase)
        TRAINER_BATTLE_PARAM.opponentA = sReplacementCases[caseIndex - 1].inverse ? TRAINER_PC_INVER_1 : TRAINER_POLISHED_JOEY;
    if (entryPack || pivotCase || pivotChoice)
        TRAINER_BATTLE_PARAM.opponentA = inversePivot ? TRAINER_PC_INVER_1 : TRAINER_POLISHED_JOEY;
    gBattleTypeFlags = BATTLE_TYPE_TRAINER;
    SetMainCallback2(CB2_InitBattle);
}
