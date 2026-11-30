"""Observe which moves a trainer learns when either side transforms in a Johto single."""
import json
import struct

from build_pokemon_learnsets import MOVE_IDENTITIES
from test_johto_demo_emulator import A, START, Game
from test_new_bark_battle_emulator import choose_cell, controller
from test_shift_switch_emulator import ENGLISH
from trainer_move_history_cases import CALLED_MOVES


MODES = ('player_transform', 'player_imposter', 'enemy_imposter')


def move_sets():
    records = json.loads(MOVE_IDENTITIES.read_text())['records'][1:97]
    assert [row['source_id'] for row in records] == list(range(1, 97))
    return [records[i:i + 4] for i in range(0, len(records), 4)]


def fixture(groups):
    return '\n'.join('    {' + ', '.join(row['target_move'] for row in group) + '},' for group in groups)


def check_announcements(game, history, copied):
    game.snapshot('opposing-imposter-menu')
    for slot, move in enumerate(struct.unpack('<4H', copied)):
        if not move:
            continue
        game.restore('opposing-imposter-menu')
        assert game.read(history, 8) == bytes(8)
        choose_cell(game, 'gMoveSelectionCursor', slot)
        for _ in range(500):
            known = game.read(history, 8)
            if known != bytes(8):
                assert known == struct.pack('<4H', move, 0, 0, 0), (slot, move, known)
                break
            assert not controller(game, 'HandleInputChooseAction'), (slot, move, 'turn ended without a reveal')
            game.press(A, 6)
        else:
            raise AssertionError((slot, move, 'move was never announced'))


def replay(driver, elf, directory, output, groups):
    game = Game(driver, elf, elf, output, directory)
    try:
        game.frames(160)
        game.press(START)
        game.snapshot('transform-selection')
        mon_size, move_offset, transform = struct.unpack('<3I', game.read(game.sym['gTransformLayout'], 12))
        ditto_moves = struct.pack('<4H', transform, 0, 0, 0)
        history = game.sym['gPolishedPlayerUsedMoves']
        result = {mode: {'moves': [], 'blocked_by_armor': False} for mode in MODES}
        result['enemy_imposter']['announced_moves'] = []
        for group in range(len(groups) + 1):
            armored = group == len(groups)
            copied = game.read(game.sym['gTransformSets'] + group * 8, 8)
            names = [] if armored else [r['source_move'] for r in groups[group]]
            for mode_index, mode in enumerate(MODES):
                manual = mode == 'player_transform'
                enemy = mode == 'enemy_imposter'
                game.restore('transform-selection')
                index = len(CALLED_MOVES) + group * len(MODES) + mode_index + 1
                game.press((index & ~START) | (512 if index & START else 0), 1)
                moves = game.sym['gBattleMons'] + enemy * mon_size + move_offset
                old_history = ditto_moves if manual else bytes(8)
                saw_transform_message = False
                selected = False
                for _ in range(1500):
                    known = game.read(history, 8)
                    if game.read(game.sym['sPolishedTransformEntryPending'], 1) == b'\x01':
                        assert not armored and game.read(moves, 8) == copied, (mode, names, 'copied slots')
                        assert known == old_history, (mode, names, 'premature move reveal', known)
                        raw = game.read(game.sym['gDisplayedStringBattle'], 128).split(b'\xff', 1)[0]
                        saw_transform_message |= 'transformed' in ''.join(ENGLISH.get(b, ' ') for b in raw)
                    if controller(game, 'HandleInputChooseAction'):
                        if manual and not selected:
                            assert known == bytes(8), (mode, names, 'revealed before selecting Transform')
                            game.press(A, 6)
                            continue
                        assert saw_transform_message == (not armored), (mode, names, 'transform message timing')
                        assert game.read(moves, 8) == (ditto_moves if armored else copied), (mode, names, 'moves')
                        expected = old_history if armored or enemy else copied
                        assert known == expected, (mode, names, 'revealed moves')
                        if not enemy:
                            break
                        game.press(A, 6)
                        continue
                    if controller(game, 'HandleInputChooseMove') and not selected:
                        if enemy:
                            check_announcements(game, history, copied)
                            result[mode]['announced_moves'].extend(names)
                            break
                        game.press(A, 1)  # Select slot one through the real move menu.
                        selected = True
                        continue
                    game.press(A, 6)
                else:
                    raise AssertionError((mode, names, 'battle did not reach the expected move history'))
                if armored:
                    result[mode]['blocked_by_armor'] = True
                else:
                    result[mode]['moves'].extend(names)
        return result
    finally:
        game.close()
