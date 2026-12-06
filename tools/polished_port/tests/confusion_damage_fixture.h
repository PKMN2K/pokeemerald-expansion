// Included only when replaying the cartridge's self-hit damage probe.
#include "battle_util.h"
#include "test/battle/polished_confusion_vectors.h"

struct DamageProfile
{
    u8 level, attackStage, defenseStage;
    u16 attack, defense, hp, maxHp;
    enum Ability ability;
    enum Item item;
    bool8 burn, endure;
};

static const struct DamageProfile sDamageProfiles[] = {/* DAMAGE PROFILES */};
static const u8 sProfileIndices[] = {/* PROFILE INDICES */};
EWRAM_DATA volatile u16 gConfusionVectorDamage[ARRAY_COUNT(sPolishedConfusionVectors)] = {};
EWRAM_DATA volatile u32 gConfusionVectorCount = 0, gConfusionVectorOutOfRange = 0;

static EWRAM_DATA u16 sOtherHpBefore = 0;
EWRAM_DATA volatile struct
{
    u32 calculations, written, damage, hpBefore, hpAfter, sentHp, targetHpLost, substituteHp, keptItem, pp, matchedInputs;
} gConfusionDamageWrite = {};

static const struct DamageProfile *CurrentDamageProfile(void)
{
    return &sDamageProfiles[sProfileIndices[sTrial - sTrials]];
}

static void PrepareDamageParty(struct Pokemon *actor)
{
    const struct DamageProfile *profile = CurrentDamageProfile();
    SetMonData(actor, MON_DATA_LEVEL, &profile->level);
    SetMonData(actor, MON_DATA_ATK, &profile->attack);
    SetMonData(actor, MON_DATA_DEF, &profile->defense);
    SetMonData(actor, MON_DATA_MAX_HP, &profile->maxHp);
    SetMonData(actor, MON_DATA_HP, &profile->hp);
    SetMonData(actor, MON_DATA_HELD_ITEM, &profile->item);
    SetMonData(actor, MON_DATA_STATUS, &(u32){profile->burn ? STATUS1_BURN : 0});
}

s32 __real_CalculateMoveDamage(struct DamageContext *ctx);
static void PrepareDamageBattler(void)
{
    const struct DamageProfile *profile = CurrentDamageProfile();
    struct BattlePokemon *actor = &gBattleMons[sActor];
    actor->statStages[STAT_ATK] = profile->attackStage;
    actor->statStages[STAT_DEF] = profile->defenseStage;
    actor->ability = profile->ability;
    actor->volatiles.endured = profile->endure;

    if (sGroup == 1) // The first pair of battles measures the arithmetic before selecting a move.
    {
        struct BattlePokemon saved = *actor;
        struct DamageContext ctx = {
            .battlerAtk = sActor, .battlerDef = sActor, .move = MOVE_NONE, .moveType = TYPE_MYSTERY,
            .isSelfInflicted = TRUE, .fixedBasePower = 40,
        };
        ctx.abilities[sActor] = GetBattlerAbility(sActor);
        ctx.holdEffects[sActor] = GetBattlerHoldEffect(sActor);
        for (u32 i = 0; i < ARRAY_COUNT(sPolishedConfusionVectors); i++)
        {
            // Only the inputs come from the table. Python reads the actual ROM results.
            const typeof(*sPolishedConfusionVectors) *v = &sPolishedConfusionVectors[i];
            actor->level = v->level;
            actor->attack = v->attack;
            actor->defense = v->defense;
            actor->statStages[STAT_ATK] = v->attackStage;
            actor->statStages[STAT_DEF] = v->defenseStage;
            s32 damage = __real_CalculateMoveDamage(&ctx);
            if (damage < 0 || damage > 0xffff)
                gConfusionVectorOutOfRange++;
            gConfusionVectorDamage[i] = damage;
        }
        *actor = saved;
        gConfusionVectorCount = ARRAY_COUNT(sPolishedConfusionVectors);
    }
}

s32 __wrap_CalculateMoveDamage(struct DamageContext *ctx)
{
    s32 damage = __real_CalculateMoveDamage(ctx);
    if (sTrial && gInterruptChosen && ctx->isSelfInflicted && ctx->move == MOVE_NONE && ctx->battlerAtk == sActor)
    {
        const struct DamageProfile *p = CurrentDamageProfile();
        const struct BattlePokemon *actor = &gBattleMons[sActor];
        gConfusionDamageWrite.matchedInputs = actor->level == p->level && actor->attack == p->attack && actor->defense == p->defense
            && actor->statStages[STAT_ATK] == p->attackStage && actor->statStages[STAT_DEF] == p->defenseStage
            && actor->ability == p->ability && actor->item == p->item && !!(actor->status1 & STATUS1_BURN) == p->burn
            && actor->volatiles.endured == p->endure && actor->maxHP == p->maxHp;
        gConfusionDamageWrite.calculations++;
        gConfusionDamageWrite.damage = damage;
        gConfusionDamageWrite.hpBefore = gBattleMons[sActor].hp;
        sOtherHpBefore = gBattleMons[GetOppositeBattler(sActor)].hp;
    }
    return damage;
}

void __real_BtlController_EmitSetMonData(enum BattlerId, u32, u8, u8, u8, void *);
void __wrap_BtlController_EmitSetMonData(enum BattlerId battler, u32 buffer, u8 request, u8 mon, u8 size, void *data)
{
    if (gConfusionDamageWrite.calculations && !gConfusionDamageWrite.written && battler == sActor && request == REQUEST_HP_BATTLE)
    {
        const struct BattlePokemon *actor = &gBattleMons[sActor];
        gConfusionDamageWrite.hpAfter = actor->hp;
        gConfusionDamageWrite.sentHp = size == sizeof(u16) ? *(u16 *)data : 0xffffffff;
        gConfusionDamageWrite.targetHpLost = sOtherHpBefore - gBattleMons[GetOppositeBattler(sActor)].hp;
        gConfusionDamageWrite.substituteHp = actor->volatiles.substituteHP;
        gConfusionDamageWrite.keptItem = actor->item == CurrentDamageProfile()->item;
        gConfusionDamageWrite.pp = actor->pp[0];
        gConfusionDamageWrite.written = TRUE;
    }
    __real_BtlController_EmitSetMonData(battler, buffer, request, mon, size, data);
}
