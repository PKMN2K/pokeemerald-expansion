#include "global.h"
#include "battle.h"
#include "battle_controllers.h"
#include "battle_interface.h"
#include "battle_main.h"
#include "battle_message.h"
#include "battle_move_resolution.h"
#include "battle_setup.h"
#include "battle_util.h"
#include "constants/battle_move_resolution.h"
#include "constants/battle_string_ids.h"
#include "constants/opponents.h"
#include "event_data.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "pokemon.h"
#include "save.h"
#include "tools/polished_port/tests/controlled_rng.h"
#include "tools/polished_port/tests/sleep_talk_fixture.h"

struct VariationTrial
{
    u8 attack, defense, userType, targetType, hp;
    u16 targetHP;
    u8 first[5], second[5];
};

struct HitTrial
{
    bool8 enabled;
    u8 stage, targetFriendship, accuracy[2], affection[2];
};

struct BindingTrial
{
    enum Move priorMove;
    enum Item targetItem;
    u8 priorTurns, byte;
    bool8 enabled, sweep;
};

struct GroundMatchup
{
    bool8 enabled, inverse;
    enum Type secondType;
    enum Item targetItem;
    u8 dvBits;
    enum Type hiddenType;
};

struct AbsorptionTrial
{
    u16 initialHP;
    bool8 capped, fireGrass, powered;
    u8 attackStage;
};

struct CriticalTrial
{
    enum Move move;
    enum Ability actorAbility, targetAbility;
    enum Item item;
    u8 first[5], second[5], friendship;
    bool8 trainer, affection, focus, protect, immune, flinch;
    u8 subHP;
    bool8 accuracy, flying, underground;
    struct VariationTrial variation;
    struct HitTrial hit;
    u8 magnitude[2];
    struct BindingTrial binding;
    struct GroundMatchup ground;
    struct AbsorptionTrial absorption;
    bool8 observeSubstitute;
    struct { u8 own, target, spDefense; } screens;
};

static const struct CriticalTrial sTrials[] = {/* TRIALS */};
static const u16 sGroupEnds[] = {0, /* GROUP ENDS */};
static EWRAM_DATA const struct CriticalTrial *sTrial = NULL;
static EWRAM_DATA enum BattlerId sActor = 0;
static EWRAM_DATA u8 sGroup = 0, sSeen = 0;
static EWRAM_DATA bool8 sInitialized = FALSE;
static EWRAM_DATA u16 sTargetHP = 0;
EWRAM_DATA volatile u8 gCritErrors = 0, gCritComplete = 0;
EWRAM_DATA volatile u8 gCritDraws = 0, gCritEvents[5][6] = {};
EWRAM_DATA volatile u8 gCritStrikes = 0, gCritFlags[5] = {}, gCritMessages = 0;
EWRAM_DATA volatile u8 gCritHit = 0, gCritCounter = 0, gCritActorPP = 0, gCritTargetPP = 0;

EWRAM_DATA volatile u8 gCritRolls = 0, gCritVariation[5][9] = {};
EWRAM_DATA volatile u16 gCritDamage[5] = {};
EWRAM_DATA volatile u16 gCritTargetLoss = 0, gCritTargetHP = 0;
EWRAM_DATA volatile u8 gCritTargetStages[2] = {};
EWRAM_DATA volatile u16 gCritActorHP = 0;
EWRAM_DATA volatile u8 gCritFlashFire = 0, gCritTargetAttack = 0, gCritRampage = 0;
EWRAM_DATA volatile u8 gCritSubLoss = 0, gCritTargetTrapped = 0;
// Up to five strikes on the substitute, one fade and one hit-count message.
EWRAM_DATA volatile u8 gCritSubEventCount = 0, gCritSubEvents[7][3] = {};

EWRAM_DATA volatile u8 gCritConsumed = 0, gCritSpeed = 0;
EWRAM_DATA volatile u8 gCritPolicySpeed = 0;
EWRAM_DATA volatile u8 gCritHitChecks = 0, gCritHitEvents[2][7] = {};

