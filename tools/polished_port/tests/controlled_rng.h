#ifndef GUARD_POLISHED_CONTROLLED_RNG_H
#define GUARD_POLISHED_CONTROLLED_RNG_H

#include "random.h"

static inline rng_value_t ControlledSeed(u8 first, u8 second)
{
    // The second SFC32 result uses 9 * c. Its inverse modulo 256 is 57.
    // The known seed supplies FF FF 02 for two consecutive rejections.
    if (second == 255)
        return LocalRandomSeed(29903771);
    return (rng_value_t){.a = 0x7a000000 | ((u32)first << 16),
                         .c = (u32)(u8)(57 * second) << 16, .ctr = 1};
}

// Compare the sampler with a shadow stream and advance the original RNG
// by the same number of draws. Call with interrupts suspended.
static inline u8 RecordDrawsUpTo(rng_value_t expected, rng_value_t ambient, volatile u8 *bytes, u8 capacity, volatile u8 *errors)
{
    u8 count = 0;
    while (count < capacity && memcmp(&expected, &gRngValue, sizeof(expected)))
    {
        bytes[count++] = LocalRandom(&expected) & 0xff;
        LocalRandom(&ambient);
    }
    if (!count || memcmp(&expected, &gRngValue, sizeof(expected)))
        (*errors)++;
    gRngValue = ambient;
    return count;
}

static inline u8 RecordDraws(rng_value_t expected, rng_value_t ambient, volatile u8 *bytes, volatile u8 *errors)
{
    return RecordDrawsUpTo(expected, ambient, bytes, 3, errors);
}

#endif
