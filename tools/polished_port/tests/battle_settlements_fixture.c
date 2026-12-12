#include "global.h"
#include "battle.h"
#include "battle_script_commands.h"
#include "battle_setup.h"
#include "constants/battle_script_commands.h"
#include "constants/trainers.h"
#include "event_data.h"
#include "load_save.h"
#include "main.h"
#include "money.h"
#include "new_game.h"
#include "pokemon.h"
#include "polished_mom_bank.h"
#include "polished_friendship.h"
#include "save.h"

struct Account { u32 wallet, bank; bool8 coin, saving; };
struct Loss { u32 badges, lead, egg, wallet; };
static const u16 sTrainers[] = {
/* TRAINERS */
};
static const struct { u16 trainer; bool8 boss; } sBossCases[] = {
/* BOSS CASES */
};
EWRAM_DATA u32 gBossChecks = 0;
EWRAM_DATA u32 gBossFailed = 0;

static void CheckBossFriendship(void)
{
    struct Pokemon *party = gParties[B_TRAINER_PLAYER];
    u32 egg = TRUE, zero = 0, initial = 99;
    CreateRandomMon(&party[1], SPECIES_TOGEPI, 1);
    SetMonData(&party[1], MON_DATA_IS_EGG, &egg);
    CreateRandomMon(&party[2], SPECIES_TOTODILE, 5);
    SetMonData(&party[2], MON_DATA_HP, &zero);
    gPartiesCount[B_TRAINER_PLAYER] = 3;
    gMain.inBattle = TRUE;
    for (u32 i = 0; i < ARRAY_COUNT(sBossCases); i++)
    {
        TRAINER_BATTLE_PARAM.opponentA = sBossCases[i].trainer;
        if (PolishedIsBossTrainer(sBossCases[i].trainer) != sBossCases[i].boss)
        {
            gBossFailed = i + 1;
            return;
        }
        for (u32 slot = 0; slot < 3; slot++)
        {
            SetMonData(&party[slot], MON_DATA_FRIENDSHIP, &initial);
            AdjustFriendship(&party[slot], FRIENDSHIP_EVENT_LEAGUE_BATTLE);
            u32 expected = initial + ((slot == 0 && sBossCases[i].boss) ? 5 : 0);
            if (GetMonData(&party[slot], MON_DATA_FRIENDSHIP) != expected)
            {
                gBossFailed = i + 1;
                return;
            }
            gBossChecks++;
        }
    }
}

static const struct Account sAccounts[] = {
/* ACCOUNTS */
};
static const struct Loss sLosses[] = {
/* LOSSES */
};

enum { CHUNK = /* BATCH */, PRIZES = 17 * ARRAY_COUNT(sTrainers) };
EWRAM_DATA u32 gSettlementChunk = 0;
EWRAM_DATA u32 gSettlementRows[CHUNK][4] = {0};

static void CheckSettlement(u32 index, u32 *observed)
{
    u32 wallet, bank = 0, badges;
    if (index < PRIZES)
    {
        const struct Account *account = &sAccounts[index % ARRAY_COUNT(sAccounts)];
        TRAINER_BATTLE_PARAM.opponentA = sTrainers[index % ARRAY_COUNT(sTrainers)];
        gBattleOutcome = B_OUTCOME_WON;
        gBattleStruct->moneyMultiplier = account->coin ? 2 : 1;
        if (account->saving)
            FlagSet(FLAG_POLISHED_MOM_SAVES_MONEY);
        else
            FlagClear(FLAG_POLISHED_MOM_SAVES_MONEY);
        wallet = account->wallet;
        bank = account->bank;
        badges = index / ARRAY_COUNT(sTrainers);
    }
    else
    {
        const struct Loss *loss = &sLosses[index - PRIZES];
        struct Pokemon *party = gParties[B_TRAINER_PLAYER];
        gBattleOutcome = B_OUTCOME_LOST;
        SetMonData(&party[0], MON_DATA_LEVEL, &loss->lead);
        gPartiesCount[B_TRAINER_PLAYER] = loss->egg ? 2 : 1;
        if (loss->egg)
        {
            u32 isEgg = TRUE;
            CreateRandomMon(&party[1], SPECIES_TOGEPI, loss->egg);
            SetMonData(&party[1], MON_DATA_IS_EGG, &isEgg);
        }
        else
            ZeroMonData(&party[1]);
        badges = loss->badges;
        wallet = loss->wallet;
    }
    VarSet(VAR_POLISHED_EARNED_BADGES, (1u << badges) - 1);
    VarSet(VAR_POLISHED_MOM_BALANCE_HI, bank >> 16);
    VarSet(VAR_POLISHED_MOM_BALANCE_LO, bank & 0xffff);
    SetMoney(&gSaveBlock1Ptr->money, wallet);
    gBattleCommunication[MULTISTRING_CHOOSER] = 0;
    static const u8 script[] = {B_SCR_OP_GETMONEYREWARD};
    gBattlescriptCurrInstr = script;
    gBattleScriptingCommandsTable[B_SCR_OP_GETMONEYREWARD]();
    observed[0] = T1_READ_32(&gBattleTextBuff1[4]);
    observed[1] = GetMoney(&gSaveBlock1Ptr->money);
    observed[2] = PolishedMomBalance();
    observed[3] = gBattleCommunication[MULTISTRING_CHOOSER];
}

void CB2_MoveMachineAudit(void)
{
    if (gSettlementChunk * CHUNK >= PRIZES + ARRAY_COUNT(sLosses)
     || !!(gMain.heldKeys & A_BUTTON) != (gSettlementChunk & 1))
        return;
    if (!gSettlementChunk)
    {
        SetSaveBlocksPointers(0);
        ResetMenuAndMonGlobals();
        Save_ResetSaveCounters();
        Sav2_ClearSetDefault();
        MoveSaveBlocks_ResetHeap();
        NewGameInitData();
        AllocateBattleResources();
        CreateRandomMon(&gParties[B_TRAINER_PLAYER][0], SPECIES_TOTODILE, 5);
        gBattlersCount = 2;
        gBattleTypeFlags = BATTLE_TYPE_TRAINER;
        gBattlerPositions[0] = B_POSITION_PLAYER_LEFT;
        gBattlerPositions[1] = B_POSITION_OPPONENT_LEFT;
        CheckBossFriendship();
        ZeroMonData(&gParties[B_TRAINER_PLAYER][1]);
        ZeroMonData(&gParties[B_TRAINER_PLAYER][2]);
        gPartiesCount[B_TRAINER_PLAYER] = 1;
        gMain.inBattle = FALSE;
    }
    for (u32 i = 0; i < CHUNK; i++)
    {
        u32 index = gSettlementChunk * CHUNK + i;
        if (index >= PRIZES + ARRAY_COUNT(sLosses))
            break;
        CheckSettlement(index, gSettlementRows[i]);
    }
    gSettlementChunk++;
}
