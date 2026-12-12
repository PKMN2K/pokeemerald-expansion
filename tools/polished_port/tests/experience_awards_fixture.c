#include "global.h"
#include "battle.h"
#include "battle_script_commands.h"
#include "battle_util2.h"
#include "constants/battle_script_commands.h"
#include "constants/battle_string_ids.h"
#include "event_data.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "pokemon.h"
#include "polished_growth.h"
#include "polished_evolution.h"
#include "polished_tower.h"
#include "polished_rewards.h"
#include "save.h"

struct AwardCase
{
    enum Species species;
    u8 mode, defeated, recipient, sent, shares, fainted;
    bool8 trainer, traded, tradedAsOT, lucky;
    u32 exp, boost, evs;
};
static const struct AwardCase sCases[] = {
/* AWARD CASES */
};

EWRAM_DATA u32 gAwardIndex = 0;
EWRAM_DATA u32 gAwardState[4] = {0};

static const struct { enum Species species; u8 group; } sGrowthSpecies[] = {
/* GROWTH SPECIES */
};
static const u32 sGrowthCurves[][MAX_LEVEL] = {
/* GROWTH CURVES */
};

struct EffortCase
{
    enum Species defeated;
    enum Item item;
    u8 mode, pokerus;
    u8 before[NUM_STATS], after[NUM_STATS], bonus[NUM_STATS];
};
static const struct EffortCase sEffortCases[] = {
/* EFFORT CASES */
};

static const struct
{
    u8 mode, hp, before[NUM_STATS], after[NUM_STATS], remainingHP;
} sImportedParties[] = {
/* IMPORT CASES */
};

EWRAM_DATA u32 gImportIndex = 0;
EWRAM_DATA u32 gEffortIndex = 0;
EWRAM_DATA u32 gEVConsumers[3] = {0};
EWRAM_DATA u32 gGrowthChecks = 0;
EWRAM_DATA u32 gGrowthBounds = 0;

static bool32 CheckGrowth(void)
{
    u32 checkedGroups = 0;
    for (u32 i = 0; i < ARRAY_COUNT(sGrowthSpecies); i++)
    {
        enum Species species = sGrowthSpecies[i].species;
        u32 group = sGrowthSpecies[i].group;
        struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][0];
        bool32 checkLevel = !(checkedGroups & (1u << group));
        if (checkLevel)
            CreateMon(mon, species, 1, 0, OTID_STRUCT_PLAYER_ID);
        for (u32 level = 1; level <= MAX_LEVEL; level++)
        {
            u32 threshold = sGrowthCurves[group][level - 1];
            u32 actual = GetSpeciesExperienceAtLevel(species, level);
            if (actual != threshold)
            {
                gAwardState[1] = species;
                gAwardState[2] = level;
                gAwardState[3] = actual;
                return FALSE;
            }
            gGrowthChecks++;
            if (checkLevel)
            {
                for (u32 below = 0; below <= (level > 1); below++)
                {
                    u32 exp = threshold - below;
                    SetMonData(mon, MON_DATA_EXP, &exp);
                    if (GetLevelFromMonExp(mon) != level - below || GetLevelFromBoxMonExp(&mon->box) != level - below)
                    {
                        gAwardState[1] = species;
                        gAwardState[2] = level;
                        gAwardState[3] = exp;
                        return FALSE;
                    }
                    gGrowthBounds++;
                }
            }
        }
        checkedGroups |= 1u << group;
    }
    return TRUE;
}

static void SetOption(u16 flag, bool32 enabled)
{
    if (enabled)
        FlagSet(flag);
    else
        FlagClear(flag);
}

