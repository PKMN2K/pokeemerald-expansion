#ifndef GUARD_TEST_TRI_ATTACK_H
#define GUARD_TEST_TRI_ATTACK_H

// RNG_RANDOM_FROM_LIST takes a zero-based slot. The source jump table and
// Expansion's effect list use different orders in ordinary singles.
enum
{
    TRI_PARALYSIS_INDEX = B_POLISHED_MOVE_BALANCE ? 0 : 1,
    TRI_FREEZE_INDEX = B_POLISHED_MOVE_BALANCE ? 1 : 2,
    TRI_BURN_INDEX = B_POLISHED_MOVE_BALANCE ? 2 : 0,
};

#endif