EWRAM_DATA volatile u8 gCritStrengths = 0, gCritAnnouncements = 0, gCritMagnitude[2][5] = {};
EWRAM_DATA volatile u8 gCritBindCount = 0, gCritBindDraw[2] = {}, gCritBindState[2][3] = {};
EWRAM_DATA volatile bool8 gCritBindWaiting = FALSE;
EWRAM_DATA volatile u8 gCritGroundMessageCount = 0, gCritGroundMessages[4] = {}, gCritHiddenType = 0;
EWRAM_DATA volatile u8 gCritScreenTimers[4] = {};
EWRAM_DATA volatile bool8 gCritItemRetained = FALSE;
static EWRAM_DATA MainCallback sResume = NULL;
static EWRAM_DATA u8 sBindingByte = 0;

// All inputs in one duration sweep share the same battle up to the first menu.
static void ChooseBindingByte(void)
{
    u32 n = SleepTestTrialIndex(gMain.newKeys);
    if (n && n <= 256)
    {
        sBindingByte = n - 1;
        gCritBindWaiting = FALSE;
        gMain.callback1 = sResume;
    }
}

u32 __real_PolishedBindingTurns(void);
u32 __wrap_PolishedBindingTurns(void)
{
    if (!sTrial || !sSeen)
        return __real_PolishedBindingTurns();
    if (gCritBindCount++ || gBattlerAttacker != sActor || gCurrentMove != sTrial->move)
        gCritErrors++;
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    rng_value_t expected = ControlledSeed(sBindingByte, 0);
    gRngValue = expected;
    u32 turns = __real_PolishedBindingTurns();
    u8 bytes[3];
    if (RecordDraws(expected, ambient, bytes, &gCritErrors) != 1)
        gCritErrors++;
    REG_IME = ime;
    gCritBindDraw[0] = gCritStrikes;
    gCritBindDraw[1] = bytes[0];
    return turns;
}

// At the defender's action and at the next menu, translate the GBA damage
// ticks to the source counter, which includes the final release turn.
static void RecordBinding(u32 index)
{
    struct BattlePokemon *mon = &gBattleMons[GetOppositeBattler(sActor)];
    if (mon->volatiles.wrapped)
    {
        enum Move move = mon->volatiles.wrappedMove;
        if (move == sTrial->move)
            gCritBindState[index][0] = 1;
        else if (move != MOVE_NONE && move == sTrial->binding.priorMove)
            gCritBindState[index][0] = 2;
        else
            gCritErrors++;
        gCritBindState[index][1] = mon->volatiles.wrapTurns + 1;
    }
    gCritBindState[index][2] = sTargetHP - mon->hp;
}

u32 __real_PolishedMagnitudeByte(void);
u32 __wrap_PolishedMagnitudeByte(void)
{
    if (!sTrial || !sSeen)
        return __real_PolishedMagnitudeByte();

    u32 n = gCritStrengths;
    if (gCurrentMove != MOVE_MAGNITUDE || gBattlerAttacker != sActor
     || n >= ARRAY_COUNT(gCritMagnitude) || n != gCritAnnouncements || n != gCritStrikes)
    {
        gCritErrors++;
        return __real_PolishedMagnitudeByte();
    }
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    rng_value_t expected = ControlledSeed(sTrial->magnitude[n], 0);
    gRngValue = expected;
    u32 roll = __real_PolishedMagnitudeByte();
    u8 bytes[3];
    if (RecordDraws(expected, ambient, bytes, &gCritErrors) != 1 || roll != bytes[0])
        gCritErrors++;
    REG_IME = ime;
    gCritMagnitude[n][0] = gCritHitChecks;
    gCritMagnitude[n][1] = gCritDraws;
    gCritMagnitude[n][2] = roll;
    gCritStrengths++;
    return roll;
}

bool32 __real_PolishedAffectionEvades(void);
bool32 __real_PolishedAccuracyChance(u32 accuracy);

static bool32 RecordHitCheck(bool32 affection, u32 threshold)
{
    const u8 *seq = affection ? sTrial->hit.affection : sTrial->hit.accuracy;
    if (gCritHitChecks >= ARRAY_COUNT(gCritHitEvents) || gCritDraws || gCritStrikes
     || gCurrentMove != sTrial->move)
    {
        gCritErrors++;
        return FALSE;
    }
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    rng_value_t expected = ControlledSeed(seq[0], seq[1]);
    gRngValue = expected;
    bool32 result = affection ? __real_PolishedAffectionEvades() : __real_PolishedAccuracyChance(threshold);
    if (threshold >= 256)
    {
        if (!result || memcmp(&expected, &gRngValue, sizeof(expected)))
            gCritErrors++;
        gRngValue = ambient;
    }
    else
    {
        volatile u8 *event = gCritHitEvents[gCritHitChecks++];
        event[0] = affection ? 10 : 100;
        event[1] = threshold;
        event[2] = result;
        event[3] = RecordDraws(expected, ambient, &event[4], &gCritErrors);
    }
    REG_IME = ime;
    return result;
}

