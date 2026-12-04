// The holder has spent its Pack. Pause at the production reserve selector so
// both cartridges can replay the same decision for each candidate move.
EWRAM_DATA volatile u32 gEntryPackReady = 0;
EWRAM_DATA volatile enum Species gEntryPackBase = SPECIES_NONE;

enum Species __real_PolishedEntryPackReserveBase(enum BattlerId holder);
enum Species __wrap_PolishedEntryPackReserveBase(enum BattlerId holder)
{
    enum Species base = __real_PolishedEntryPackReserveBase(holder);
    gEntryPackBase = base;
    gEntryPackReady = TRUE;
    while (REG_KEYINPUT & R_BUTTON)
        VBlankIntrWait();
    u32 sourceId = (~REG_KEYINPUT) & 0xff;
    if (sourceId)
    {
        u32 index = sourceId - 1;
        enum Move move = gPivotSets[index / 2][1 + index % 2];
        struct Pokemon *reserve = &GetBattlerParty(holder)[2];
        // The called-move fixture gives both reserves a fixed ten PP. All
        // other setups initialize the reserve with its move's ordinary PP.
        if (sIndexedCases == CASES_SKILL_SWAP_PACK && sSkillSwapPacks[sSkillSwapCase - 1].caller != MOVE_SKILL_SWAP)
            SetMonData(reserve, MON_DATA_MOVE1, &move);
        else
            SetMonMoveSlot(reserve, move, 0);
    }
    gEntryPackReady = FALSE;
    return base;
}
