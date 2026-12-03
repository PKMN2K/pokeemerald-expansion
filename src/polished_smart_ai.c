#include "global.h"
#if POLISHED_JOHTO_DEMO
#include "battle.h"
#include "battle_main.h"
#include "battle_controllers.h"
#include "battle_ai_util.h"
#include "battle_util.h"
#include "item.h"
#include "pokemon.h"
#include "polished_damage.h"
#include "polished_trainers.h"
#include "random.h"

enum TrainerMoveFlags
{
    SMART_ATTACK = 1, SMART_SPECIAL = 2, SMART_USEFUL = 4, SMART_ENCORE = 8, SMART_SOUND = 16, SMART_PRIORITY = 32, SMART_BULLET = 64,
};

struct SmartMove
{
    enum Type type;
    u8 flags;
};
#include "data/polished_smart_ai.h"

// Kept across turns: Roar and Mean Look read this byte after a call that only returns a score in A.
EWRAM_DATA u8 gPolishedAiSwitchScore = 0;

struct MatchupMon
{
    enum Type types[3];
    enum Ability ability;
    enum HoldEffect item;
    bool8 identified, activeFlying;
};

static struct MatchupMon ReadActiveMon(enum BattlerId battler)
{
    struct MatchupMon mon = {
        .ability = gBattleMons[battler].ability, .item = GetBattlerHoldEffect(battler),
        .identified = gBattleMons[battler].volatiles.foresight,
        .activeFlying = IS_BATTLER_OF_TYPE(battler, TYPE_FLYING),
    };
    GetBattlerTypes(battler, FALSE, mon.types);
    return mon;
}

static enum Ability ActiveAbility(const struct MatchupMon *mon, const struct MatchupMon *other)
{
    if (other->ability == ABILITY_NEUTRALIZING_GAS && mon->ability != ABILITY_NEUTRALIZING_GAS)
        return ABILITY_NONE;
    return mon->ability;
}

static enum Ability DefendingAbility(const struct MatchupMon *user, const struct MatchupMon *target)
{
    enum Ability ability = ActiveAbility(target, user);
    if (ActiveAbility(user, target) == ABILITY_MOLD_BREAKER && sSmartMoldBreakerIgnores[ability])
        return ABILITY_NONE;
    return ability;
}

static uq4_12_t TypeMatchup(enum Type type, enum Ability attacker, enum Ability defender, const struct MatchupMon *target)
{
    // Polished Crystal tests the active battler's airborne state separately from the type chart.
    if (type == TYPE_GROUND && target->item != HOLD_EFFECT_IRON_BALL
     && (defender == ABILITY_LEVITATE || target->item == HOLD_EFFECT_AIR_BALLOON
      || (target->activeFlying && target->item != HOLD_EFFECT_RING_TARGET && GetTypeModifier(TYPE_GROUND, TYPE_FLYING) == 0)))
        return 0;
    uq4_12_t total = UQ_4_12(1.0);
    for (u32 i = 0; i < ARRAY_COUNT(target->types); i++)
    {
        enum Type defense = target->types[i];
        if (defense == TYPE_NONE || defense == TYPE_MYSTERY || (i && defense == target->types[0])
         || (i == 2 && defense == target->types[1]))
            continue;
        uq4_12_t mod = GetTypeModifier(type, defense);
        if (!mod && type == TYPE_GROUND && defense == TYPE_FLYING)
            continue; // The normal source chart has no Ground/Flying entry. Inver's chart has 2x.
        if (!mod && (target->item == HOLD_EFFECT_RING_TARGET || (defense == TYPE_GHOST
         && (type == TYPE_NORMAL || type == TYPE_FIGHTING)
         && (target->identified || attacker == ABILITY_SCRAPPY || attacker == ABILITY_MINDS_EYE))))
            mod = UQ_4_12(1.0);
        total = uq4_12_multiply(total, mod);
    }
    return total;
}

