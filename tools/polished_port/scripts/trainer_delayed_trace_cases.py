"""Compare the switch after a waiting Trace copies a trainer replacement's Intimidate."""
import json
import struct

from test_johto_demo_emulator import A, LEFT, RIGHT, START, UP, Game
from test_new_bark_battle_emulator import controller
from test_new_bark_intro_emulator import party
from trainer_pivot_cases import (L_BUTTON, SELECT, TRACE_PACK_REFERENCE, choices_digest, release_move_records,
                                 replay_entry_pack_chart, reserve_move_ids, wait_for_action_menu)
from trainer_transform_cases import battle_message, select_next_move

REFERENCE = TRACE_PACK_REFERENCE.with_name('trainer_delayed_trace_reserves.json')
HOLDERS = ('abra', 'porygon2')
CONTROLS = ('uncopyable', 'no_reserve')


def replay(driver, elf, directory, output, context):
    holder, scene = context.split('_')
    reference = json.loads(REFERENCE.read_text())
    recorded = reference['contexts'][context]
    expected = reference['choices'][recorded['choices_sha256']]
    assert choices_digest(expected) == recorded['choices_sha256']
    rows = release_move_records()
    game = Game(driver, elf, elf, output, directory)
    try:
        game.frames(160)
        game.press(START | SELECT | UP | LEFT | A)
        game.press((HOLDERS.index(holder) + 1) | (RIGHT if scene == 'on' else 0))
        game.snapshot('delayed-trace-parties')
        ids = reserve_move_ids(game)
        layout = struct.unpack('<17I', game.read(game.sym['gPivotLayout'], 68))
        size = game.u32(game.sym['gTransformLayout'])
        attack, pack, ability, trace, intimidate, neutral, speed = (layout[i] for i in (4, 11, 12, 13, 14, 15, 16))
        indexes = game.sym['gBattlerPartyIndexes']
        history = game.sym['gPolishedPlayerUsedMoves']
        toss = struct.pack('<4H', ids['SEISMIC_TOSS'], 0, 0, 0)
        choices, controls, sent = {}, {}, set()
        backup = ids['BITE' if holder == 'abra' else 'LOW_KICK']

        ready = game.sym['gEntryPackReady']
        tackle_case = 1 + 2 * next(i for i, row in enumerate(rows) if row['source_move'] == 'TACKLE')

        def reach_switch(inverse=False, control=None):
            game.restore('delayed-trace-parties')
            index = 2 * len(rows) + 1 if control else tackle_case + int(inverse)
            keys = (index & ~START) | (L_BUTTON if index & START else 0)
            game.press((START | L_BUTTON) if control == 'no_reserve' else keys, 1)
            wait_for_action_menu(game, (context, control))
            assert game.read(indexes, 4) == bytes(4) and game.read(history, 8) == bytes(8)
            mons = game.read(game.sym['gBattleMons'], size * 2)
            assert struct.unpack_from('<H', mons, ability)[0] == struct.unpack_from('<H', mons, size + ability)[0] == trace
            select_next_move(game, 0)
            copied = both_drops = saw_pack = False
            for _ in range(750):
                player, slot = struct.unpack('<2H', game.read(indexes, 4))
                assert player == 0 and slot in (0, 1), (context, control, 'first replacement', player, slot)
                if slot == 1:
                    mons = game.read(game.sym['gBattleMons'], size * 2)
                    message = battle_message(game).lower()
                    if not copied and 'traced' in message:
                        assert 'arbok' in message and 'intimidate' in message
                        assert (mons[attack], mons[size + attack]) == (neutral - 1, neutral), (context, 'Trace ran out of order')
                        assert (struct.unpack_from('<H', mons, speed)[0] > struct.unpack_from('<H', mons, size + speed)[0]) == (holder == 'abra')
                        copied = True
                    if struct.unpack_from('<H', mons, ability)[0] == intimidate:
                        both_drops |= mons[attack] == mons[size + attack] == neutral - 1
                    saw_pack |= 'eject pack!' in message
                if game.u32(ready) or (slot == 1 and controller(game, 'HandleInputChooseAction')):
                    assert slot == 1 and game.read(history, 8) == toss, (context, control, 'player move history')
                    bench = party(game, enemy=True, details=True)
                    assert bench[0]['hp'] == 0 and bench[1]['hp'] > 0 and bench[2]['moves'][0] == ids['TACKLE'] and bench[3]['moves'][0] == backup
                    assert copied == both_drops == (control != 'uncopyable'), (context, control, 'entry abilities')
                    if control:
                        assert not game.u32(ready) and not saw_pack and bench[1]['item'] == pack
                        assert bool(bench[2]['hp']) == bool(bench[3]['hp']) == (control == 'uncopyable')
                        assert struct.unpack_from('<H', mons, ability)[0] == (trace if control == 'uncopyable' else intimidate)
                        assert mons[attack] == mons[size + attack]
                        controls[control] = dict(pack='retained', attack_delta=mons[attack] - neutral)
                        assert controls[control] == recorded['controls'][control]
                    else:
                        assert game.u32(ready) and saw_pack and bench[1]['item'] == 0
                        base = int.from_bytes(game.read(game.sym['gEntryPackBase'], 2), 'little')
                        assert base == bench[1]['species'] and recorded['base_species'] == 'ARBOK'
                    return
                game.press(A, 10)
            raise AssertionError((context, control, 'trainer switch did not finish', battle_message(game)))

        for inverse in (False, True):
            reach_switch(inverse)
            chart, entrants = replay_entry_pack_chart(game, context, inverse, rows, ids, expected,
                                                       holder_slot=1, backup=backup, known=toss)
            choices.update(chart)
            sent.update(entrants)
        for control in CONTROLS:
            reach_switch(control=control)
        assert sent == {r['source_move'] for r in rows}, (context, 'untested send-ins')
        print(f'Passed {context} with {len(choices)} delayed Trace choices and both controls.', flush=True)
        return dict(base_species='ARBOK', choices=choices, controls=controls)
    finally:
        game.close()
