#include "global.h"
#include "move.h"
#include "polished_moves.h"
#include "random.h"

#include "data/polished_move_pp.h"

bool32 TryPolishedSleepTalk(const enum Move *moves, enum Move disabled, struct PolishedSleepTalkChoice *choice)
{
    u32 eligible[MAX_MON_MOVES];
    u32 count = 0, known = 0;
    if (moves[0] != MOVE_SLEEP_TALK && moves[1] != MOVE_SLEEP_TALK
     && moves[2] != MOVE_SLEEP_TALK && moves[3] != MOVE_SLEEP_TALK)
        return FALSE;

    for (; known < MAX_MON_MOVES && moves[known] != MOVE_NONE; known++)
    {
        enum Move move = moves[known];
        if ((u32)move >= MOVES_COUNT || !gPolishedMovePP[move])
            return FALSE;
        if (move != disabled && (move == MOVE_STRUGGLE
         || (!IsMoveSleepTalkBanned(move) && !gBattleMoveEffects[GetMoveEffect(move)].twoTurnEffect)))
            eligible[count++] = known;
    }

    if (moves[3] != MOVE_NONE && known < MAX_MON_MOVES)
        return FALSE;

    choice->slot = MAX_MON_MOVES;
    choice->onlyCallsItself = FALSE;
    if (count)
    {
        // The release stops shifting flags at the first empty slot, then
        // reads them from slot four backwards, even on a short list.
        u32 shift = MAX_MON_MOVES - known;
        u32 rank = PolishedRandomRange(count);
        choice->slot = eligible[count - 1 - rank] + shift;
        choice->onlyCallsItself = shift != 0;
        for (u32 i = 0; choice->onlyCallsItself && i < count; i++)
            if (moves[eligible[i] + shift] != MOVE_SLEEP_TALK)
                choice->onlyCallsItself = FALSE;
    }
    return TRUE;
}

bool32 TryPolishedSleepTalkShort(const enum Move *moves, enum Move disabled, struct PolishedSleepTalkChoice *choice)
{
    return moves[3] == MOVE_NONE && TryPolishedSleepTalk(moves, disabled, choice);
}

bool32 TryPolishedSleepTalkPair(const enum Move *moves, enum Move disabled, u32 *slot)
{
    struct PolishedSleepTalkChoice choice;
    if (moves[2] != MOVE_NONE || !TryPolishedSleepTalkShort(moves, disabled, &choice))
        return FALSE;
    *slot = choice.slot;
    return TRUE;
}
