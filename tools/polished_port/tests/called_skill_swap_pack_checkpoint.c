// Choose a reproducible stream at the same draw as the GBC recorder. Run the
// production rejection loop and move mapping, including the user's known moves.
u32 RandomUniformExcept(enum RandomTag tag, u32 lo, u32 hi, bool32 (*reject)(u32))
{
    if (tag == RNG_METRONOME)
        SeedRng(/* METRONOME SEED */);
    return RandomUniformExceptDefault(tag, lo, hi, reject);
}