bool32 __wrap_PolishedAffectionEvades(void)
{
    if (sTrial && sTrial->hit.enabled && sSeen && gBattlerAttacker == sActor)
        return RecordHitCheck(TRUE, 1);
    return __real_PolishedAffectionEvades();
}

bool32 __wrap_PolishedAccuracyChance(u32 accuracy)
{
    if (sTrial && sSeen && gBattlerAttacker == sActor)
    {
        if (sTrial->hit.enabled)
            return RecordHitCheck(FALSE, accuracy);
        // Isolate the critical and damage commands following a Stone Edge miss.
        if (sTrial->accuracy)
        {
            if (accuracy != 80)
                gCritErrors++;
            return FALSE;
        }
    }
    return __real_PolishedAccuracyChance(accuracy);
}

// Supply the input bytes, then observe how far the production sampler advanced.
bool32 __real_PolishedCriticalChance(u32 numerator);
bool32 __wrap_PolishedCriticalChance(u32 numerator)
{
    if (!sTrial || !sSeen)
        return __real_PolishedCriticalChance(numerator);
    u32 n = gCritDraws;
    if (n >= ARRAY_COUNT(gCritEvents) || gBattlerAttacker != sActor || gCurrentMove != sTrial->move)
    {
        gCritErrors++;
        return __real_PolishedCriticalChance(numerator);
    }
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    rng_value_t expected = ControlledSeed(sTrial->first[n], sTrial->second[n]);
    gRngValue = expected;
    volatile u8 *event = gCritEvents[n];
    event[0] = numerator;
    event[1] = __real_PolishedCriticalChance(numerator);
    event[2] = RecordDraws(expected, ambient, &event[3], &gCritErrors);
    gCritDraws++;
    REG_IME = ime;
    return event[1];
}

// Capture the real sampler, its position relative to critical and the
// values on each side of integer rounding, including discarded attacks.
u32 __real_PolishedDamageVariation(u32 damage);
u32 __wrap_PolishedDamageVariation(u32 damage)
{
    if (!sTrial || !sSeen || !sTrial->variation.attack)
        return __real_PolishedDamageVariation(damage);
    if (sTrial->move == MOVE_MAGNITUDE && gCritAnnouncements != gCritStrikes + 1)
        gCritErrors++;
    u32 n = gCritRolls;
    if (n >= ARRAY_COUNT(gCritVariation) || gBattlerAttacker != sActor || gCurrentMove != sTrial->move)
    {
        gCritErrors++;
        return __real_PolishedDamageVariation(damage);
    }
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    rng_value_t expected = ControlledSeed(sTrial->variation.first[n], sTrial->variation.second[n]);
    gRngValue = expected;
    u32 result = __real_PolishedDamageVariation(damage);
    if (damage < 2)
    {
        if (result != damage || memcmp(&expected, &gRngValue, sizeof(expected)))
            gCritErrors++;
        gRngValue = ambient;
    }
    else
    {
        volatile u8 *event = gCritVariation[n];
        event[0] = gCritDraws;
        event[1] = damage;
        event[2] = damage >> 8;
        event[3] = result;
        event[4] = result >> 8;
        event[5] = RecordDraws(expected, ambient, &event[6], &gCritErrors);
        gCritRolls++;
    }
    REG_IME = ime;
    return result;
}

s32 __real_CalculateMoveDamage(struct DamageContext *ctx);
s32 __wrap_CalculateMoveDamage(struct DamageContext *ctx)
{
    s32 damage = __real_CalculateMoveDamage(ctx);
    if (sTrial && sSeen && ctx->battlerAtk == sActor && ctx->move == sTrial->move)
    {
        if (gCritStrikes >= ARRAY_COUNT(gCritFlags) || damage <= 0
         || ctx->isCrit != gSpecialStatuses[ctx->battlerDef].criticalHit)
            gCritErrors++;
        else
        {
            gCritDamage[gCritStrikes] = damage;
            gCritFlags[gCritStrikes++] = ctx->isCrit;
        }
    }
    return damage;
}