static bool32 CheckEffortConsumers(void)
{
    static const enum Item vitamins[] = {ITEM_HP_UP, ITEM_PROTEIN, ITEM_IRON, ITEM_CARBOS, ITEM_CALCIUM, ITEM_ZINC};
    static const u8 dvs[][2] = {{11, 10}, {10, 11}, {10, 10}};
    static const enum Species normal[] = {SPECIES_HITMONCHAN, SPECIES_HITMONLEE, SPECIES_HITMONLEE};
    static const enum Species noEVs[] = {SPECIES_HITMONLEE, SPECIES_HITMONCHAN, SPECIES_HITMONTOP};
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][0];
    gPartiesCount[B_TRAINER_PLAYER] = 1;
    for (u32 mode = POLISHED_EVS_NO; mode <= POLISHED_EVS_510; mode++)
    {
        SetOption(FLAG_POLISHED_ALL_EVS, mode == POLISHED_EVS_ALL);
        SetOption(FLAG_POLISHED_NO_EV_STATS, mode == POLISHED_EVS_NO);
        for (u32 i = 0; i < NUM_STATS; i++)
        {
            CreateRandomMon(mon, SPECIES_BULBASAUR, 50);
            u8 ev = 85;
            for (u32 stat = 0; stat < NUM_STATS; stat++)
                SetMonData(mon, MON_DATA_HP_EV + stat, &ev);
            bool32 refused = PokemonUseItemEffects(mon, vitamins[i], 0, 0, FALSE);
            if (refused != (mode == POLISHED_EVS_510)
                || GetMonData(mon, MON_DATA_HP_EV + i) != (mode == POLISHED_EVS_510 ? 85u : 95u))
                return FALSE;
            gEVConsumers[0]++;
        }
        for (u32 i = 0; i < ARRAY_COUNT(dvs); i++)
        {
            CreateMon(mon, SPECIES_TYROGUE, 20, 0, OTID_STRUCT_PLAYER_ID);
            u8 atk = 2 * dvs[i][0], def = 2 * dvs[i][1], ev = 252;
            SetMonData(mon, MON_DATA_ATK_IV, &atk);
            SetMonData(mon, MON_DATA_DEF_IV, &def);
            SetMonData(mon, i == 0 ? MON_DATA_DEF_EV : MON_DATA_ATK_EV, &ev);
            CalculateMonStats(mon);
            enum Species target = PolishedFindEvolution(mon, EVO_MODE_NORMAL, ITEM_NONE, 12, POLISHED_LANDMARK_NONE, 0);
            if (target != (mode == POLISHED_EVS_NO ? noEVs[i] : normal[i]))
                return FALSE;
            gEVConsumers[1]++;
        }
        for (u32 i = 0; i < 432; i++)
        {
            u16 id = 0x8000 + i; // The source rental set range in saved challenges.
            const struct PolishedTowerSet *set = PolishedGetRentalSet(id);
            if (!set || !PolishedCreateRentalMon(mon, id))
                return FALSE;
            for (u32 stat = 0; stat < NUM_STATS; stat++)
            {
                u32 expected = mode == POLISHED_EVS_510 ? 84 : 252;
                if (stat == STAT_SPEED && !((set->iv >> 15) & 31))
                    expected = 0;
                if (GetMonData(mon, MON_DATA_HP_EV + stat) != expected)
                    return FALSE;
            }
            gEVConsumers[2]++;
        }
    }
    return TRUE;
}

static void CheckEffort(const struct EffortCase *c)
{
    struct Pokemon *reserve = &gParties[B_TRAINER_PLAYER][1];
    CreateMon(reserve, SPECIES_BULBASAUR, MAX_LEVEL, 0, OTID_STRUCT_PLAYER_ID);
    enum Item shared = ITEM_EXP_SHARE;
    SetMonData(reserve, MON_DATA_HELD_ITEM, &shared);
    SetMonData(reserve, MON_DATA_POKERUS, &c->pokerus);
    gBattleMons[B_BATTLER_0].item = c->item;
    SetOption(FLAG_POLISHED_ALL_EVS, c->mode == POLISHED_EVS_ALL);
    SetOption(FLAG_POLISHED_NO_EV_STATS, c->mode == POLISHED_EVS_NO);
    CalculateMonStats(reserve);
    u16 baseline[NUM_STATS];
    for (u32 i = 0; i < NUM_STATS; i++)
    {
        baseline[i] = GetMonData(reserve, MON_DATA_MAX_HP + i);
        SetMonData(reserve, MON_DATA_HP_EV + i, &c->before[i]);
    }
    PolishedGainBattleEVs(reserve, c->defeated);
    CalculateMonStats(reserve);
    for (u32 i = 0; i < NUM_STATS; i++)
    {
        u32 stored = GetMonData(reserve, MON_DATA_HP_EV + i);
        u32 bonus = GetMonData(reserve, MON_DATA_MAX_HP + i) - baseline[i];
        if (stored != c->after[i] || bonus != c->bonus[i])
        {
            gAwardState[0] = 5;
            gAwardState[1] = i;
            gAwardState[2] = stored;
            gAwardState[3] = bonus;
            return;
        }
    }
}

static void CheckImportedParty(u32 index)
{
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][0];
    SetOption(FLAG_POLISHED_ALL_EVS, sImportedParties[index].mode == POLISHED_EVS_ALL);
    SetOption(FLAG_POLISHED_NO_EV_STATS, sImportedParties[index].mode == POLISHED_EVS_NO);
    CreateMon(mon, SPECIES_BULBASAUR, MAX_LEVEL, 0, OTID_STRUCT_PLAYER_ID);
    gPartiesCount[B_TRAINER_PLAYER] = 1;
    for (u32 i = 0; i < NUM_STATS; i++)
        SetMonData(mon, MON_DATA_HP_EV + i, &sImportedParties[index].before[i]);
    CalculateMonStats(mon);
    u16 hp = sImportedParties[index].hp;
    SetMonData(mon, MON_DATA_HP, &hp);
    SavePlayerParty();
    ZeroPlayerPartyMons();
    LoadPlayerParty();
    for (u32 i = 0; i <= NUM_STATS; i++)
    {
        u32 actual = i < NUM_STATS ? GetMonData(mon, MON_DATA_HP_EV + i) : GetMonData(mon, MON_DATA_HP);
        u32 expected = i < NUM_STATS ? sImportedParties[index].after[i] : sImportedParties[index].remainingHP;
        if (actual != expected)
        {
            gAwardState[0] = 6;
            gAwardState[1] = i;
            gAwardState[2] = actual;
            gAwardState[3] = expected;
            return;
        }
    }
}

