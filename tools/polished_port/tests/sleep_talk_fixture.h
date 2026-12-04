#ifndef GUARD_SLEEP_TALK_FIXTURE_H
#define GUARD_SLEEP_TALK_FIXTURE_H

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

#endif