static void SetScreens(enum BattleSide side, u8 packed)
{
    if (packed & 15)
    {
        gSideStatuses[side] |= SIDE_STATUS_REFLECT;
        gSideTimers[side].reflectTimer = packed & 15;
    }
    if (packed >> 4)
    {
        gSideStatuses[side] |= SIDE_STATUS_LIGHTSCREEN;
        gSideTimers[side].lightscreenTimer = packed >> 4;
    }
}

static void ReadScreens(enum BattleSide side, volatile u8 *timers)
{
    timers[0] = gSideTimers[side].reflectTimer;
    timers[1] = gSideTimers[side].lightscreenTimer;
    if (!!(gSideStatuses[side] & SIDE_STATUS_REFLECT) != !!timers[0]
     || !!(gSideStatuses[side] & SIDE_STATUS_LIGHTSCREEN) != !!timers[1])
        gCritErrors++;
}

enum CancelerResult __real_DoAttackCanceler(void);
enum CancelerResult __wrap_DoAttackCanceler(void)
{
    if (sTrial && !(sSeen & (1u << gBattlerAttacker)))
    {
        bool32 actor = gBattlerAttacker == sActor;
        if ((!sSeen && !actor) || gCurrentMove != (actor ? sTrial->move : MOVE_SPLASH))
            gCritErrors++;
        sSeen |= 1u << gBattlerAttacker;
        if (actor)
        {
            enum BattlerId target = GetOppositeBattler(sActor);
            struct BattlePokemon *mon = &gBattleMons[target];
            const struct VariationTrial *v = &sTrial->variation;
            if (v->attack)
            {
                struct BattlePokemon *user = &gBattleMons[sActor];
                user->attack = user->spAttack = v->attack;
                mon->defense = mon->spDefense = v->defense;
                user->types[0] = user->types[1] = v->userType;
                mon->types[0] = v->targetType;
                mon->types[1] = sTrial->ground.enabled ? sTrial->ground.secondType : v->targetType;
                user->hp = v->hp;
                user->maxHP = 150;
                mon->hp = mon->maxHP = v->targetHP;
                user->statStages[STAT_ATK] = user->statStages[STAT_SPATK] = DEFAULT_STAT_STAGE;
                mon->statStages[STAT_DEF] = mon->statStages[STAT_SPDEF] = DEFAULT_STAT_STAGE;
            }
            else
                mon->types[0] = mon->types[1] = sTrial->immune ? TYPE_GHOST : TYPE_WATER;
            if (sTrial->screens.own)
            {
                mon->spDefense = sTrial->screens.spDefense;
                SetScreens(GetBattlerSide(sActor), sTrial->screens.own);
                SetScreens(GetBattlerSide(target), sTrial->screens.target);
            }
            if (sTrial->absorption.initialHP)
            {
                mon->hp = sTrial->absorption.initialHP;
                mon->statStages[STAT_SPEED] = mon->statStages[STAT_SPATK] = sTrial->absorption.capped ? MAX_STAT_STAGE : DEFAULT_STAT_STAGE;
            }
            if (sTrial->absorption.fireGrass)
            {
                mon->volatiles.flashFireBoosted = sTrial->absorption.powered;
                mon->statStages[STAT_ATK] = DEFAULT_STAT_STAGE + sTrial->absorption.attackStage;
            }
            sTargetHP = mon->hp;
            gBattleMons[sActor].statStages[STAT_ACC] = sTrial->accuracy ? DEFAULT_STAT_STAGE : MAX_STAT_STAGE;
            if (sTrial->hit.enabled)
            {
                gBattleMons[sActor].statStages[STAT_ACC] = sTrial->hit.stage;
                mon->statStages[STAT_EVASION] = DEFAULT_STAT_STAGE;
            }
            if (sTrial->flying)
                mon->volatiles.semiInvulnerable = STATE_ON_AIR;
            if (sTrial->underground)
                mon->volatiles.semiInvulnerable = STATE_UNDERGROUND;
            if (sTrial->focus)
                gBattleMons[sActor].volatiles.focusEnergy = TRUE;
            if (sTrial->protect)
                gProtectStructs[target].protected = PROTECT_NORMAL;
            if (sTrial->flinch)
                gBattleMons[sActor].volatiles.flinched = TRUE;
            if (sTrial->subHP)
            {
                mon->volatiles.substitute = TRUE;
                mon->volatiles.substituteHP = sTrial->subHP;
            }
            if (sTrial->binding.priorTurns)
            {
                mon->volatiles.wrapped = TRUE;
                mon->volatiles.wrappedBy = sActor;
                mon->volatiles.wrappedMove = sTrial->binding.priorMove;
                mon->volatiles.wrapTurns = sTrial->binding.priorTurns - 1;
            }
        }
        else if (sTrial->binding.enabled)
            RecordBinding(0);
    }
    return __real_DoAttackCanceler();
}

