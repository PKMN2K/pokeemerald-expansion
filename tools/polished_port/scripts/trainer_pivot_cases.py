"""Observe trainer move knowledge as both sides use Baton Pass in a trainer single."""
import json
import struct

from build_pokemon_learnsets import MOVE_IDENTITIES
from test_johto_demo_emulator import A, RIGHT, START, Game
from test_new_bark_battle_emulator import controller, task_active
from trainer_transform_cases import battle_message, select_next_move, wait_for_reveal

SELECT, L_BUTTON = 4, 512


def move_pairs():
    records = json.loads(MOVE_IDENTITIES.read_text())['records'][1:49]
    assert [r['source_id'] for r in records] == list(range(1, 49))
    return list(zip(records[::2], records[1::2]))


def fixture(pairs):
    return '\n'.join('    {MOVE_SPLASH, %s, %s, MOVE_BATON_PASS},' % (a['target_move'], b['target_move'])
                     for a, b in pairs)


def finish_trainer_pass(game, history, copied, names):
    saw_pass = False
    for _ in range(800):
        assert game.read(history, 8) == copied, (names, 'trainer pivot lost player history')
        saw_pass |= 'used Baton Pass!' in battle_message(game)
        if controller(game, 'HandleInputChooseAction'):
            assert saw_pass, (names, 'trainer did not announce Baton Pass')
            assert struct.unpack('<2H', game.read(game.sym['gBattlerPartyIndexes'], 4)) == (0, 1), (names, 'trainer pivot')
            return
        game.press(A, 6)
    raise AssertionError((names, 'no action after trainer pivot'))


def choose_player_reserve(game, history, copied, slot_offset, names):
    chose_reserve = False
    for _ in range(1000):
        if task_active(game, 'Task_HandleChooseMonInput'):
            assert game.read(history, 8) == copied, (names, 'history cleared before party choice')
            if game.read(game.sym['gPartyMenu'] + slot_offset, 1)[0] == 1:
                game.press(A, 12)
                chose_reserve = True
            else:
                game.press(RIGHT, 12)
        elif controller(game, 'HandleInputChooseAction'):
            assert chose_reserve, (names, 'player reserve was never selected')
            assert struct.unpack('<2H', game.read(game.sym['gBattlerPartyIndexes'], 4)) == (1, 1), (names, 'player pivot')
            assert game.read(history, 8) == bytes(8), (names, 'incoming player kept old history')
            return
        else:
            game.press(A, 6)
    raise AssertionError((names, 'no action after player pivot'))


def replay(driver, elf, directory, output, pairs):
    game = Game(driver, elf, elf, output, directory)
    try:
        game.frames(160)
        game.press(START | SELECT)
        game.snapshot('pivot-selection')
        history = game.sym['gPolishedPlayerUsedMoves']
        indexes = game.sym['gBattlerPartyIndexes']
        slot_offset, growl = struct.unpack('<2I', game.read(game.sym['gPivotLayout'], 8))
        observed = []
        for index, pair in enumerate(pairs):
            names = [r['source_move'] for r in pair]
            game.restore('pivot-selection')
            case = index + 1
            game.press((case & ~START) | (L_BUTTON if case & START else 0), 1)
            copied = game.read(game.sym['gPivotSets'] + index * 8, 8)
            for _ in range(600):
                if controller(game, 'HandleInputChooseAction'):
                    break
                game.press(A, 6)
            else:
                raise AssertionError((names, 'opening action menu'))
            assert game.read(indexes, 4) == bytes(4) and game.read(history, 8) == copied, (names, 'Imposter reveal')
            select_next_move(game, 0)  # Ditto uses the copied Splash while Smeargle passes.
            finish_trainer_pass(game, history, copied, names)
            select_next_move(game, 3)  # Ditto now uses the copied Baton Pass.
            choose_player_reserve(game, history, copied, slot_offset, names)
            select_next_move(game, 0)
            wait_for_reveal(game, history, (0, 0, 0, 0), (growl, 0, 0, 0))
            observed.extend(names)
        return observed
    finally:
        game.close()