static enum Type AbsorbedType(enum Ability ability)
{
    switch (ability)
    {
    case ABILITY_VOLT_ABSORB:
    case ABILITY_LIGHTNING_ROD:
    case ABILITY_MOTOR_DRIVE:
        return TYPE_ELECTRIC;
    case ABILITY_DRY_SKIN:
    case ABILITY_WATER_ABSORB:
        return TYPE_WATER;
    case ABILITY_FLASH_FIRE:
        return TYPE_FIRE;
    case ABILITY_SAP_SIPPER:
        return TYPE_GRASS;
    default:
        return TYPE_NONE;
    }
}

// The source evaluates unmodified move data here, including Hidden Power's unknown type.
static uq4_12_t SmartMatchup(enum Move move, enum Type type, const struct MatchupMon *user, const struct MatchupMon *target)
{
    enum Ability defender = DefendingAbility(user, target);
    uq4_12_t total = TypeMatchup(type, ActiveAbility(user, target), defender, target);
    if ((defender == ABILITY_DAMP && move == MOVE_EXPLOSION)
     || (defender == ABILITY_SOUNDPROOF && (sSmartMoves[move].flags & SMART_SOUND))
     || (defender == ABILITY_BULLETPROOF && (sSmartMoves[move].flags & SMART_BULLET))
     || (type != TYPE_NONE && type == AbsorbedType(defender)))
        return 0;
    return total;
}

// DoCheckAnyOtherAliveMons reads the HP of every other occupied party slot.
static bool32 OtherPartySlotHasHP(enum BattlerId battler)
{
    struct Pokemon *party = GetBattlerParty(battler);
    for (u32 i = 0; i < gPartiesCount[GetBattlerTrainer(battler)]; i++)
        if (i != gBattlerPartyIndexes[battler] && GetMonData(&party[i], MON_DATA_HP))
            return TRUE;
    return FALSE;
}

void PolishedReadBasicBattle(enum BattlerId user, enum BattlerId target, struct PolishedBasicAiContext *ctx)
{
    enum Move *moves = gBattleMons[user].moves;
    u32 side = GetBattlerSide(target);
    *ctx = (struct PolishedBasicAiContext){
        .userSide = gSideStatuses[GetBattlerSide(user)], .targetSide = gSideStatuses[side], .weather = gBattleWeather,
        .spikes = gSideTimers[side].spikesAmount, .toxicSpikes = gSideTimers[side].toxicSpikesAmount,
        .futureSight = gBattleStruct->futureSight[target].counter != 0,
        .userSpeed = GetBattlerTotalSpeedStat(user, GetBattlerAbility(user), GetBattlerHoldEffect(user)),
        .targetSpeed = GetBattlerTotalSpeedStat(target, GetBattlerAbility(target), GetBattlerHoldEffect(target)),
        .trickRoom = (gFieldStatuses & STATUS_FIELD_TRICK_ROOM) != 0,
        .userGhost = IS_BATTLER_OF_TYPE(user, TYPE_GHOST),
        .oppositeGender = GetMoveSlot(moves, MOVE_ATTRACT) < MAX_MON_MOVES && AreBattlersOfOppositeGender(user, target),
        .userPartyHP = (GetMoveSlot(moves, MOVE_TELEPORT) < MAX_MON_MOVES || GetMoveSlot(moves, MOVE_BATON_PASS) < MAX_MON_MOVES)
                    && OtherPartySlotHasHP(user),
        .targetPartyHP = GetMoveSlot(moves, MOVE_ROAR) < MAX_MON_MOVES && OtherPartySlotHasHP(target),
    };
}

