"""Compare trainer Eject Pack switches during a directly selected Skill Swap."""
import json
import struct

from test_johto_demo_emulator import A, B, LEFT, RIGHT, START, UP, Game
from test_new_bark_battle_emulator import controller
from test_new_bark_intro_emulator import party
from trainer_pivot_cases import (ENTRY_PACK_REFERENCE, L_BUTTON, SELECT, choices_digest, release_move_records,
                                 reserve_move_ids, wait_for_action_menu)
from trainer_transform_cases import battle_message, select_next_move

REFERENCE = ENTRY_PACK_REFERENCE.with_name('trainer_skill_swap_pack_reserves.json')
# Both sides can use Skill Swap. The other side has only its ordinary attack.
CASES = ('player_first', 'player_second', 'trainer_first', 'trainer_second')
CONTROLS = ('inner_focus', 'no_reserve')
LATE_REFERENCE = REFERENCE.with_name('trainer_late_skill_swap_pack_reserves.json')
LATE_CASES = ('player_wakes_first', 'player_wakes_second', 'trainer_wakes_first', 'trainer_wakes_second',
              'player_recovered_first', 'player_recovered_second')
LATE_CONTROLS = ('own_tempo', 'no_reserve')


def fixture():
    rows = []
    for role in CASES + LATE_CASES:
        trainer = role.startswith('trainer_')
        fields = (trainer, role.endswith('_first') != trainer, role in LATE_CASES, 'recovered' in role)
        rows.append('    {' + ', '.join('TRUE' if flag else 'FALSE' for flag in fields) + ', MOVE_SKILL_SWAP},')
    return '\n'.join(rows)


def known_moves(context):
    if 'recovered' in context:
        return ['SEISMIC_TOSS', 'SKILL_SWAP']
    if context.startswith('trainer_wakes'):
        return ['SEISMIC_TOSS']
    if context.startswith('player_'):
        return ['SKILL_SWAP']
    return ['SEISMIC_TOSS'] if context == 'trainer_second' else []


