#include "global.h"
#include "random.h"
#include "constants/polished_protect_chain.h"
#if MODERN
#include <alloca.h>
#endif

// IWRAM common
COMMON_DATA rng_value_t gRngValue = {0};
COMMON_DATA rng_value_t gRng2Value = {0};


EWRAM_DATA static volatile bool8 sRngLoopUnlocked;

// Streams allow generators seeded the same to have separate outputs.
#define STREAM1 1
#define STREAM2 29

// A variant of SFC32 that lets you change the stream.
// stream can be any odd number.
static inline u32 _SFC32_Next_Stream(struct Sfc32State *state, const u8 stream)
{
    const u32 result = state->a + state->b + state->ctr;
    state->ctr += stream;
    state->a = state->b ^ (state->b >> 9);
    state->b = state->c * 9;
    state->c = result + ((state->c << 21) | (state->c >> 11));
    return result;
}

static void SFC32_Seed(struct Sfc32State *state, u32 seed, u8 stream)
{
    u32 i;
    state->a = state->b = 0;
    state->c = seed;
    state->ctr = stream;
    for (i = 0; i < 16; i++)
    {
        _SFC32_Next_Stream(state, stream);
    }
}

/*This ASM implementation uses some shortcuts and is generally faster on the GBA.
* It's not necessarily faster if inlined, or on other platforms.
* In addition, it's extremely non-portable. */
u32 NAKED Random32(void)
{
    asm(".thumb\n\
    push {r4, r5, r6}\n\
    mov r6, #11\n\
    ldr r5, =gRngValue\n\
    ldmia r5!, {r1, r2, r3, r4}\n\
    @ result = a + b + (d+=STREAM1)\n\
    add r1, r1, r2\n\
    add r0, r1, r4\n\
    add r4, r4, #" STR(STREAM1) "\n\
    @ a = b ^ (b >> 9)\n\
    lsr r1, r2, #9\n\
    eor r1, r1, r2\n\
    @ b = c + (c << 3) [c * 9]\n\
    lsl r2, r3, #3\n\
    add r2, r2, r3\n\
    @ c = rol(c, 21) + result\n\
    ror r3, r3, r6\n\
    add r3, r3, r0\n\
    sub r5, r5, #16\n\
    stmia r5!, {r1, r2, r3, r4}\n\
    pop {r4, r5, r6}\n\
    bx lr\n\
    .ltorg"
    );
}

u32 Random2_32(void)
{
    return _SFC32_Next_Stream(&gRng2Value, STREAM2);
}

void SeedRng(u32 seed)
{
    struct Sfc32State state;
    SFC32_Seed(&state, seed, STREAM1);

    sRngLoopUnlocked = FALSE;
    gRngValue = state;
    sRngLoopUnlocked = TRUE;
}

void SeedRng2(u32 seed)
{
    SFC32_Seed(&gRng2Value, seed, STREAM2);
}

rng_value_t LocalRandomSeed(u32 seed)
{
    rng_value_t result;
    SFC32_Seed(&result, seed, STREAM1);
    return result;
}

static u32 RandomByteModulo(u32 range, u32 limit)
{
    u32 roll;
    do
        roll = Random() & 0xff;
    while (roll >= limit);
    return roll % range;
}

u32 PolishedRandomRange(u32 range)
{
    return RandomByteModulo(range, 256 - (256 % range));
}

__attribute__((weak)) bool32 PolishedForewarnReplace(u32 count)
{
    // BattleRandomRange stops at the last multiple before 8-bit carry.
    // Even ties of two and four reject bytes, starting at 254 and 252.
    return RandomByteModulo(count, 255 - (255 % count)) == 0;
}

__attribute__((weak)) u32 PolishedEffectSporeByte(void)
{
    return Random() & 0xff;
}

__attribute__((weak)) bool32 PolishedProtectChance(u32 priorSuccesses)
{
    // ProtectChance stops at the first nonzero roll. A first use takes no draw.
    for (u32 i = 0; i < priorSuccesses; i++)
        if (PolishedRandomRange(POLISHED_PROTECT_ROLL_RANGE) != 0)
            return FALSE;
    return TRUE;
}

__attribute__((weak)) bool32 PolishedAffectionEndures(u32 level)
{
    // BattleCommand_applydamage rejects 240..255 before reducing modulo 20.
    return PolishedRandomRange(20) < level + 1;
}

__attribute__((weak)) bool32 PolishedFocusBandActivates(void)
{
    // Focus Band compares one unrestricted byte with its item parameter.
    return (Random() & 0xff) < 30;
}

__attribute__((weak)) bool32 PolishedAffectionEvades(void)
{
    return PolishedRandomRange(10) == 0;
}

