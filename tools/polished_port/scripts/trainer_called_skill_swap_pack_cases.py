"""Replay the original trainer's Eject Pack decision when another move calls Skill Swap."""
import json
import struct

from test_johto_demo_emulator import A, B, LEFT, RIGHT, START, UP, Game
from test_new_bark_battle_emulator import controller
from test_new_bark_intro_emulator import party
from trainer_pivot_cases import (ENTRY_PACK_REFERENCE, L_BUTTON, R_BUTTON, SELECT, choices_digest,
                                 release_move_records, reserve_move_ids, wait_for_action_menu)
from trainer_skill_swap_pack_cases import CASES as DIRECT_CASES, LATE_CASES
from trainer_transform_cases import battle_message, select_next_move

REFERENCE = ENTRY_PACK_REFERENCE.with_name('trainer_called_skill_swap_pack_reserves.json')
CASES = tuple(f'{side}_{action}_{order}' for action in ('sleep_talk', 'metronome', 'wake_metronome')
              for side in ('player', 'trainer') for order in ('first', 'second'))


def caller_move(role):
    return 'SLEEP_TALK' if 'sleep_talk' in role else 'METRONOME'


def known_moves(role):
    if role.startswith('trainer_'):
        return ['SEISMIC_TOSS'] if role.endswith('_second') else []
    return [caller_move(role), 'SKILL_SWAP']


def fixture():
    rows = []
    for role in CASES:
        trainer = role.startswith('trainer_')
        fields = (trainer, role.endswith('_first') != trainer, 'wake_metronome' in role, False)
        rows.append('    {' + ', '.join('TRUE' if f else 'FALSE' for f in fields) + ', MOVE_' + caller_move(role) + '},')
    return '\n'.join(rows)


