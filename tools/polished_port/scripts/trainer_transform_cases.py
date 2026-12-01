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
    records = json.loads(MOVE_IDENTITIES.read_text())['records'][1:241]
    assert [row['source_id'] for row in records] == list(range(1, 241))
    return [records[i:i + 4] for i in range(0, len(records), 4)]


def fixture(groups):
    return '\n'.join('    {' + ', '.join(row['target_move'] for row in group) + '},' for group in groups)


def battle_message(game):
    raw = game.read(game.sym['gDisplayedStringBattle'], 128).split(b'\xff', 1)[0]
    return ''.join(ENGLISH.get(b, ' ') for b in raw)


def check_metronome_call(game, history, move, moves):
    for _ in range(500):
        first, called, third, fourth = struct.unpack('<4H', game.read(history, 8))
        assert (first, third, fourth) == (move, 0, 0), ('Metronome history', first, called, third, fourth)
        if called:
            current = int.from_bytes(game.read(game.sym['gCurrentMove'], 2), 'little')
            assert called not in moves and called == current, ('Metronome called move', called, current, moves)
            return
        assert not controller(game, 'HandleInputChooseAction'), 'Metronome ended before the called move was revealed'
        game.press(A, 6)
    raise AssertionError('Metronome did not reveal its called move')


def finish_announced_turn(game, history, expected, *, expect_failure=False):
    saw_failure = False
    for _ in range(500):
        known = struct.unpack('<4H', game.read(history, 8))
        assert known == expected, ('move history changed after announcement', expected, known)
        if expect_failure:
            saw_failure |= 'But it failed!' in battle_message(game)
        if controller(game, 'HandleInputChooseAction'):
            assert not expect_failure or saw_failure, ('missing move failure message', expected)
            return
        game.press(A, 6)
    raise AssertionError(('move did not return to the action menu', expected))


def wait_for_reveal(game, history, previous, expected):
    for _ in range(500):
        known = struct.unpack('<4H', game.read(history, 8))
        if known == expected:
            return
        assert known == previous, ('unexpected move reveal', expected, known)
        assert not controller(game, 'HandleInputChooseAction'), ('turn ended without a reveal', expected)
        game.press(A, 6)
    raise AssertionError(('move was never announced', expected))


def select_next_move(game, slot):
    choose_cell(game, 'gActionSelectionCursor', 0)
    for _ in range(500):
        if controller(game, 'HandleInputChooseMove'):
            choose_cell(game, 'gMoveSelectionCursor', slot)
            return
        game.frames(1)
    raise AssertionError(('next turn did not reach the move menu', slot))


def check_sleep_talk_history(game, history, moves, sleep_slot, bell_slot):
    first = (moves[sleep_slot], 0, 0, 0)
    both = (moves[sleep_slot], moves[bell_slot], 0, 0)
    finish_announced_turn(game, history, first, expect_failure=True)
    select_next_move(game, bell_slot)
    wait_for_reveal(game, history, first, both)
    finish_announced_turn(game, history, both)
    select_next_move(game, sleep_slot)
    finish_announced_turn(game, history, both, expect_failure=True)


def check_conversion_choice(game, history, move, slot, player_types, fighting):
    assert fighting not in game.read(player_types, 2), 'Conversion must start with a different type'
    selected = False
    for _ in range(500):
        known = struct.unpack('<4H', game.read(history, 8))
        assert known == (move, 0, 0, 0), ('Conversion type choice revealed another move', known)
        if controller(game, 'HandleInputChooseAction'):
            assert selected, 'Conversion skipped the type choice'
            assert game.read(player_types, 2) == bytes([fighting, fighting]), 'Bulk Up did not supply the Fighting type'
            return
        if not selected and controller(game, 'HandleInputChooseMove'):
            choose_cell(game, 'gMoveSelectionCursor', slot)
            selected = True
        else:
            game.press(A, 6)
    raise AssertionError('Conversion did not return to the action menu')


def check_announcements(game, history, copied, names, player_types, fighting):
    followups = []
    game.snapshot('opposing-imposter-menu')
    moves = struct.unpack('<4H', copied)
    for slot, move in enumerate(moves):
        if not move:
            continue
        game.restore('opposing-imposter-menu')
        assert game.read(history, 8) == bytes(8)
        choose_cell(game, 'gMoveSelectionCursor', slot)
        wait_for_reveal(game, history, (0, 0, 0, 0), (move, 0, 0, 0))
        if names and names[slot] == 'METRONOME':
            check_metronome_call(game, history, move, moves)
            followups.append('METRONOME')
        elif names and names[slot] == 'TRANSFORM':
            finish_announced_turn(game, history, (move, 0, 0, 0), expect_failure=True)
            followups.append('TRANSFORM')
        elif names and names[slot] == 'CONVERSION':
            check_conversion_choice(game, history, move, names.index('BULK_UP'), player_types, fighting)
            followups.append('CONVERSION')
        elif names and names[slot] == 'SLEEP_TALK':
            check_sleep_talk_history(game, history, moves, slot, names.index('HEAL_BELL'))
            followups.append('SLEEP_TALK')
    return followups


def replay(driver, elf, directory, output, groups):
    game = Game(driver, elf, elf, output, directory)
    try:
        game.frames(160)
        game.press(START)
        game.snapshot('transform-selection')
        layout = game.read(game.sym['gTransformLayout'], 20)
        mon_size, move_offset, transform, type_offset, fighting = struct.unpack('<5I', layout)
        player_types = game.sym['gBattleMons'] + type_offset
        ditto_moves = struct.pack('<4H', transform, 0, 0, 0)
        history = game.sym['gPolishedPlayerUsedMoves']
        result = {mode: {'moves': [], 'blocked_by_armor': False} for mode in MODES}
        result['enemy_imposter']['announced_moves'] = []
        result['enemy_imposter']['followups'] = []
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
                        saw_transform_message |= 'transformed' in battle_message(game)
                    # The trainer can answer Transform with Explosion and end the battle before another menu.
                    battle_ended = manual and selected and game.read(game.sym['gBattleOutcome'], 1)[0] in (1, 2, 3)
                    if controller(game, 'HandleInputChooseAction') or battle_ended:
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
                            followups = check_announcements(game, history, copied, names, player_types, fighting)
                            result[mode]['followups'].extend(followups)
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