__attribute__((weak)) bool32 PolishedAffectionCures(void)
{
    // HandleAffectionSelfCure retries 255 before reducing modulo five.
    return PolishedRandomRange(5) == 0;
}

__attribute__((weak)) bool32 PolishedAccuracyChance(u32 accuracy)
{
    // checkhit skips the comparison only when the high bytes are nonzero.
    // Even an accuracy of 100..255 consumes a roll, retrying bytes 200..255.
    return accuracy >= 256 || PolishedRandomRange(100) < accuracy;
}

__attribute__((weak)) bool32 PolishedCriticalChance(u32 numerator)
{
    // BattleCommand_critical retries bytes 240..255, even when affection
    // doubled the stage-two numerator to 24 after the guaranteed-stage check.
    return PolishedRandomRange(24) < numerator;
}

__attribute__((weak)) u32 PolishedMagnitudeByte(void)
{
    return Random() & 0xff;
}

__attribute__((weak)) u32 PolishedBindingTurns(void)
{
    // BattleCommand_traptarget counts the release turn in its duration.
    return 4 + (Random() & 1);
}

__attribute__((weak)) u32 PolishedRandomStat(enum RandomTag tag, u32 eligible)
{
    // SelectRandomStat always samples the same five slots. BattleRandomRange
    // retries 255, then the caller's mask can reject the resulting stat.
    static const enum Stat stats[] = {STAT_ATK, STAT_DEF, STAT_SPEED, STAT_SPATK, STAT_SPDEF};
    u32 stat;
    do
        stat = stats[PolishedRandomRange(ARRAY_COUNT(stats))];
    while (!(eligible & (1u << stat)));
    return stat;
}

__attribute__((weak)) u32 PolishedDamagePercent(void)
{
    // BattleRandomRange adds 16 until the byte overflows, then subtracts
    // 16. Even for a power of two, its cutoff is 240, not 256.
    u32 roll;
    do
        roll = Random() & 0xff;
    while (roll >= 240);
    return 85 + roll % 16;
}

__attribute__((weak)) u32 PolishedMultiHitSlot(bool32 loadedDice)
{
    // BattleCommand_startloop uses a raw low bit for Loaded Dice. Only
    // the ordinary six-slot roll retries bytes 252 through 255.
    if (loadedDice)
        return Random() & 1;
    return PolishedRandomRange(6);
}

__attribute__((weak)) bool32 PolishedHitAbilityChance(enum RandomTag tag)
{
    // RunHitAbilities uses BattleRandomRange(10), rejecting 250 through 255.
    return PolishedRandomRange(10) < 3;
}

__attribute__((weak, alias("PolishedEffectChanceDefault")))
bool32 PolishedEffectChance(enum RandomTag tag, u32 chance);

bool32 PolishedEffectChanceDefault(enum RandomTag tag, u32 chance)
{
    // _CheckEffectChance rolls even at 100% and after Serene Grace doubles it.
    return PolishedRandomRange(100) < chance;
}

__attribute__((weak)) u32 PolishedTriAttackIndex(void)
{
    return PolishedRandomRange(3);
}

__attribute__((weak, alias("PolishedSleepTurnsDefault")))
u32 PolishedSleepTurns(u32 minimum, u32 maximum);

u32 PolishedSleepTurnsDefault(u32 minimum, u32 maximum)
{
    // Both sleep sources use BattleRandomRange(3), then add their own minimum.
    return minimum + PolishedRandomRange(maximum - minimum + 1);
}

void AdvanceRandom(void)
{
    if (sRngLoopUnlocked == TRUE)
        Random32();
}

#define LOOP_RANDOM_START \
    struct Sfc32State *const state = &gRngValue; \
    sRngLoopUnlocked = FALSE;

#define LOOP_RANDOM_END sRngLoopUnlocked = TRUE;

#define LOOP_RANDOM ((u16)(_SFC32_Next(state) >> 16))

#define SHUFFLE_IMPL \
    u32 tmp; \
    LOOP_RANDOM_START; \
    --n; \
    while (n > 1) \
    { \
        int j = (LOOP_RANDOM * (n+1)) >> 16; \
        SWAP(data[n], data[j], tmp); \
        --n; \
    } \
    LOOP_RANDOM_END

void Shuffle8(void *data_, size_t n)
{
    u8 *data = data_;
    SHUFFLE_IMPL;
}

void Shuffle16(void *data_, size_t n)
{
    u16 *data = data_;
    SHUFFLE_IMPL;
}

void Shuffle32(void *data_, size_t n)
{
    u32 *data = data_;
    SHUFFLE_IMPL;
}

