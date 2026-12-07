#include "global.h"
#include "battle.h"
#include "battle_controllers.h"
#include "battle_main.h"
#include "battle_move_resolution.h"
#include "battle_setup.h"
#include "battle_util.h"
#include "constants/opponents.h"
#include "event_data.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "pokemon.h"
#include "random.h"
#include "save.h"
#include "tools/polished_port/tests/sleep_talk_fixture.h"

struct HitTrial
{
    enum Move move;
    enum Ability user, target;
    enum Item item;
    enum Type recipientType;
    u8 trainer, first, second, choice, touch, subHP;
    bool8 protect, lastPP, sameGender, knockout;
};

static const struct HitTrial sTrials[] = {/* TRIALS */};
static const u16 sGroupEnds[] = {0, /* GROUP ENDS */};
static EWRAM_DATA const struct HitTrial *sTrial = NULL;
static EWRAM_DATA enum BattlerId sActor = 0;
static EWRAM_DATA u8 sGroup = 0, sSeen = 0;
static EWRAM_DATA bool8 sInitialized = FALSE;
static EWRAM_DATA u16 sInitialHP = 0;
EWRAM_DATA volatile u8 gHitErrors = 0, gHitCount = 0, gHitEvents[8][2] = {};
EWRAM_DATA volatile u8 gHitComplete = 0, gHitPP = 0, gHitResult = 0;
EWRAM_DATA volatile u8 gHitAttracted = 0, gHitDisabled = 0;
EWRAM_DATA volatile u32 gHitUserStatus = 0, gHitTargetStatus = 0;

static rng_value_t ControlledSeed(u8 first, u8 second)
{
    // The second SFC32 result uses 9 * c. Its inverse modulo 256 is 57.
    // The known seed supplies FF FF 02 for two consecutive rejections.
    if (second == 255)
        return LocalRandomSeed(29903771);
    return (rng_value_t){.a = 0x7a000000 | ((u32)first << 16),
                         .c = (u32)(u8)(57 * second) << 16, .ctr = 1};
}

u32 __real_PolishedEffectSporeByte(void);
bool32 __real_PolishedHitAbilityChance(enum RandomTag tag);
u32 __real_PolishedSleepTurns(u32 minimum, u32 maximum);

enum { DRAW_CHOICE, DRAW_SLEEP, DRAW_ACTIVATION };
static const enum RandomTag sTags[] = {
    RNG_POISON_TOUCH, RNG_POISON_POINT, RNG_STATIC, RNG_FLAME_BODY,
    RNG_POLISHED_CONTACT_STATUS, RNG_CUTE_CHARM, RNG_CURSED_BODY,
};

// Feed the real sampler a controlled state. Walk a shadow copy to record
// exactly which bytes it consumed, then advance the ambient stream equally.
static u32 MeasureDraw(u32 kind, enum RandomTag tag, u8 first, u8 second)
{
    if (gBattlerAttacker != sActor || gCurrentMove != sTrial->move)
        gHitErrors++;
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t ambient = gRngValue;
    rng_value_t expected = ControlledSeed(first, second);
    gRngValue = expected;
    u32 result;
    if (kind == DRAW_CHOICE)
        result = __real_PolishedEffectSporeByte();
    else if (kind == DRAW_SLEEP)
        result = __real_PolishedSleepTurns(1, 3);
    else
    {
        u32 index = 0;
        while (index < ARRAY_COUNT(sTags) && sTags[index] != tag)
            index++;
        if (index == ARRAY_COUNT(sTags))
            gHitErrors++;
        kind += index;
        result = __real_PolishedHitAbilityChance(tag);
    }
    u32 start = gHitCount;
    while (gHitCount < ARRAY_COUNT(gHitEvents) && memcmp(&expected, &gRngValue, sizeof(expected)))
    {
        gHitEvents[gHitCount][0] = kind;
        gHitEvents[gHitCount][1] = LocalRandom(&expected) & 0xff;
        gHitCount++;
        LocalRandom(&ambient);
    }
    if (start == gHitCount || memcmp(&expected, &gRngValue, sizeof(expected)))
        gHitErrors++;
    gRngValue = ambient;
    REG_IME = ime;
    return result;
}

u32 __wrap_PolishedEffectSporeByte(void)
{
    if (!sTrial)
        return __real_PolishedEffectSporeByte();
    return MeasureDraw(DRAW_CHOICE, RNG_EFFECT_SPORE, sTrial->choice, 0);
}

bool32 __wrap_PolishedHitAbilityChance(enum RandomTag tag)
{
    if (!sTrial)
        return __real_PolishedHitAbilityChance(tag);
    if (tag == RNG_POISON_TOUCH && sTrial->target != ABILITY_NO_GUARD)
        return MeasureDraw(DRAW_ACTIVATION, tag, sTrial->touch, 0);
    return MeasureDraw(DRAW_ACTIVATION, tag, sTrial->first, sTrial->second);
}

