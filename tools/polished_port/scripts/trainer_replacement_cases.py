"""Registered trainer replacements after a knockout in a production-linked battle."""
from typing import NamedTuple

from build_pokemon_learnsets import default_lines, move_targets, sources
from test_johto_demo_emulator import A, START, Game
from test_new_bark_battle_emulator import choose_cell, controller
from test_new_bark_intro_emulator import layout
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
    player_species: str = 'PSYDUCK'
    player_ability_slot: int = 0
    player_item: str = 'NONE'
    first_extra_moves: tuple[str, str, str] = ('NONE', 'NONE', 'NONE')
    fourth_pp: int = 1
    second_ability_slot: int = 0
    inverse: bool = False


def cases():
    files = sources()
    moves = move_targets(files)
    chart = read_chart(files['data/types/type_matchups.asm'])
    attacks = [line[5:].split(',') for line in default_lines(files['data/moves/moves.asm'])
               if line.startswith('move ')]
    attacks = [row for row in attacks if int(row[2])]
    assert len(attacks) == len({row[0] for row in attacks}) == 176
    assert [attacks[i][0] for i in (47, 48, 95, 96, 143, 144, -1)] == [
        'BLIZZARD', 'PSYBEAM', 'DREAM_EATER', 'POISON_JAB', 'STEEL_WING', 'RETURN', 'STRUGGLE']
    for i, row in enumerate(attacks):
        name, kind = row[0].strip(), row[3].strip()
        move = moves[name].removeprefix('MOVE_')
        if i < 96:
            player, types, base = 'PSYDUCK', ('WATER',), 10
            benchmark = ('TACKLE', 10) if i < 48 else ('WATER_GUN', 9)
        elif i < 144:
            # Both reserves face Gengar's inferred super-effective Ghost attack.
            # Immune Tackle exposes all four possible offensive matchup scores.
            player, types, base = 'GENGAR', ('GHOST', 'POISON'), 9
            benchmark = ('TACKLE', 7)
        else:
            player, types, base = 'AZUMARILL', ('WATER', 'FAIRY'), 10
            benchmark = ('DRAGON_PULSE', 8)
        # Hidden Power and Struggle have no type-chart entries in the release.
        effectiveness = matchup(() if kind == 'UNKNOWN_T' else chart[kind], types, False, False)
        tested_score = base + (effectiveness > 10) - (effectiveness < 10) - (effectiveness == 0)
        options = [(move, tested_score), benchmark]
        if i % 2:
            options.reverse()
        winner = max(range(2), key=lambda slot: options[slot][1])
        yield Case(name, options[0][0], options[1][0], 2 + winner, options[winner][1], player_species=player)

    # The release uses the last EXP recipient's base types for every reserve.
    # Quagsire still uses its own Water Absorb. Concealed Ice Punch has no effect.
    yield Case('shared_types', 'TACKLE', 'TACKLE', 2, 11, 'WATER_GUN', second_species='TANGELA')
    yield Case('unrevealed_ice', 'TACKLE', 'TACKLE', 3, 12, 'WATER_GUN', 'ICE_PUNCH', 'QUAGSIRE', second_ability_slot=1)
    yield Case('revealed_ice', 'TACKLE', 'TACKLE', 2, 11, 'ICE_PUNCH', 'WATER_GUN', 'QUAGSIRE', second_ability_slot=1)
    # Off-field Tangela takes the last share. At level 100 it receives only EVs,
    # leaving the defeated Magikarp's Water type in the base-data buffer.
    yield Case('exp_share_grass', 'TACKLE', 'TACKLE', 2, 9, share_level=50)
    yield Case('exp_share_max_level', 'TACKLE', 'TACKLE', 2, 10, share_level=100)

    yield Case('levitate_dig', 'TACKLE', 'DIG', 2, 10, player_species='WEEZING')
    yield Case('iron_ball_dig', 'TACKLE', 'DIG', 3, 11, player_species='WEEZING', player_item='IRON_BALL')
    yield Case('guts_rock_blast', 'ROCK_BLAST', 'ROCK_THROW', 2, 9, player_species='URSALUNA')
    yield Case('bulletproof_rock_blast', 'ROCK_BLAST', 'ROCK_THROW', 3, 9,
               player_species='URSALUNA', player_ability_slot=1)
    # With four status moves the release scores offense as neutral. It reads
    # all four move IDs and ignores PP when a damaging move occupies the last slot.
    yield Case('four_status_moves', 'SPLASH', 'BUBBLE_BEAM', 2, 10, first_extra_moves=('LEER', 'GROWL', 'DEFENSE_CURL'))
    yield Case('fourth_move_no_pp', 'SPLASH', 'TACKLE', 2, 11, first_extra_moves=('LEER', 'GROWL', 'THUNDER'),
               fourth_pp=0)

    yield Case('damp_explosion', 'EXPLOSION', 'TACKLE', 3, 10)
    yield Case('cloud_nine_explosion', 'EXPLOSION', 'TACKLE', 2, 10, player_ability_slot=1)
    yield Case('soundproof_hyper_voice', 'HYPER_VOICE', 'SLASH', 3, 11, player_species='VOLTORB')
    yield Case('static_hyper_voice', 'HYPER_VOICE', 'SLASH', 2, 11, player_species='VOLTORB', player_ability_slot=1)
    yield Case('bulletproof_energy_ball', 'ENERGY_BALL', 'GIGA_DRAIN', 3, 11, player_species='URSALUNA', player_ability_slot=1)
    yield Case('guts_energy_ball', 'ENERGY_BALL', 'GIGA_DRAIN', 2, 11, player_species='URSALUNA')
    yield Case('levitate_bonemerang', 'WATER_PULSE', 'BONEMERANG', 2, 9,
               player_species='GENGAR', player_ability_slot=1, second_species='PINSIR')
    yield Case('mold_breaker_bonemerang', 'WATER_PULSE', 'BONEMERANG', 3, 10,
               player_species='GENGAR', player_ability_slot=1, second_species='PINSIR', second_ability_slot=1)

    # Play each matchup with Joey and Inver, keeping the parties and revealed move identical.
    for regular, inverse_slot, inverse_score in (
            (Case('dragon_fairy', 'DRAGONBREATH', 'SHADOW_CLAW', 3, 10, player_species='AZUMARILL'), 2, 10),
            (Case('return_ghost', 'RETURN', 'SHADOW_BALL', 3, 10, player_species='GENGAR'), 2, 10),
            (Case('hidden_power_ghost', 'HIDDEN_POWER', 'EXTREMESPEED', 2, 9, player_species='GENGAR'), 3, 10),
            (Case('struggle_ghost', 'STRUGGLE', 'BRICK_BREAK', 2, 9, player_species='GENGAR'), 3, 10),
            (Case('magnitude_flying', 'MAGNITUDE', 'AQUA_JET', 3, 10, player_species='PIDGEOT'), 2, 11),
            (Case('magnitude_balloon', 'MAGNITUDE', 'AQUA_JET', 3, 10, player_species='PIDGEOT', player_item='AIR_BALLOON'), 3, 10),
            (Case('mirror_coat_dark', 'MIRROR_COAT', 'STRUGGLE', 3, 10, player_species='UMBREON'), 2, 10),
            (Case('shadow_ball_bulletproof', 'SHADOW_BALL', 'EXTREMESPEED', 3, 10,
                  player_species='URSALUNA', player_ability_slot=1), 3, 10)):
        yield regular
        yield regular._replace(name='inverse_' + regular.name, inverse=True, expected_slot=inverse_slot, score=inverse_score)


def fixture(rows):
    return '\n'.join(
        f'    {{MOVE_{r.first}, MOVE_{r.second}, MOVE_{r.player_move}, MOVE_{r.hidden_move}, '
        f'SPECIES_{r.second_species}, {r.share_level}, SPECIES_{r.player_species}, {r.player_ability_slot}, '
        f'ITEM_{r.player_item}, {{{", ".join("MOVE_" + m for m in r.first_extra_moves)}}}, '
        f'{r.fourth_pp}, {r.second_ability_slot}, {int(r.inverse)}}},'
        for r in rows)


def replay(driver, elf, directory, output, rows):
    results = {}
    game = Game(driver, elf, elf, output, directory)
    try:
        game.frames(160)
        game.press(SELECT)
        game.snapshot('replacement-selection')
        for index, case in enumerate(rows, 1):
            game.restore('replacement-selection')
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
                    lead_hp = game.u32(game.sym['gEnemyPartyPtr']) + layout()['hp']
                    assert game.read(lead_hp, 2) == bytes(2), (case.name, 'lead switched before fainting')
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