static void RecordGroundMessage(u8 message)
{
    if (gCritGroundMessageCount >= ARRAY_COUNT(gCritGroundMessages))
        gCritErrors++;
    else
        gCritGroundMessages[gCritGroundMessageCount++] = message;
}

// Other Ground message codes are the type multipliers in sixteenths.
enum { GROUND_MSG_IMMUNE = 1, GROUND_MSG_LEVITATE, GROUND_MSG_MISS,
       GROUND_MSG_POLICY = 5, GROUND_MSG_PLAYER_EVADED, GROUND_MSG_TRAINER_EVADED,
       GROUND_MSG_ABSORBED = 9, GROUND_MSG_PROTECTED, ABSORPTION_MSG_FULL_HP, ABSORPTION_MSG_HEALED, ABSORPTION_MSG_FAILED,
       ABSORPTION_MSG_FIRE_POWERED, ABSORPTION_MSG_ATTACK_ROSE,
       SCREEN_MSG_BROKE_REFLECT = 17, SCREEN_MSG_BROKE_LIGHT, SCREEN_MSG_CRITICAL };

static void RecordHiddenPowerType(const struct DamageContext *ctx)
{
    if (sTrial && sTrial->ground.enabled && sTrial->hit.enabled && sSeen && ctx->updateFlags
     && ctx->battlerAtk == sActor && ctx->move == MOVE_HIDDEN_POWER)
    {
        u8 type = ctx->moveType == TYPE_MYSTERY ? 1 : ctx->moveType == sTrial->ground.hiddenType ? 2 : 0;
        if (!type || (gCritHiddenType && gCritHiddenType != type))
            gCritErrors++;
        gCritHiddenType = type;
    }
}

bool32 __real_CanMoveBeBlockedByTarget(struct DamageContext *ctx, s32 priority);
bool32 __wrap_CanMoveBeBlockedByTarget(struct DamageContext *ctx, s32 priority)
{
    RecordHiddenPowerType(ctx);
    return __real_CanMoveBeBlockedByTarget(ctx, priority);
}

void __real_ConsumePolishedMissedDamageRolls(struct DamageContext *ctx);
void __wrap_ConsumePolishedMissedDamageRolls(struct DamageContext *ctx)
{
    RecordHiddenPowerType(ctx);
    __real_ConsumePolishedMissedDamageRolls(ctx);
}

uq4_12_t __real_CalcTypeEffectivenessMultiplier(struct DamageContext *ctx);
uq4_12_t __wrap_CalcTypeEffectivenessMultiplier(struct DamageContext *ctx)
{
    RecordHiddenPowerType(ctx);
    return __real_CalcTypeEffectivenessMultiplier(ctx);
}

void __real_CreateAbilityPopUp(enum BattlerId battler, enum Ability ability, bool32 doubles);
void __wrap_CreateAbilityPopUp(enum BattlerId battler, enum Ability ability, bool32 doubles)
{
    if (sTrial && sTrial->ground.enabled && sSeen && ability == ABILITY_LEVITATE)
    {
        if (battler != GetOppositeBattler(sActor))
            gCritErrors++;
        RecordGroundMessage(GROUND_MSG_LEVITATE);
    }
    else if (sTrial && sTrial->ground.enabled && sSeen && (sTrial->move == MOVE_HIDDEN_POWER || sTrial->absorption.initialHP)
          && ability == sTrial->targetAbility && ability != ABILITY_STEADFAST)
    {
        if (battler != GetOppositeBattler(sActor))
            gCritErrors++;
        bool32 earlySound = ability == ABILITY_SOUNDPROOF && sTrial->actorAbility != ABILITY_PRANKSTER;
        if (sTrial->absorption.initialHP && (gCritDraws != (earlySound ? 0 : 1) || gCritRolls))
            gCritErrors++;
        RecordGroundMessage(GROUND_MSG_ABSORBED);
    }
    __real_CreateAbilityPopUp(battler, ability, doubles);
}