// AIGetEnemyMove loads the candidate data, while Soundproof and Bulletproof
// read BATTLE_VARS_MOVE (the trainer's previous selection).
static uq4_12_t TrainerMoveMatchup(enum Move move, enum Type type, enum BattlerId user, enum BattlerId target,
                                   enum Ability attacker, enum Ability ability, const struct MatchupMon *defender)
{
    u32 previousFlags = sSmartMoves[gBattleStruct->polishedChoiceMove[user]].flags;
    if ((ability == ABILITY_SOUNDPROOF && (previousFlags & SMART_SOUND))
     || (ability == ABILITY_BULLETPROOF && (previousFlags & SMART_BULLET))
     || (ability == ABILITY_DAMP && move == MOVE_EXPLOSION))
        return 0;
    if (IsPowderMove(move) && (ability == ABILITY_OVERCOAT || defender->item == HOLD_EFFECT_SAFETY_GOGGLES
     || IS_BATTLER_OF_TYPE(target, TYPE_GRASS)))
        return 0;
    if (type == AbsorbedType(ability) && !gBattleStruct->polishedAiForcedMiss
     && ((sSmartMoves[move].flags & SMART_ATTACK) || ability == ABILITY_FLASH_FIRE || ability == ABILITY_LIGHTNING_ROD))
        return 0;
    return TypeMatchup(type, attacker, ability, defender);
}

static bool32 StatusMoveBlocked(enum Move move, enum BattlerId target, uq4_12_t matchup, enum Ability ability, bool32 leafGuard, bool32 substitute)
{
    switch (move)
    {
    case MOVE_POISON_POWDER:
    case MOVE_TOXIC:
        if (!matchup || IS_BATTLER_OF_TYPE(target, TYPE_POISON) || ability == ABILITY_IMMUNITY)
            return TRUE;
        break;
    case MOVE_THUNDER_WAVE:
    case MOVE_GLARE:
    case MOVE_STUN_SPORE:
        if (!matchup || IS_BATTLER_OF_TYPE(target, TYPE_ELECTRIC) || ability == ABILITY_LIMBER)
            return TRUE;
        break;
    case MOVE_WILL_O_WISP:
        if (IS_BATTLER_OF_TYPE(target, TYPE_FIRE) || ability == ABILITY_WATER_VEIL)
            return TRUE;
        break;
    case MOVE_ATTRACT:
        if (ability == ABILITY_OBLIVIOUS)
            return TRUE;
        break;
    case MOVE_SING:
    case MOVE_HYPNOSIS:
    case MOVE_SPORE:
    case MOVE_SLEEP_POWDER:
        if (!matchup || ability == ABILITY_INSOMNIA || ability == ABILITY_VITAL_SPIRIT)
            return TRUE;
        break;
    case MOVE_SUPERSONIC:
    case MOVE_CONFUSE_RAY:
    case MOVE_SWEET_KISS:
        if (ability == ABILITY_OWN_TEMPO)
            return TRUE;
        break;
    default:
        return FALSE;
    }
    return leafGuard || (substitute && !(sSmartMoves[move].flags & SMART_SOUND));
}

void PolishedScoreMatchups(enum BattlerId user, enum BattlerId target, u32 limitations, u32 layers, s32 *scores)
{
    const enum Move *moves = gBattleMons[user].moves;
    struct MatchupMon attacker = ReadActiveMon(user), defender = ReadActiveMon(target);
    enum Ability userAbility = ActiveAbility(&attacker, &defender);
    enum Ability ability = DefendingAbility(&attacker, &defender);
    bool32 leafGuard = ability == ABILITY_LEAF_GUARD && (gBattleWeather & B_WEATHER_SUN)
                    && userAbility != ABILITY_CLOUD_NINE && defender.item != HOLD_EFFECT_UTILITY_UMBRELLA;
    bool32 substitute = gBattleMons[target].volatiles.substitute && userAbility != ABILITY_INFILTRATOR;
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        const struct SmartMove *move = &sSmartMoves[moves[i]];
        enum Type type = move->type;
        bool32 damaging = (move->flags & SMART_ATTACK) != 0;
        if ((limitations & (1u << i)) || type == TYPE_NONE)
            continue;
        uq4_12_t matchup = TrainerMoveMatchup(moves[i], type, user, target, userAbility, ability, &defender);
        if ((layers & POLISHED_AI_STATUS) && StatusMoveBlocked(moves[i], target, matchup, ability, leafGuard, substitute))
            scores[i] -= 10;
        if (!(layers & POLISHED_AI_TYPES))
            continue;
        if (!matchup)
            scores[i] -= 10;
        else if (matchup > UQ_4_12(1.0))
            scores[i] += damaging;
        else if (matchup < UQ_4_12(1.0))
            for (u32 j = 0; j < MAX_MON_MOVES; j++)
                if (!(limitations & (1u << j)) && sSmartMoves[moves[j]].type != type && (sSmartMoves[moves[j]].flags & SMART_ATTACK))
                {
                    scores[i]--;
                    break;
                }
    }
}