def replay(driver, elf, directory, output, context):
    role, scene = context.rsplit('_', 1)
    trainer_uses = role.startswith('trainer_')
    player_first = role.endswith('_first') != trainer_uses
    late = role in LATE_CASES
    recovered = 'recovered' in role
    immune_control = 'own_tempo' if late else 'inner_focus'
    release = json.loads((LATE_REFERENCE if late else REFERENCE).read_text())
    recorded = release['contexts'][context]
    expected = release['choices'][recorded['choices_sha256']]
    assert choices_digest(expected) == recorded['choices_sha256']
    rows = release_move_records()
    choices, controls, sent_in = {}, {}, set()
    timing = {}
    game = Game(driver, elf, elf, output, directory)
    try:
        game.frames(160)
        game.press(START | SELECT | UP | LEFT | B)
        game.press((CASES + LATE_CASES).index(role) + 1 | (RIGHT if scene == 'on' else 0))
        game.snapshot('skill-swap-selection')
        ids = reserve_move_ids(game)
        layout = struct.unpack('<21I', game.read(game.sym['gPivotLayout'], 84))
        size = game.u32(game.sym['gTransformLayout'])
        player = game.sym['gBattleMons']
        enemy = player + size
        indexes, history = game.sym['gBattlerPartyIndexes'], game.sym['gPolishedPlayerUsedMoves']
        pack, ability, intimidate, neutral, speed, insomnia, inner_focus = (layout[i] for i in (11, 12, 14, 15, 16, 17, 18))
        status = game.u32(game.sym['gHazardPackLayout'] + 4)
        sleeper = enemy if trainer_uses else player
        turn_counter = game.sym['gBattleTurnCounter']
        names = known_moves(role)
        known = struct.pack('<4H', *[ids[m] for m in names], *([0] * (4 - len(names))))

        def half(mon, offset):
            return int.from_bytes(game.read(mon + offset, 2), 'little')

        # Every move is the first living reserve's real move. The original
        # trainer ranks that reserve against Water Absorb Poliwag with Bite.
        trials = [(2 * n + 1 + inverse, ('inverse_' if inverse else '') + row['source_move'], row, None)
                  for n, row in enumerate(rows) for inverse in (False, True)]
        trials.extend((len(expected) + i + 1, c, rows[0], c) for i, c in enumerate(LATE_CONTROLS if late else CONTROLS))
        for index, name, row, control in trials:
            game.restore('skill-swap-selection')
            keys = (index & ~START) | (L_BUTTON if index & START else 0)
            game.press((START | L_BUTTON) if control == 'no_reserve' else keys, 1)
            wait_for_action_menu(game, (context, name))
            assert game.read(history, 8) == bytes(8) and game.read(indexes, 4) == bytes(4)
            immune = control == immune_control
            passive = (layout[20] if immune else layout[19]) if late else (inner_focus if immune else insomnia)
            assert half(player, ability) == passive and half(enemy, ability) == intimidate, (context, name, 'opening abilities')
            assert (half(player, speed) > half(enemy, speed)) == player_first, (context, name, 'opening speeds')
            assert game.read(player + layout[4], 1)[0] == neutral - (not immune)
            assert party(game, enemy=True)[0]['item'] == pack
            wake_turn = None
            if late:
                assert game.u32(sleeper + status) == 2
                for setup_turn in range(1, recorded['swap_turn']):
                    select_next_move(game, 0)
                    wait_for_action_menu(game, (context, name, setup_turn))
                    assert game.u32(sleeper + status) == 2 - setup_turn, (context, name, 'setup sleep', setup_turn)
                    elapsed = game.read(turn_counter, 1)[0]
                    assert elapsed == setup_turn
                    if game.u32(sleeper + status) == 0:
                        wake_turn = elapsed
                    assert game.read(indexes, 4) == bytes(4) and half(enemy, ability) == intimidate
                    assert party(game, enemy=True)[0]['item'] == pack
                    prior = ids['SEISMIC_TOSS'] if trainer_uses or setup_turn == 2 else 0
                    assert game.read(history, 8) == struct.pack('<4H', prior, 0, 0, 0)
            player_hp, trainer_hp = half(player, layout[8]), half(enemy, layout[8])
            select_next_move(game, int(recovered))
            saw_swap = saw_drop = saw_pack = False
            for _ in range(1100):
                message = battle_message(game).lower()
                if not saw_swap and 'swapped abilities' in message:
                    saw_swap = True
                    assert ('stantler' if trainer_uses else 'slowbro' if late else 'hypno') in message, (context, name, message)
                    assert (half(player, ability), half(enemy, ability)) == (intimidate, passive)
                    assert game.read(history, 8) == known, (context, name, 'history during Skill Swap')
                    if late:
                        assert game.u32(sleeper + status) == 0
                        current = game.read(turn_counter, 1)[0] + 1
                        timing = dict(wake_turn=wake_turn or current, swap_turn=current)
                        assert all(recorded[k] == v for k, v in timing.items()), (context, name, timing)
                    if trainer_uses and player_first:
                        assert half(enemy, layout[8]) == trainer_hp - 50, (context, name, 'earlier Seismic Toss')
                    if not trainer_uses and not player_first:
                        assert 0 < half(player, layout[8]) < player_hp, (context, name, 'earlier Tackle')
                if saw_swap:
                    saw_drop |= 'attack fell' in message or ('cuts' in message and 'attack' in message)
                    saw_pack |= 'eject pack!' in message
                entrant = int.from_bytes(game.read(indexes + 2, 2), 'little')
                if entrant or controller(game, 'HandleInputChooseAction'):
                    assert saw_swap, (context, name, 'missing Skill Swap', entrant, message)
                    bench = party(game, enemy=True, details=True)
                    move = ids['TACKLE' if control else row['target_move'].removeprefix('MOVE_')]
                    assert bench[0]['hp'] and not bench[1]['hp'] and bench[2]['moves'][0] == move and bench[3]['moves'][0] == ids['BITE']
                    if control:
                        assert not saw_pack and not entrant and bench[0]['item'] == pack, (context, control, message)
                        assert saw_drop == (control == 'no_reserve'), (context, control, 'Attack drop')
                        assert bool(bench[2]['hp']) == bool(bench[3]['hp']) == immune, (context, control, 'bench HP')
                        controls[control] = dict(pack='retained', trainer_attack_delta=game.read(enemy + layout[4], 1)[0] - neutral)
                        assert controls[control] == recorded['controls'][control], (context, control, controls[control])
                    else:
                        assert saw_drop and saw_pack and entrant in (2, 3) and bench[0]['item'] == 0, (context, name, 'Pack', message)
                        assert game.read(history, 8) == known, (context, name, 'history at switch')
                        score = game.read(game.sym['gPolishedAiSwitchScore'], 1)[0]
                        choices[name] = [entrant, score]
                        assert choices[name] == expected[name], (context, name, choices[name], expected[name])
                        if bench[entrant]['moves'][0] == move:
                            sent_in.add(row['source_move'])
                    break
                game.press(A, 7)
            else:
                raise AssertionError((context, name, 'Skill Swap did not finish', battle_message(game)))
        assert sent_in == {r['source_move'] for r in rows}, (context, 'moves missing from sent reserves')
        print(f'Passed {context} with {len(choices)} reserve choices and both controls.', flush=True)
        return dict(choices=choices, controls=controls, known_moves=names, **timing)
    finally:
        game.close()