void __real_BtlController_EmitPrintString(enum BattlerId battler, u32 buffer, enum StringID stringId);
void __wrap_BtlController_EmitPrintString(enum BattlerId battler, u32 buffer, enum StringID stringId)
{
    if (sTrial && sTrial->observeSubstitute
     && (stringId == STRINGID_SUBSTITUTEDAMAGED || stringId == STRINGID_PKMNSUBSTITUTEFADED || stringId == STRINGID_POLISHED_HIT_TIMES))
    {
        enum BattlerId target = GetOppositeBattler(sActor);
        u32 n = gCritSubEventCount;
        if (n >= ARRAY_COUNT(gCritSubEvents) || !gCritStrikes || gBattlerAttacker != sActor || gBattlerTarget != target)
            gCritErrors++;
        else
        {
            gCritSubEvents[n][0] = gCritStrikes;
            if (stringId == STRINGID_POLISHED_HIT_TIMES)
            {
                gCritSubEvents[n][1] = 2;
                gCritSubEvents[n][2] = gBattleTextBuff1[4];
            }
            else
            {
                gCritSubEvents[n][1] = (stringId == STRINGID_PKMNSUBSTITUTEFADED);
                gCritSubEvents[n][2] = gBattleMons[target].volatiles.substituteHP;
            }
            gCritSubEventCount++;
        }
    }
    if (sTrial && sTrial->ground.enabled)
    {
        switch (stringId)
        {
        case STRINGID_POLISHED_BROKE_REFLECT:
        case STRINGID_POLISHED_BROKE_LIGHT_SCREEN:
            if (sTrial->screens.own)
            {
                if (sTrial->move != MOVE_BRICK_BREAK || gBattlerAttacker != sActor || gBattlerTarget != GetOppositeBattler(sActor))
                    gCritErrors++;
                RecordGroundMessage(stringId == STRINGID_POLISHED_BROKE_REFLECT ? SCREEN_MSG_BROKE_REFLECT : SCREEN_MSG_BROKE_LIGHT);
            }
            break;
        case STRINGID_CRITICALHIT:
            if (sTrial->screens.own && sTrial->move == MOVE_BRICK_BREAK)
                RecordGroundMessage(SCREEN_MSG_CRITICAL);
            break;
        case STRINGID_POLISHED_FIRE_POWERED_UP:
            if (sTrial->absorption.fireGrass)
            {
                if (gBattleScripting.battler != GetOppositeBattler(sActor))
                    gCritErrors++;
                RecordGroundMessage(ABSORPTION_MSG_FIRE_POWERED);
            }
            break;
        case STRINGID_STATROSE:
            if (sTrial->absorption.fireGrass && sTrial->targetAbility == ABILITY_SAP_SIPPER
             && sSeen && gBattleScripting.battler == GetOppositeBattler(sActor))
            {
                if (gBattleTextBuff1[1] != B_BUFF_STAT || gBattleTextBuff1[2] != STAT_ATK)
                    gCritErrors++;
                RecordGroundMessage(ABSORPTION_MSG_ATTACK_ROSE);
            }
            break;
        case STRINGID_BUTITFAILED:
            if (sTrial->absorption.initialHP && sSeen && gBattlerAttacker == sActor)
                RecordGroundMessage(ABSORPTION_MSG_FAILED);
            break;
        case STRINGID_PKMNHPFULL:
        case STRINGID_PKMNRESTOREDHPUSING:
            if (sTrial->absorption.initialHP)
            {
                if (gBattleScripting.battler != GetOppositeBattler(sActor))
                    gCritErrors++;
                RecordGroundMessage(stringId == STRINGID_PKMNHPFULL ? ABSORPTION_MSG_FULL_HP : ABSORPTION_MSG_HEALED);
            }
            break;
        case STRINGID_POLISHED_TARGET_PROTECTING:
            if (gBattlerTarget != GetOppositeBattler(sActor) || !sTrial->protect)
                gCritErrors++;
            RecordGroundMessage(GROUND_MSG_PROTECTED);
            break;
        case STRINGID_POLISHED_ATTACK_MISSED:
        case STRINGID_POLISHED_PLAYER_EVADED:
        case STRINGID_POLISHED_TRAINER_EVADED:
            if (gBattlerAttacker != sActor || gBattlerTarget != GetOppositeBattler(sActor))
                gCritErrors++;
            RecordGroundMessage(stringId == STRINGID_POLISHED_ATTACK_MISSED ? GROUND_MSG_MISS
                : stringId == STRINGID_POLISHED_PLAYER_EVADED ? GROUND_MSG_PLAYER_EVADED : GROUND_MSG_TRAINER_EVADED);
            break;
        case STRINGID_USINGITEMSTATOFPKMNROSE:
            if (gLastUsedItem == ITEM_BLUNDER_POLICY)
            {
                if (gBattleScripting.battler != sActor)
                    gCritErrors++;
                gCritPolicySpeed = gBattleMons[sActor].statStages[STAT_SPEED] - DEFAULT_STAT_STAGE;
                RecordGroundMessage(GROUND_MSG_POLICY);
            }
            break;
        case STRINGID_POLISHED_DOESNT_AFFECT:
            if (gBattlerTarget != GetOppositeBattler(sActor))
                gCritErrors++;
            RecordGroundMessage(GROUND_MSG_IMMUNE);
            break;
        case STRINGID_ITDOESNTAFFECT:
        case STRINGID_ITDOESNTAFFECTSCR:
            gCritErrors++;
            break;
        case STRINGID_MOSTLYINEFFECTIVE: RecordGroundMessage(4); break;
        case STRINGID_NOTVERYEFFECTIVE: RecordGroundMessage(8); break;
        case STRINGID_SUPEREFFECTIVE: RecordGroundMessage(32); break;
        case STRINGID_EXTREMELYEFFECTIVE: RecordGroundMessage(64); break;
        default: break;
        }
    }
    if (sTrial && stringId == STRINGID_MAGNITUDESTRENGTH)
    {
        u32 n = gCritAnnouncements;
        if (n >= ARRAY_COUNT(gCritMagnitude) || n >= gCritStrengths || n != gCritStrikes)
            gCritErrors++;
        else
        {
            gCritMagnitude[n][3] = gBattleStruct->magnitudeBasePower;
            gCritMagnitude[n][4] = gBattleTextBuff1[4];
            gCritAnnouncements++;
        }
    }
    if (sTrial && stringId == STRINGID_CRITICALHIT)
        gCritMessages++;
    __real_BtlController_EmitPrintString(battler, buffer, stringId);
}