static s32 BestAttackingMatchup(const enum Move *moves, bool32 inferStab, const struct MatchupMon *user,
                                const struct MatchupMon *target)
{
    bool32 hasAttack = FALSE;
    uq4_12_t best = 0;
    u32 i;
    for (i = 0; i < MAX_MON_MOVES && moves[i] != MOVE_NONE; i++)
    {
        enum Move move = moves[i];
        if (!(sSmartMoves[move].flags & SMART_ATTACK))
            continue;
        hasAttack = TRUE;
        // IsInByteArray matches Struggle's source ID ($ff) to the terminator
        // of the powder, sound and bullet lists during switch scoring.
        if (move == MOVE_STRUGGLE)
        {
            enum Ability ability = DefendingAbility(user, target);
            if (target->types[0] == TYPE_GRASS || target->types[1] == TYPE_GRASS
             || target->item == HOLD_EFFECT_SAFETY_GOGGLES || ability == ABILITY_OVERCOAT
             || ability == ABILITY_SOUNDPROOF || ability == ABILITY_BULLETPROOF)
                continue;
        }
        uq4_12_t value = SmartMatchup(move, sSmartMoves[move].type, user, target);
        best = max(best, value);
    }
    if (inferStab && i < MAX_MON_MOVES)
    {
        hasAttack = TRUE;
        for (u32 t = 0; t < 2; t++)
        {
            uq4_12_t value = SmartMatchup(MOVE_STRENGTH, user->types[t], user, target);
            best = max(best, value);
        }
    }
    if (!hasAttack || best == UQ_4_12(1.0)) return 0;
    if (best > UQ_4_12(1.0)) return 1;
    return best ? -1 : -2;
}

bool32 PolishedCanScoreReserveWithoutBaseTypes(void)
{
    bool32 hasHiddenPower = FALSE;
    bool32 hasStruggle = FALSE;
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        enum Move move = gPolishedPlayerUsedMoves[i];
        // Empty slots infer STAB. Expansion-only moves have no source matchup.
        if (sSmartMoves[move].type == TYPE_NONE)
            return FALSE;
        if (move == MOVE_HIDDEN_POWER)
            hasHiddenPower = TRUE;
        else if (move == MOVE_STRUGGLE)
            hasStruggle = TRUE;
        else if (sSmartMoves[move].flags & SMART_ATTACK)
            return FALSE;
    }
    // Hidden Power always scores neutral here, even when the shared Grass
    // type blocks Struggle. GetSwitchScores takes the best known attack.
    return !hasStruggle || hasHiddenPower;
}