def replay(driver, elf, directory, output, context):
    role, scene = context.rsplit('_', 1)
    trainer = role.startswith('trainer_')
    player_first = role.endswith('_first') != trainer
    caller = caller_move(role)
    talk = caller == 'SLEEP_TALK'
    release = json.loads(REFERENCE.read_text())
    reference = release['contexts'][context]
    expected = release['choices'][reference['choices_sha256']]
    assert choices_digest(expected) == reference['choices_sha256']
    rows = release_move_records()
    choices, controls, sent_in = {}, {}, set()
    game = Game(driver, elf, elf, output, directory)
    try:
        game.frames(160)
        game.press(START | SELECT | UP | LEFT | B)
        index = (DIRECT_CASES + LATE_CASES + CASES).index(role) + 1
        keys = (index & 7) | (R_BUTTON if index & 8 else 0) | (L_BUTTON if index & 16 else 0)
        game.press(keys | (RIGHT if scene == 'on' else 0))
        assert game.read(game.sym['sSkillSwapCase'], 1)[0] == index, (context, 'fixture selection')
        game.snapshot('case')
        ids = reserve_move_ids(game)
        layout = struct.unpack('<27I', game.read(game.sym['gPivotLayout'], 108))
        size, _, _, _, _, pp, _ = struct.unpack('<7I', game.read(game.sym['gTransformLayout'], 28))
        player = game.sym['gBattleMons']
        enemy = player + size
        actor = enemy if trainer else player
        status = game.u32(game.sym['gHazardPackLayout'] + 4)
        indexes, history = game.sym['gBattlerPartyIndexes'], game.sym['gPolishedPlayerUsedMoves']
        ready = game.sym['gCalledPackReady']
        names = known_moves(role)
        known = struct.pack('<4H', *[ids[m] for m in names], *([0] * (4 - len(names))))
        species = {layout[23]: 'SLOWBRO', layout[24]: 'STANTLER', layout[25]: 'JYNX', layout[26]: 'SNUBBULL'}

        def half(address):
            return int.from_bytes(game.read(address, 2), 'little')

        def reach_switch(inverse=False, control=None):
            game.restore('case')
            keys = 2 if inverse else 1
            if control:
                keys = START | L_BUTTON if control == 'no_reserve' else 511 & ~START | L_BUTTON
            game.press(keys, 1)
            wait_for_action_menu(game, (context, control))
            immune = control == 'immune'
            passive = (layout[20] if talk else layout[22]) if immune else (layout[19] if talk else layout[21])
            assert half(player + layout[12]) == passive and half(enemy + layout[12]) == layout[14]
            assert (half(player + layout[16]) > half(enemy + layout[16])) == player_first
            assert game.read(actor + pp, 4) == bytes([10, 0, 0, 0])
            assert game.u32(actor + status) == (3 if talk else int('wake_metronome' in role))
            assert party(game, enemy=True)[0]['item'] == layout[11]
            assert game.read(history, 8) == bytes(8) and game.read(indexes, 4) == bytes(4)
            starting_hp = half(actor + layout[8])
            game.snapshot('fight')
            # Wait at the actual Fight menu until Sleep Talk picks Skill Swap
            # from its two eligible moves. The other candidate is Tackle.
            for delay in range(64):
                game.restore('fight')
                if delay:
                    game.frames(delay)
                select_next_move(game, 0)
                swapped = dropped = packed = False
                for _ in range(1000):
                    selected = half(game.sym['gChosenMove'])
                    called = half(game.sym['gCalledMove'])
                    turn_user = game.read(game.sym['gBattlerAttacker'], 1)[0]
                    if talk and turn_user == int(trainer) and selected == ids[caller] and called == ids['TACKLE']:
                        break
                    message = battle_message(game).lower()
                    if not swapped and 'swapped abilities' in message:
                        swapped = True
                        assert turn_user == int(trainer) and selected == ids[caller] and called == ids['SKILL_SWAP']
                        assert half(game.sym['gCurrentMove']) == ids['SKILL_SWAP']
                        assert half(player + layout[12]) == layout[14] and half(enemy + layout[12]) == passive
                        assert game.read(history, 8) == known and game.read(actor + pp, 4) == bytes([9, 0, 0, 0])
                        assert game.u32(actor + status) == (2 if talk else 0)
                        current_hp = half(actor + layout[8])
                        if role.endswith('_first'):
                            assert current_hp == starting_hp
                        elif trainer:
                            assert current_hp == starting_hp - 50
                        else:
                            assert 0 < current_hp < starting_hp
                    if swapped:
                        dropped |= 'attack fell' in message or ('cuts' in message and 'attack' in message)
                        packed |= 'eject pack!' in message
                    if game.u32(ready) or controller(game, 'HandleInputChooseAction'):
                        bench = party(game, enemy=True, details=True)
                        assert swapped and game.read(indexes, 4) == bytes(4), (context, control, message)
                        assert bench[0]['hp'] and not bench[1]['hp'] and bench[2]['moves'][0] == ids['TACKLE'] and bench[3]['moves'][0] == ids['BITE']
                        if control:
                            assert not game.u32(ready) and not packed and bench[0]['item'] == layout[11]
                            assert bool(bench[2]['hp']) == bool(bench[3]['hp']) == immune and dropped != immune
                            return dict(pack='retained', trainer_attack_delta=game.read(enemy + layout[4], 1)[0] - layout[15])
                        assert game.u32(ready) and packed and dropped and bench[0]['item'] == 0
                        assert game.read(enemy + layout[4], 1)[0] == layout[15] - 1
                        base = species.get(half(game.sym['gCalledPackBase']))
                        state = dict(base_species=base, caller=caller, known_moves=names, caller_pp=game.read(actor + pp, 1)[0],
                                     sleep_turns=game.u32(actor + status))
                        assert all(reference[k] == v for k, v in state.items()), (context, inverse, state, reference['base_species'])
                        return state
                    game.press(A, 7)
                else:
                    raise AssertionError((context, control, 'caller did not finish', battle_message(game)))
            raise AssertionError((context, 'Sleep Talk did not select Skill Swap'))

        for inverse in (False, True):
            state = reach_switch(inverse)
            game.snapshot('selector')
            for row in rows:
                game.restore('selector')
                game.frames(1, R_BUTTON | row['source_id'])
                for _ in range(160):
                    slot = half(indexes + 2)
                    if slot:
                        break
                    game.press(A, 7)
                assert slot in (2, 3) and not game.u32(ready), (context, row['source_move'], slot)
                bench = party(game, enemy=True, details=True)
                move = ids[row['target_move'].removeprefix('MOVE_')]
                assert bench[2]['moves'][0] == move and bench[3]['moves'][0] == ids['BITE'] and bench[0]['item'] == 0
                assert game.read(history, 8) == known
                key = ('inverse_' if inverse else '') + row['source_move']
                choices[key] = [slot, game.read(game.sym['gPolishedAiSwitchScore'], 1)[0]]
                assert choices[key] == expected[key], (context, key, choices[key], expected[key])
                if bench[slot]['moves'][0] == move:
                    sent_in.add(row['source_move'])
        for control in ('immune', 'no_reserve'):
            controls[control] = reach_switch(control=control)
        assert controls == reference['controls']
        assert sent_in == {row['source_move'] for row in rows}, (context, 'moves missing from sent reserves')
        print(f'Passed {context} with {len(choices)} reserve choices and both controls.', flush=True)
        return dict(**state, choices=choices, controls=controls, moves_sent=len(sent_in))
    finally:
        game.close()