void __real_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item);
void __wrap_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item)
{
    if (sTrial && battler == B_BATTLER_0)
    {
        struct BattlePokemon *actor = &gBattleMons[sActor];
        struct BattlePokemon *target = &gBattleMons[GetOppositeBattler(sActor)];
        if (!sSeen)
        {
            actor->ability = sTrial->actorAbility;
            // This probe installs the ability after the switch-in script normally activates Gas.
            actor->volatiles.neutralizingGas = actor->ability == ABILITY_NEUTRALIZING_GAS;
            actor->item = sTrial->item;
            target->ability = sTrial->targetAbility;
            target->item = sTrial->ground.enabled ? sTrial->ground.targetItem : sTrial->binding.targetItem;
            sBindingByte = sTrial->binding.byte;
            if (sTrial->binding.sweep)
            {
                sResume = gMain.callback1;
                gMain.callback1 = ChooseBindingByte;
                gCritBindWaiting = TRUE;
            }
        }
        else
        {
            if (sSeen != 3 || !target->hp || gBattlerPartyIndexes[B_BATTLER_1] != 0)
                gCritErrors++;
            gCritHit = target->hp < sTargetHP ? 0 : target->volatiles.substitute && target->volatiles.substituteHP < 100 ? 1 : 2;
            gCritConsumed = actor->item == ITEM_NONE;
            if (sTrial->ground.enabled)
            {
                gCritItemRetained = target->item == sTrial->ground.targetItem;
                if (actor->item != ITEM_NONE && actor->item != sTrial->item)
                    gCritErrors++;
            }
            if (sTrial->screens.own)
            {
                ReadScreens(GetBattlerSide(sActor), gCritScreenTimers);
                ReadScreens(GetBattlerSide(GetOppositeBattler(sActor)), gCritScreenTimers + 2);
            }
            gCritSpeed = actor->statStages[STAT_SPEED] - DEFAULT_STAT_STAGE;
            gCritTargetLoss = sTargetHP - target->hp;
            gCritTargetHP = target->hp;
            gCritTargetStages[0] = target->statStages[STAT_SPEED] - DEFAULT_STAT_STAGE;
            gCritTargetStages[1] = target->statStages[STAT_SPATK] - DEFAULT_STAT_STAGE;
            gCritActorHP = actor->hp;
            gCritTargetAttack = target->statStages[STAT_ATK] - DEFAULT_STAT_STAGE;
            gCritFlashFire = target->volatiles.flashFireBoosted;
            gCritRampage = actor->volatiles.rampageTurns != 0;
            gCritTargetTrapped = target->volatiles.wrapped;
            gCritSubLoss = sTrial->subHP - (target->volatiles.substitute ? target->volatiles.substituteHP : 0);
            if (sTrial->binding.enabled)
                RecordBinding(1);
            gCritCounter = gPartyCriticalHits[0];
            gCritActorPP = actor->pp[0];
            gCritTargetPP = target->pp[0];
            gCritComplete++;
        }
    }
    __real_BtlController_EmitChooseAction(battler, buffer, action, item);
}