struct PolishedReserve PolishedBestReserve(enum BattlerId user, enum BattlerId target, enum Species sharedBaseSpecies)
{
    struct MatchupMon player = ReadActiveMon(target);
    struct MatchupMon reserve = ReadActiveMon(user);
    struct Pokemon *party = GetBattlerParty(user);
    struct PolishedReserve best = {.partyIndex = PARTY_SIZE};
    for (u32 i = 0; i < gPartiesCount[GetBattlerTrainer(user)]; i++)
    {
        if (i == gBattlerPartyIndexes[user] || !GetMonData(&party[i], MON_DATA_HP) || GetMonData(&party[i], MON_DATA_IS_EGG))
            continue;
        enum Species species = GetMonData(&party[i], MON_DATA_SPECIES);
        enum Move moves[MAX_MON_MOVES];
        for (u32 m = 0; m < MAX_MON_MOVES; m++)
            moves[m] = GetMonData(&party[i], MON_DATA_MOVE1 + m);
        // GetSwitchScores passes wBaseType to every defensive matchup. GetAbility
        // reads the candidate's ability directly and preserves those type bytes.
        enum Species defensiveSpecies = sharedBaseSpecies != SPECIES_NONE ? sharedBaseSpecies : species;
        reserve.types[0] = GetSpeciesType(defensiveSpecies, 0);
        reserve.types[1] = GetSpeciesType(defensiveSpecies, 1);
        reserve.types[2] = TYPE_MYSTERY;
        reserve.ability = GetMonAbility(&party[i]);
        reserve.item = GetItemHoldEffect(GetMonData(&party[i], MON_DATA_HELD_ITEM));
        s32 score = 10 + BestAttackingMatchup(moves, FALSE, &reserve, &player)
                       - BestAttackingMatchup(gPolishedPlayerUsedMoves, TRUE, &player, &reserve);
        // GetSwitchScores keeps the earliest living reserve on a tie.
        if (score > best.score)
            best = (struct PolishedReserve){.partyIndex = i, .score = score};
    }
    return best;
}

bool32 PolishedSmartCanSwitch(enum BattlerId battler)
{
    return GetBattlerHoldEffect(battler) == HOLD_EFFECT_SHED_SHELL || CanPolishedRunAwayEscape(battler)
        || IS_BATTLER_OF_TYPE(battler, TYPE_GHOST)
        || (!IsAbilityPreventingEscape(battler) && !gBattleMons[battler].volatiles.wrapTurns
         && !gBattleMons[battler].volatiles.escapePrevention);
}

static u16 TrainerDamage(enum Move move, enum BattlerId a, enum BattlerId d,
                          const struct MatchupMon *user, const struct MatchupMon *target)
{
    struct DamageContext ctx = {.move = move, .baseMove = move, .chosenMove = gBattleStruct->polishedChoiceMove[a], .battlerAtk = a,
                                .battlerDef = d, .moveType = sSmartMoves[move].type, .weather = GetWeather(), .aiCalc = TRUE};
    ctx.abilities[a] = ActiveAbility(user, target);
    ctx.abilities[d] = DefendingAbility(user, target);
    ctx.holdEffects[a] = user->item;
    ctx.holdEffects[d] = target->item;
    bool32 ate = ctx.moveType == TYPE_NORMAL && (ctx.abilities[a] == ABILITY_PIXILATE || ctx.abilities[a] == ABILITY_GALVANIZE);
    if (move == MOVE_HIDDEN_POWER)
        ctx.moveType = GetDynamicMoveType(NULL, move, a, ctx.abilities[a], ctx.holdEffects[a], MON_IN_BATTLE);
    if (ate)
        ctx.moveType = ctx.abilities[a] == ABILITY_PIXILATE ? TYPE_FAIRY : TYPE_ELECTRIC;
    ctx.typeEffectivenessModifier = TrainerMoveMatchup(move, ctx.moveType, a, d, ctx.abilities[a], ctx.abilities[d], target);
    // Struggle returns before BattleCommand_stab applies the matchup.
    if (move == MOVE_STRUGGLE)
        ctx.typeEffectivenessModifier = UQ_4_12(1.0);
    return PolishedTrainerDamageBeforeRoll(&ctx, ate);
}

