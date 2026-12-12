#ifndef GUARD_POLISHED_REWARDS_H
#define GUARD_POLISHED_REWARDS_H

enum PolishedEVMode
{
    POLISHED_EVS_NO, POLISHED_EVS_ALL, POLISHED_EVS_510
};

enum PolishedEVMode PolishedGetEVMode(void);
void PolishedNormalizePartyEVs(void);

struct PolishedExpContext
{
    u16 baseExp;
    u8 defeatedLevel, recipientLevel, participants, holders;
    bool8 participant, holder, traded, trainer, luckyEgg, scaled;
};

bool32 UsesPolishedPostBattleAbilities(void);
bool32 PolishedHasPayDayCoins(void);
u32 PolishedCollectPayDay(u32 coins, bool32 amuletCoin);
enum Item PolishedApplyPostBattleAbility(struct Pokemon *mon);
u32 PolishedExperience(const struct PolishedExpContext *ctx);
bool32 UsesPolishedRewardRules(enum BattlerId defeated);
bool32 PolishedIsTraded(struct Pokemon *mon);
u32 PolishedPrepareExperience(enum BattlerId defeated);
u32 PolishedBattleExperience(u32 partyId, enum BattlerId defeated);
void PolishedGainBattleEVs(struct Pokemon *mon, enum Species defeatedSpecies);

#endif