void CB2_MoveMachineAudit(void)
{
    if (!sInitialized)
    {
        SetSaveBlocksPointers(0);
        ResetMenuAndMonGlobals();
        Save_ResetSaveCounters();
        Sav2_ClearSetDefault();
        MoveSaveBlocks_ResetHeap();
        NewGameInitData();
        sInitialized = TRUE;
    }
    u32 n = SleepTestTrialIndex(gMain.newKeys);
    if (!sGroup)
    {
        if (n && n < ARRAY_COUNT(sGroupEnds))
            sGroup = n;
        return;
    }
    if (!n || sGroupEnds[sGroup - 1] + n > sGroupEnds[sGroup])
        return;
    sTrial = &sTrials[sGroupEnds[sGroup - 1] + n - 1];
    sActor = sTrial->trainer ? B_BATTLER_1 : B_BATTLER_0;
    StartSleepTalkTestBattle(&sTrial->move, 1, sTrial->trainer, TRUE);
    struct Pokemon *actor = &gParties[sTrial->trainer ? B_TRAINER_OPPONENT_A : B_TRAINER_PLAYER][0];
    struct Pokemon *target = &gParties[sTrial->trainer ? B_TRAINER_PLAYER : B_TRAINER_OPPONENT_A][0];
    if (sTrial->ground.enabled)
    {
        // Both sides have already committed their moves in the source recording.
        // Give the trainer a single battler so it uses Ground even against a visible Air Balloon.
        for (u32 i = 1; i < PARTY_SIZE; i++)
            ZeroMonData(&gParties[B_TRAINER_OPPONENT_A][i]);
        gPartiesCount[B_TRAINER_OPPONENT_A] = 1;
        if (sTrial->ground.inverse)
            TRAINER_BATTLE_PARAM.opponentA = TRAINER_PC_INVER_1;
        SetMonData(actor, MON_DATA_HELD_ITEM, &sTrial->item);
        SetMonData(target, MON_DATA_HELD_ITEM, &sTrial->ground.targetItem);
        if (sTrial->move == MOVE_HIDDEN_POWER)
        {
            for (u32 i = 0; i < NUM_STATS; i++)
            {
                u8 iv = 2 * ((sTrial->ground.dvBits >> i) & 1);
                SetMonData(actor, MON_DATA_HP_IV + i, &iv);
            }
        }
    }
    SetMonData(actor, MON_DATA_PP1, &(u8){10});
    SetMonData(actor, MON_DATA_STATUS, &(u32){0});
    SetMonData(actor, MON_DATA_ATK, &(u16){1});
    SetMonData(actor, MON_DATA_SPATK, &(u16){1});
    SetMonData(actor, MON_DATA_FRIENDSHIP, &sTrial->friendship);
    SetMonData(target, MON_DATA_FRIENDSHIP, &sTrial->hit.targetFriendship);
    SetMonData(target, MON_DATA_PP1, &(u8){10});
    if (sTrial->affection)
        FlagSet(FLAG_POLISHED_AFFECTION);
    else
        FlagClear(FLAG_POLISHED_AFFECTION);
}