void PolishedScoreAggressiveMoves(enum BattlerId user, enum BattlerId target, u32 limitations, s32 *scores)
{
    const enum Move *moves = gBattleMons[user].moves;
    struct MatchupMon attacker = ReadActiveMon(user), defender = ReadActiveMon(target);
    u32 candidates = 0, bestSlot = 0, highest = 0;
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        enum Move move = moves[i];
        if ((limitations & (1u << i)) || !(sSmartMoves[move].flags & SMART_ATTACK)
            || move == MOVE_COUNTER || move == MOVE_MIRROR_COAT)
            continue;
        candidates |= 1u << i;
        u32 damage = TrainerDamage(moves[i], user, target, &attacker, &defender);
        if (damage >= highest) // The source also retains the last slot when all estimates are zero.
        {
            bestSlot = i;
            highest = damage;
        }
    }
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        if (i == bestSlot || !(candidates & (1u << i)))
            continue;
        enum Move move = moves[i];
        uq4_12_t matchup = TrainerMoveMatchup(move, sSmartMoves[move].type, user, target,
                                              ActiveAbility(&attacker, &defender), DefendingAbility(&attacker, &defender), &defender);
        scores[i] -= matchup ? 1 : 11;
    }
}

void PolishedScoreRiskyMoves(enum BattlerId user, enum BattlerId target, u32 limitations, s32 *scores)
{
    struct MatchupMon attacker = ReadActiveMon(user), defender = ReadActiveMon(target);
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        enum Move move = gBattleMons[user].moves[i];
        if ((limitations & (1u << i)) || !(sSmartMoves[move].flags & SMART_ATTACK))
            continue;
        // At exactly half HP Explosion still draws. Only bytes 200 through 255 proceed.
        if (move == MOVE_EXPLOSION && (2 * gBattleMons[user].hp > gBattleMons[user].maxHP || (Random() & 255) < 200))
            continue;
        if (TrainerDamage(move, user, target, &attacker, &defender) > gBattleMons[target].hp)
            scores[i] += 5;
    }
}

void PolishedReadSmartBattle(enum BattlerId user, enum BattlerId target, struct PolishedSmartAiContext *context)
{
    struct MatchupMon enemy = ReadActiveMon(user);
    struct MatchupMon player = ReadActiveMon(target);
    context->userGhost = IS_BATTLER_OF_TYPE(user, TYPE_GHOST);
    context->userReserve = CountUsablePartyMons(user) != 0;
    context->targetReserve = CountUsablePartyMons(target) != 0;
    context->targetShedShell = player.item == HOLD_EFFECT_SHED_SHELL;
    context->targetTrapped = gBattleMons[target].volatiles.wrapTurns || gBattleMons[target].volatiles.escapePrevention
                          || IsTrappedByPolishedAbility(target);
    enum Move locked = gLockedMoves[target];
    context->targetCharging = gBattleMons[target].volatiles.multipleTurns
                           && (locked == MOVE_SOLAR_BEAM || locked == MOVE_FLY || locked == MOVE_DIG);
    context->targetLastMove = gLastMoves[target] < MOVES_COUNT ? gLastMoves[target] : MOVE_NONE;
    if (context->targetLastMove != MOVE_NONE)
        context->targetMatchup = SmartMatchup(context->targetLastMove, sSmartMoves[context->targetLastMove].type, &player, &enemy);
    context->switchScore = gPolishedAiSwitchScore;
    if (context->userReserve)
        context->bestReserveScore = PolishedBestReserve(user, target, SPECIES_NONE).score;
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        enum Move move = gBattleMons[user].moves[i];
        if (sSmartMoves[move].flags & SMART_PRIORITY)
            context->priorityDamage[i] = TrainerDamage(move, user, target, &enemy, &player);
    }
}

static s32 CounterScore(enum Move move, enum Move selected)
{
    u32 category = sSmartMoves[move].flags & SMART_SPECIAL;
    u32 count = 0;
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        u32 flags = sSmartMoves[gPolishedPlayerUsedMoves[i]].flags;
        if ((flags & (SMART_ATTACK | SMART_SPECIAL)) == (SMART_ATTACK | category))
            count++;
    }
    if (!count) return -1;
    if (count >= 3 || (sSmartMoves[selected].flags & (SMART_ATTACK | SMART_SPECIAL)) == (SMART_ATTACK | category))
        return (Random() & 255) >= 100;
    return 0;
}

