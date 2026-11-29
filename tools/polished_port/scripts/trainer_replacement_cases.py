"""Registered trainer replacements after a knockout in a production-linked battle."""
from typing import NamedTuple

from build_pokemon_learnsets import default_lines, move_targets, sources
from test_johto_demo_emulator import A, START, Game
from test_new_bark_battle_emulator import choose_cell, controller
from type_ai_cases import matchup, read_chart


SELECT, L_BUTTON = 4, 512


class Case(NamedTuple):
    name: str
    first: str
    second: str
    expected_slot: int
    score: int
    player_move: str = 'AERIAL_ACE'
    hidden_move: str = 'NONE'
    second_species: str = 'RATTATA'
    share_level: int = 0


def cases():
    files = sources()
    moves = move_targets(files)
    chart = read_chart(files['data/types/type_matchups.asm'])
    attacks = [line[5:].split(',') for line in default_lines(files['data/moves/moves.asm'])
               if line.startswith('move ')]
    attacks = [row for row in attacks if int(row[2])]
    for i, row in enumerate(attacks[:48]):
        name, kind = row[0].strip(), row[3].strip()
        move = moves[name].removeprefix('MOVE_')
        # Against Psyduck, the Rattata reserves have equal defensive matchups.
        # Compare the tested attack with neutral Tackle. Keep the earlier slot on ties.
        effectiveness = matchup(chart[kind], ('WATER',), False, False)
        tested_score = 10 + (effectiveness > 10) - (effectiveness < 10) - (effectiveness == 0)
        options = [(move, tested_score), ('TACKLE', 10)]
        if i % 2:
            options.reverse()
        winner = max(range(2), key=lambda slot: options[slot][1])
        yield Case(name, options[0][0], options[1][0], 2 + winner, options[winner][1])

    # The release uses the last EXP recipient's base types for every reserve.
    # Quagsire still uses its own Water Absorb. Concealed Ice Punch has no effect.
    yield Case('shared_types', 'TACKLE', 'TACKLE', 2, 11, 'WATER_GUN', second_species='TANGELA')
    yield Case('unrevealed_ice', 'TACKLE', 'TACKLE', 3, 12, 'WATER_GUN', 'ICE_PUNCH', 'QUAGSIRE')
    yield Case('revealed_ice', 'TACKLE', 'TACKLE', 2, 11, 'ICE_PUNCH', 'WATER_GUN', 'QUAGSIRE')
    # Off-field Tangela takes the last share. At level 100 it receives only EVs,
    # leaving the defeated Magikarp's Water type in the base-data buffer.
    yield Case('exp_share_grass', 'TACKLE', 'TACKLE', 2, 9, share_level=50)
    yield Case('exp_share_max_level', 'TACKLE', 'TACKLE', 2, 10, share_level=100)


def fixture(rows):
    return '\n'.join(
        f'    {{MOVE_{r.first}, MOVE_{r.second}, MOVE_{r.player_move}, MOVE_{r.hidden_move}, '
        f'SPECIES_{r.second_species}, {r.share_level}}},' for r in rows)


def replay(driver, elf, directory, output, rows):
    results = {}
    for index, case in enumerate(rows, 1):
        game = Game(driver, elf, elf, output, directory)
        try:
            game.frames(160)
            game.press(SELECT)
            game.press((index & ~START) | (L_BUTTON if index & START else 0))
            for menu, cursor in (('HandleInputChooseAction', 'gActionSelectionCursor'),
                                 ('HandleInputChooseMove', 'gMoveSelectionCursor')):
                for _ in range(500):
                    if controller(game, menu):
                        break
                    game.press(A, 6)
                else:
                    raise AssertionError((case.name, menu))
                choose_cell(game, cursor, 0)
            for _ in range(500):
                slot = int.from_bytes(game.read(game.sym['gBattlerPartyIndexes'] + 2, 2), 'little')
                if slot:
                    score = game.read(game.sym['gPolishedAiSwitchScore'], 1)[0]
                    assert (slot, score) == (case.expected_slot, case.score), (case, slot, score)
                    results[case.name] = [slot, score]
                    break
                game.press(A, 6)
            else:
                raise AssertionError((case.name, 'no replacement entered'))
        finally:
            game.close()
    return results
