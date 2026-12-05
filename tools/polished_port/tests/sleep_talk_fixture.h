#ifndef GUARD_SLEEP_TALK_FIXTURE_H
#define GUARD_SLEEP_TALK_FIXTURE_H

static inline u32 SleepTestTrialIndex(u16 keys)
{
    return (keys & 7) | (keys & R_BUTTON ? 8 : 0) | (keys & L_BUTTON ? 16 : 0)
          | (keys & DPAD_UP ? 32 : 0) | (keys & DPAD_DOWN ? 64 : 0)
          | (keys & DPAD_RIGHT ? 128 : 0) | (keys & DPAD_LEFT ? 256 : 0);
}

static void SetSleepTalkTestMon(struct Pokemon *mon, enum Species species, u16 hp, enum Move move)
{
    CreateMon(mon, species, 50, 42, OTID_STRUCT_PRESET(0));
    SetMonData(mon, MON_DATA_DYNAMAX_LEVEL, &(u8){BLOCK_AI_DYNAMAX});
    SetMonData(mon, MON_DATA_TERA_TYPE, &(u8){TYPE_MYSTERY});
    SetMonData(mon, MON_DATA_MAX_HP, &(u16){150});
    SetMonData(mon, MON_DATA_HP, &hp);
    SetMonData(mon, MON_DATA_ABILITY_NUM, &(u8){0});
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
        SetMonMoveSlot(mon, i == 0 ? move : MOVE_NONE, i);
}

static inline void StartSleepTalkTestBattle(const enum Move *moves, u32 count, bool32 trainer, bool32 first)
{
    struct Pokemon *player = gParties[B_TRAINER_PLAYER], *foe = gParties[B_TRAINER_OPPONENT_A];
    struct Pokemon *caller = trainer ? foe : player;
    SetSleepTalkTestMon(player, SPECIES_SLOWBRO, 150, MOVE_SPLASH);
    SetMonData(player, MON_DATA_ABILITY_NUM, &(u8){2});
    SetSleepTalkTestMon(foe, SPECIES_STANTLER, 150, MOVE_SPLASH);
    SetMonData(foe, MON_DATA_HELD_ITEM, &(enum Item){ITEM_EJECT_PACK});
    SetSleepTalkTestMon(&foe[1], SPECIES_RATTATA, 0, MOVE_SPLASH);
    SetSleepTalkTestMon(&foe[2], SPECIES_RATTATA, 150, MOVE_TACKLE);
    SetSleepTalkTestMon(&foe[3], SPECIES_POLIWAG, 150, MOVE_BITE);
    bool32 hasStruggle = FALSE;
    for (u32 i = 0; i < count; i++)
    {
        if (moves[i] == MOVE_STRUGGLE)
            hasStruggle = TRUE;
        SetMonMoveSlot(caller, moves[i], i);
        SetMonData(caller, MON_DATA_PP1 + i, &(u8){moves[i] == MOVE_SLEEP_TALK ? 10 : 0});
    }
    if (hasStruggle)
    {
        // The release recalculates the player's stats on entry. Use its
        // resulting Slowbro and the trainer's recorded stats on the GBA.
        SetMonData(player, MON_DATA_HP, &(u16){155});
        SetMonData(player, MON_DATA_MAX_HP, &(u16){155});
        SetMonData(player, MON_DATA_ATK, &(u16){80});
        SetMonData(player, MON_DATA_DEF, &(u16){125});
        SetMonData(foe, MON_DATA_ATK, &(u16){1});
        SetMonData(foe, MON_DATA_DEF, &(u16){240});
    }
    SetMonData(caller, MON_DATA_STATUS, &(u32){3});
    SetMonData(player, MON_DATA_SPEED, &(u16){100});
    SetMonData(foe, MON_DATA_SPEED, &(u16){trainer == first ? 240 : 1});
    gPartiesCount[B_TRAINER_PLAYER] = 1;
    gPartiesCount[B_TRAINER_OPPONENT_A] = 4;
    VarSet(VAR_POLISHED_EARNED_BADGES, 0xffff);
    gSaveBlock2Ptr->optionsTextSpeed = OPTIONS_TEXT_SPEED_FAST;
    gSaveBlock2Ptr->optionsBattleSceneOff = TRUE;
    TRAINER_BATTLE_PARAM.opponentA = TRAINER_POLISHED_JOEY;
    gBattleTypeFlags = BATTLE_TYPE_TRAINER;
    SetMainCallback2(CB2_InitBattle);
}

#endif