static s32 ProtectScore(const struct BattlePokemon *user, const struct BattlePokemon *target, bool32 charged)
{
    bool32 repeated = user->volatiles.consecutiveMoveUses != 0;
    if (!repeated && !target->volatiles.lockOn && (charged || (target->volatiles.rolloutTimer
     && ((target->status1 & STATUS1_TOXIC_POISON) || target->volatiles.leechSeed
      || target->volatiles.cursed || target->volatiles.rolloutTimer >= 3))))
        return (Random() & 255) >= 50;
    return -(s32)repeated - ((Random() & 255) >= 20 ? 2 : 0);
}

s32 PolishedScoreReactiveMove(const struct BattlePokemon *user, const struct BattlePokemon *target, u32 slot,
                             struct PolishedSmartAiContext *ctx)
{
    enum Move move = user->moves[slot];
    if (sSmartMoves[move].flags & SMART_PRIORITY)
    {
        if (PolishedSmartUserIsFaster(ctx)) return 0;
        if (target->volatiles.semiInvulnerable == STATE_ON_AIR || target->volatiles.semiInvulnerable == STATE_UNDERGROUND)
            return -10;
        return ctx->priorityDamage[slot] > target->hp ? 3 : 0;
    }
    switch (move)
    {
    case MOVE_COUNTER:
    case MOVE_MIRROR_COAT:
        return CounterScore(move, ctx->targetSelectedMove);
    case MOVE_ENCORE:
        if (!PolishedSmartUserIsFaster(ctx)) return -3;
        if (!ctx->targetLastMove) return -10;
        if ((sSmartMoves[ctx->targetLastMove].flags & SMART_ATTACK) && ctx->targetMatchup < UQ_4_12(1.0))
        {
            if (ctx->targetMatchup != 0) return 0;
        }
        else if (!(sSmartMoves[ctx->targetSelectedMove].flags & SMART_ENCORE)) return -3;
        return (Random() & 255) >= 70 ? 2 : 0;
    case MOVE_DISABLE:
        if (PolishedSmartUserIsFaster(ctx) && (sSmartMoves[ctx->targetSelectedMove].flags & SMART_USEFUL))
            return (Random() & 255) >= 100;
        return (Random() & 255) >= 20 ? -1 : 0;
    case MOVE_ROAR:
        return ctx->switchScore >= 10 ? -1 : 0;
    case MOVE_MEAN_LOOK:
        if (2u * user->hp <= user->maxHP) return -1;
        if (!ctx->targetReserve || ctx->targetGhost) return -10;
        if ((target->status1 & STATUS1_TOXIC_POISON) || target->volatiles.infatuation
         || target->volatiles.foresight || target->volatiles.rolloutTimer)
            return (Random() & 255) >= 50 ? 3 : 0;
        return ctx->switchScore < 11 ? -1 : 0;
    case MOVE_CURSE:
        if (!ctx->userGhost) return 0;
        if (target->volatiles.cursed) return -10;
        return (s32)ctx->userReserve + (4u * user->hp <= user->maxHP ? 2 : 0)
             - (ctx->targetReserve && (ctx->targetGhost || ctx->targetShedShell || ctx->targetAbility == ABILITY_RUN_AWAY || !ctx->targetTrapped));
    case MOVE_PERISH_SONG:
        if (!ctx->userReserve || target->volatiles.perishSong
         || (ctx->targetAbility == ABILITY_SOUNDPROOF && ctx->userAbility != ABILITY_MOLD_BREAKER))
            return -5;
        ctx->switchScore = ctx->bestReserveScore;
        if (!ctx->switchScore) return -5;
        return !ctx->targetReserve || (!ctx->targetGhost && !ctx->targetShedShell && ctx->targetTrapped) ? 3 : 0;
    case MOVE_PROTECT:
        return ProtectScore(user, target, ctx->targetCharging);
    case MOVE_BATON_PASS:
        // HL points at the unused byte after the seven stat stages when the source writes its adjustment.
        return 0;
    default:
        return 0;
    }
}
#endif
