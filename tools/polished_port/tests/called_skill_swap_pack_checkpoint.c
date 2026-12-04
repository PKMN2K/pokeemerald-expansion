// Linked only in the called Skill Swap probe. The trainer has already spent its
// Pack here. Fork the real decision with a different first living reserve move,
// as the GBC recorder does at GetSwitchScores.
EWRAM_DATA volatile u32 gCalledPackReady = 0;
EWRAM_DATA volatile enum Species gCalledPackBase = SPECIES_NONE;

enum Species __real_PolishedEntryPackReserveBase(enum BattlerId holder);
enum Species __wrap_PolishedEntryPackReserveBase(enum BattlerId holder)
{
    enum Species base = __real_PolishedEntryPackReserveBase(holder);
    gCalledPackBase = base;
    gCalledPackReady = TRUE;
    while (REG_KEYINPUT & R_BUTTON)
        VBlankIntrWait();
    u32 sourceId = (~REG_KEYINPUT) & 0xff;
    if (sourceId)
    {
        u32 index = sourceId - 1;
        enum Move move = gPivotSets[index / 2][1 + index % 2];
        SetMonData(&GetBattlerParty(holder)[2], MON_DATA_MOVE1, &move);
    }
    gCalledPackReady = FALSE;
    return base;
}

// Choose a reproducible stream at the same draw as the GBC recorder. Run the
// production rejection loop and move mapping, including the user's known moves.
u32 RandomUniformExcept(enum RandomTag tag, u32 lo, u32 hi, bool32 (*reject)(u32))
{
    if (tag == RNG_METRONOME)
        SeedRng(/* METRONOME SEED */);
    return RandomUniformExceptDefault(tag, lo, hi, reject);
}