static void CheckAward(const struct AwardCase *c)
{
    struct Pokemon *party = gParties[B_TRAINER_PLAYER];
    // Create the recipient afresh so each recorded award starts at zero EVs.
    CreateMon(&party[0], SPECIES_BULBASAUR, c->recipient, 0, OTID_STRUCT_PRESET(c->traded));
    for (u32 slot = 0; slot < PARTY_SIZE; slot++)
    {
        u16 hp = !(c->fainted & (1u << slot));
        enum Item item = c->shares & (1u << slot) ? ITEM_EXP_SHARE : ITEM_NONE;
        if (slot == 0 && c->lucky)
            item = ITEM_LUCKY_EGG;
        SetMonData(&party[slot], MON_DATA_HELD_ITEM, &item);
        SetMonData(&party[slot], MON_DATA_HP, &hp);
    }
    CreateMon(&gParties[B_TRAINER_OPPONENT_A][0], c->species, c->defeated, 0, OTID_STRUCT_PLAYER_ID);
    gBattleMons[B_BATTLER_0].item = GetMonData(party, MON_DATA_HELD_ITEM);
    gBattleMons[B_BATTLER_1].level = c->defeated;
    gBattleTypeFlags = c->trainer ? BATTLE_TYPE_TRAINER : 0;
    gSentPokesToOpponent[0] = c->sent;
    SetOption(FLAG_POLISHED_SCALED_EXP, c->mode == 1);
    SetOption(FLAG_POLISHED_NO_EXP, c->mode == 2);
    SetOption(FLAG_POLISHED_TRADED_AS_OT, c->tradedAsOT);

    // Execute the same opcode used after a knockout and a catch. Stop at the
    // first recipient's message/skip, the same observation point as the GBC.
    static const u8 script[] = {B_SCR_OP_GETEXP, BS_OPPONENT1};
    gBattlescriptCurrInstr = script;
    gBattleScripting.getexpState = 0;
    gBattleControllerExecFlags = 0;
    gBattleStruct->battlerExpReward = 0;
    gBattleScriptingCommandsTable[B_SCR_OP_GETEXP]();
    gBattleScriptingCommandsTable[B_SCR_OP_GETEXP]();
    if (gBattleScripting.getexpState == 2 && gBattleStruct->expGetterMonId == 0)
        gBattleScriptingCommandsTable[B_SCR_OP_GETEXP]();

    u32 exp = gBattleStruct->battlerExpReward;
    u32 boost = exp && ((u32)gBattleTextBuff2[2] | (u32)gBattleTextBuff2[3] << 8) == STRINGID_ABOOSTED;
    u32 evs = 0;
    for (u32 i = 0; i < NUM_STATS; i++)
        evs |= GetMonData(party, MON_DATA_HP_EV + i) << (2 * i);
    if (exp != c->exp || boost != c->boost || evs != c->evs)
    {
        gAwardState[0] = 2;
        gAwardState[1] = exp;
        gAwardState[2] = boost;
        gAwardState[3] = evs;
    }
}

void CB2_MoveMachineAudit(void)
{
    if (gAwardState[0] >= 2)
        return;
    if (!gAwardState[0])
    {
        SetSaveBlocksPointers(0);
        ResetMenuAndMonGlobals();
        Save_ResetSaveCounters();
        Sav2_ClearSetDefault();
        MoveSaveBlocks_ResetHeap();
        NewGameInitData();
        memset(gSaveBlock2Ptr->playerTrainerId, 0, TRAINER_ID_LENGTH);
        if (!CheckGrowth())
        {
            gAwardState[0] = 4;
            return;
        }
        if (!CheckEffortConsumers())
        {
            gAwardState[0] = 7;
            return;
        }
        AllocateBattleResources();
        gBattlersCount = 2;
        gBattlerPositions[0] = B_POSITION_PLAYER_LEFT;
        gBattlerPositions[1] = B_POSITION_OPPONENT_LEFT;
        gMain.inBattle = TRUE;
        for (u32 i = 1; i < PARTY_SIZE; i++)
            CreateRandomMon(&gParties[B_TRAINER_PLAYER][i], SPECIES_BULBASAUR, 50);
        gPartiesCount[B_TRAINER_PLAYER] = PARTY_SIZE;
        gPartiesCount[B_TRAINER_OPPONENT_A] = 1;
        gAwardState[0] = 1;
    }
    if (gAwardIndex < ARRAY_COUNT(sCases))
    {
        CheckAward(&sCases[gAwardIndex]);
        if (gAwardState[0] == 1)
            gAwardIndex++;
    }
    else if (gEffortIndex < ARRAY_COUNT(sEffortCases))
    {
        CheckEffort(&sEffortCases[gEffortIndex]);
        if (gAwardState[0] == 1)
            gEffortIndex++;
    }
    else
    {
        CheckImportedParty(gImportIndex);
        if (gAwardState[0] == 1 && ++gImportIndex == ARRAY_COUNT(sImportedParties))
            gAwardState[0] = 3;
    }
}
