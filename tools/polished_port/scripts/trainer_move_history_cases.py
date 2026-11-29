"""Check the two move announcements from a successful Sleep Talk in a trainer single."""
import struct

from test_johto_demo_emulator import A, START, Game
from test_new_bark_battle_emulator import choose_cell, controller

# Each attack occupies slot two. Fly and Solar Beam occupy the other slots and are
# excluded by the release's SleepTalkExcepts table, so the called move is deterministic.
CALLED_MOVES = (
    'TACKLE', 'SCRATCH', 'QUICK_ATTACK', 'BODY_SLAM', 'STRENGTH', 'PAY_DAY',
    'FIRE_PUNCH', 'EMBER', 'FLAMETHROWER', 'ICE_PUNCH', 'ICE_BEAM', 'THUNDERPUNCH',
    'SPARK', 'THUNDERBOLT', 'WATER_GUN', 'SURF', 'WATERFALL', 'VINE_WHIP',
    'GIGA_DRAIN', 'RAZOR_LEAF', 'CONFUSION', 'PSYBEAM', 'PSYCHIC', 'BITE',
    'ASTONISH', 'AERIAL_ACE', 'MUD_SLAP',
)


def replay_history(driver, elf, directory, output):
    observed = []
    for index, move in enumerate(CALLED_MOVES, 1):
        game = Game(driver, elf, elf, output, directory)
        try:
            game.frames(160)
            sleep_talk = game.u32(game.sym['gSmartLayout'] + 9 * 4)
            called = int.from_bytes(game.read(game.sym['gHistoryCalledMoves'] + 2 * (index - 1), 2), 'little')
            history = game.sym['gPolishedPlayerUsedMoves']
            game.press(START)
            game.press((index & ~START) | (512 if index & START else 0))
            for menu, cursor in (('HandleInputChooseAction', 'gActionSelectionCursor'),
                                 ('HandleInputChooseMove', 'gMoveSelectionCursor')):
                for _ in range(500):
                    if controller(game, menu):
                        break
                    game.press(A, 6)
                else:
                    raise AssertionError((move, menu))
                assert game.read(history, 8) == bytes(8), move
                choose_cell(game, cursor, 0)
            saw_caller = False
            for _ in range(500):
                known = struct.unpack('<4H', game.read(history, 8))
                if known == (sleep_talk, called, 0, 0):
                    break
                assert known in ((0, 0, 0, 0), (sleep_talk, 0, 0, 0)), (move, known)
                saw_caller |= known[0] == sleep_talk
                game.press(A, 6)
            else:
                raise AssertionError((move, 'missing called move', known))
            assert saw_caller, (move, 'caller was never revealed separately')
            observed.append(move)
        finally:
            game.close()
    return observed