void ShuffleN(void *data, size_t n, size_t size)
{
    void *tmp = alloca(size);
    LOOP_RANDOM_START;
    --n;

    while (n > 1)
    {
        int j = (LOOP_RANDOM * (n+1)) >> 16;
        memcpy(tmp, (u8 *)data + n*size, size); // tmp = data[n];
        memcpy((u8 *)data + n*size, (u8 *)data + j*size, size); // data[n] = data[j];
        memcpy((u8 *)data + j*size, tmp, size); // data[j] = tmp;
        --n;
    }

    LOOP_RANDOM_END;
}

__attribute__((weak, alias("RandomUniformDefault")))
u32 RandomUniform(enum RandomTag tag, u32 lo, u32 hi);

__attribute__((weak, alias("PolishedRampageOrConfusionTurnsDefault")))
u32 PolishedRampageOrConfusionTurns(enum RandomTag tag);

u32 PolishedRampageOrConfusionTurnsDefault(enum RandomTag tag)
{
    // BattleCommand_rampage counts future actions. The GBA counter also
    // includes this action. Both fatigue and FinishConfusingTarget use the
    // low two bits of one fresh byte for confusion.
    assertf(tag == RNG_RAMPAGE_TURNS || tag == RNG_CONFUSION_TURNS);
    return 2 + (Random() & (tag == RNG_RAMPAGE_TURNS ? 1 : 3));
}

__attribute__((weak, alias("RandomByteBelowDefault")))
bool32 RandomByteBelow(enum RandomTag tag, u32 threshold);

bool32 RandomByteBelowDefault(enum RandomTag tag, u32 threshold)
{
    return RandomUniformDefault(tag, 0, 255) < threshold;
}

__attribute__((weak, alias("RandomUniformExceptDefault")))
u32 RandomUniformExcept(enum RandomTag, u32 lo, u32 hi, bool32 (*reject)(u32));

__attribute__((weak, alias("RandomWeightedArrayDefault")))
u32 RandomWeightedArray(enum RandomTag tag, u32 sum, u32 n, const u16 *weights);

__attribute__((weak, alias("RandomElementArrayDefault")))
const void *RandomElementArray(enum RandomTag tag, const void *array, size_t size, size_t count);

u32 RandomUniformDefault(enum RandomTag tag, u32 lo, u32 hi)
{
    assertf(lo <= hi);
    return lo + (((hi - lo + 1) * Random()) >> 16);
}

u32 RandomUniformExceptDefault(enum RandomTag tag, u32 lo, u32 hi, bool32 (*reject)(u32))
{
    assertf(lo <= hi);
    LOOP_RANDOM_START;
    while (TRUE)
    {
        // TODO: assertf to abort after too many iterations.
        u32 n = lo + (((hi - lo + 1) * LOOP_RANDOM) >> 16);
        if (!reject(n))
            return n;
    }
    LOOP_RANDOM_END;
}

u32 RandomWeightedArrayDefault(enum RandomTag tag, u32 sum, u32 n, const u16 *weights)
{
    assertf(n > 0);
    assertf(sum <= MAX_u16);
    u32 i, targetSum;
    targetSum = (sum * Random()) >> 16;
    for (i = 0; i < n - 1; i++)
    {
        if (targetSum < weights[i])
            return i;
        targetSum -= weights[i];
    }
    return n - 1;
}

const void *RandomElementArrayDefault(enum RandomTag tag, const void *array, size_t size, size_t count)
{
    assertf(count > 0);
    return (const u8 *)array + size * RandomUniformDefault(tag, 0, count - 1);
}

// Returns a random index according to a list of weights
u8 RandomWeightedIndex(u8 *weights, u8 length)
{
    u32 i;
    u16 randomValue;
    u16 weightSum = 0;
    for (i = 0; i < length; i++)
        weightSum += weights[i];
    randomValue = weightSum > 0 ? Random() % weightSum : 0;
    weightSum = 0;
    for (i = 0; i < length; i++)
    {
        weightSum += weights[i];
        if (randomValue < weightSum)
            return i;
    }
    return 0;
}

// Returns the index instead; don't call with no set bits
u32 RandomBitIndex(enum RandomTag tag, u32 bits)
{
  u8 setIndexes[32];
  u32 n = 0;
  for (u32 i = 0; i < 32; i++)
  {
    if (bits & (1 << i))
      setIndexes[n++] = i;
  }

  if (n == 0)
    return 0; // This is a little awkward, there are no set bits!
  else
    return setIndexes[RandomUniform(tag, 0, n-1)];
}

u32 Crc32B (const u8 *data, u32 size)
{
   s32 i, j;
   u32 byte, crc, mask;

   i = 0;
   crc = 0xFFFFFFFF;
   for (i = 0; i < size; ++i)
   {
        byte = data[i];
        crc = crc ^ byte;
        for (j = 7; j >= 0; --j)
        {
            mask = -(crc & 1);
            crc = (crc >> 1) ^ (0xEDB88320 & mask);
        }
   }
   return ~crc;
}