u32 __wrap_PolishedSleepTurns(u32 minimum, u32 maximum)
{
    if (!sTrial)
        return __real_PolishedSleepTurns(minimum, maximum);
    if (minimum != 1 || maximum != 3)
        gHitErrors++;
    return MeasureDraw(DRAW_SLEEP, RNG_POLISHED_CONTACT_STATUS, 1, 0);
}

enum CancelerResult __real_DoAttackCanceler(void);
enum CancelerResult __wrap_DoAttackCanceler(void)
{
    if (sTrial && !(sSeen & (1u << gBattlerAttacker)))
    {
        bool32 actor = gBattlerAttacker == sActor;
        if ((!sSeen && actor) || gCurrentMove != (actor ? sTrial->move : MOVE_SPLASH))
            gHitErrors++;
        sSeen |= 1u << gBattlerAttacker;
        if (actor)
        {
            enum BattlerId target = GetOppositeBattler(sActor);
            struct BattlePokemon *mon = &gBattleMons[target];
            if (sTrial->knockout)
                mon->hp = 1;
            sInitialHP = mon->hp;
            struct BattlePokemon *recipient = sTrial->target == ABILITY_NO_GUARD ? mon : &gBattleMons[sActor];
            recipient->types[0] = recipient->types[1] = sTrial->recipientType;
            if (sTrial->protect)
                gProtectStructs[target].protected = PROTECT_NORMAL;
            if (sTrial->subHP)
            {
                mon->volatiles.substitute = TRUE;
                mon->volatiles.substituteHP = sTrial->subHP;
            }
        }
    }
    return __real_DoAttackCanceler();
}

static void RecordResult(void)
{
    struct BattlePokemon *user = &gBattleMons[sActor];
    struct BattlePokemon *target = &gBattleMons[GetOppositeBattler(sActor)];
    if (sSeen != 3 || gBattlerPartyIndexes[B_BATTLER_1] != 0 || (target->hp == 0) != sTrial->knockout)
        gHitErrors++;
    gHitUserStatus = user->status1;
    gHitTargetStatus = target->status1;
    gHitAttracted = user->volatiles.infatuation != 0;
    gHitDisabled = user->volatiles.disabledMove == sTrial->move && user->volatiles.disableTimer != 0;
    gHitPP = user->pp[0];
    if (!target->hp)
        gHitResult = 3;
    else if (target->hp == sInitialHP)
    {
        if (sTrial->protect)
            gHitResult = 2;
        else if ((sTrial->subHP == 1 && !target->volatiles.substitute)
              || (sTrial->subHP == 100 && target->volatiles.substitute && target->volatiles.substituteHP < 100))
            gHitResult = 1;
        else
            gHitErrors++;
    }
    gHitComplete++;
}

// For a knockout observe after the defending ability's script and before
// faint processing can replace a battler or leave the battle altogether.
u32 __real_AbilityBattleEffects(enum AbilityEffect effect, enum BattlerId battler, enum Ability ability, enum Move move, bool32 trigger);
u32 __wrap_AbilityBattleEffects(enum AbilityEffect effect, enum BattlerId battler, enum Ability ability, enum Move move, bool32 trigger)
{
    if (sTrial && sTrial->knockout && effect == ABILITYEFFECT_FORM_CHANGE_ON_HIT && gBattlerAttacker == sActor)
        RecordResult();
    return __real_AbilityBattleEffects(effect, battler, ability, move, trigger);
}

void __real_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item);
void __wrap_BtlController_EmitChooseAction(enum BattlerId battler, u32 buffer, u8 action, enum Item item)
{
    if (sTrial && battler == B_BATTLER_0)
    {
        if (!sSeen)
        {
            struct BattlePokemon *user = &gBattleMons[sActor];
            struct BattlePokemon *target = &gBattleMons[GetOppositeBattler(sActor)];
            user->ability = sTrial->user;
            target->ability = sTrial->target;
            user->item = sTrial->item;
            target->item = ITEM_NONE;
        }
        else if (!sTrial->knockout)
            RecordResult();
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
    StartSleepTalkTestBattle(&sTrial->move, 1, sTrial->trainer, FALSE);
    struct Pokemon *actor = &gParties[sTrial->trainer ? B_TRAINER_OPPONENT_A : B_TRAINER_PLAYER][0];
    struct Pokemon *target = &gParties[sTrial->trainer ? B_TRAINER_PLAYER : B_TRAINER_OPPONENT_A][0];
    UpdateMonPersonality(&actor->box, 255);
    UpdateMonPersonality(&target->box, sTrial->sameGender ? 255 : 0);
    SetMonData(actor, MON_DATA_PP1, &(u8){sTrial->lastPP ? 1 : 10});
    SetMonData(actor, MON_DATA_STATUS, &(u32){0});
    // The shared menu setup leaves defenses at zero. Keep every target
    // alive with low offenses and explicit defenses.
    SetMonData(actor, MON_DATA_ATK, &(u16){1});
    SetMonData(actor, MON_DATA_SPATK, &(u16){1});
    SetMonData(target, MON_DATA_DEF, &(u16){125});
    SetMonData(target, MON_DATA_SPDEF, &(u16){85});
}
