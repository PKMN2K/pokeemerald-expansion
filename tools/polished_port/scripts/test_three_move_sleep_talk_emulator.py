#!/usr/bin/env python3
"""Replay the pinned cartridge's three-slot Sleep Talk reads and complete turns on the GBA."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import tempfile

from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
from test_johto_demo_emulator import DOWN, UP, Game
from test_new_bark_intro_emulator import party
from test_short_sleep_talk_emulator import turn_messages
from three_move_sleep_talk import BATTLES, LAYOUTS, REFERENCE, TRIALS, gba_turn, name
from trainer_pivot_cases import L_BUTTON, R_BUTTON, release_move_records, wait_for_action_menu
from trainer_transform_cases import select_next_move


def check_slots(game, rows, reference):
    for _ in range(120):
        game.frames(20)
        if game.u32(game.sym['gThreeTalkChecks']):
            break
    checks = struct.unpack('<3I', game.read(game.sym['gThreeTalkChecks'], 12))
    assert checks == (1, 0, 0), ('source selector or random draw count', checks)
    offset = game.sym['gThreeTalkSlots']
    slots = {}
    for talk, anchor, candidate in LAYOUTS:
        for disabled in (0, 1):
            prefix = f'{talk}{anchor}{candidate}_{disabled}_'
            source = [reference[prefix + str(byte)] for byte in (0, 1)]
            for byte in (0, 1):
                row = game.read(offset, len(rows))
                offset += len(rows)
                key = prefix + str(byte)
                slots[key] = ''.join(str(v & 7) for v in row)
                assert slots[key] == source[byte], key
                for i, record in enumerate(rows):
                    known = ['NONE'] * 4
                    known[talk], known[anchor], known[candidate] = 'SLEEP_TALK', 'SCRATCH', record['source_move']
                    picks = [int(s[i]) for s in source]
                    cycle = all(pick and known[pick - 1] == 'SLEEP_TALK' for pick in picks)
                    assert row[i] >> 3 == cycle, (key, known, picks)
    return slots


def play_turn(game, index, trial, trainer, first, expected, ids, layout, known, probe):
    case = name(trial, trainer, first)
    size, hp, pp, status, moves = layout[:5]
    caller = game.sym['gBattleMons'] + trainer * size
    target = game.sym['gBattleMons'] + (not trainer) * size
    slot = known.index('SLEEP_TALK')
    game.restore('sleep-talk-start')
    keys = index & 7 | (R_BUTTON if index & 8 else 0) | (L_BUTTON if index & 16 else 0)
    game.press(keys | (UP if index & 32 else 0) | (DOWN if index & 64 else 0))
    wait_for_action_menu(game, case)
    hp_before = int.from_bytes(game.read(target + hp, 2), 'little')
    caller_hp = int.from_bytes(game.read(caller + hp, 2), 'little')
    assert game.u32(caller + status) == 3 and game.read(caller + pp + slot, 1) == bytes([10]), case
    assert game.read(game.sym['gPolishedPlayerUsedMoves'], 8) == bytes(8), case
    before = [game.read(caller + offset, 1)[0] for offset in layout[5:]]
    game.snapshot('sleep-talk-fight')
    traces = set()
    for delay in range(64 if trial in ('hit', 'empty', 'repeat_empty', 'repeat_hit', 'called_struggle') else 1):
        game.restore('sleep-talk-fight')
        game.frames(delay)
        select_next_move(game, 0 if trainer else slot)
        messages = turn_messages(game, case)
        count = game.u32(game.sym[probe + 'Count'])
        assert 0 < count < 20, (case, 'missing or truncated move announcements', count, messages)
        raw_moves = game.read(game.sym[probe + 'Announcements'], 2 * count)
        announced = [ids[i] for i in struct.unpack(f'<{count}H', raw_moves)]
        traces.add(tuple(announced))
        if announced != ['SLEEP_TALK', *expected['calls']]:
            continue
        talk_at = next(i for i, msg in enumerate(messages) if 'used sleep talk' in msg)
        splash_at = next(i for i, msg in enumerate(messages) if 'used splash' in msg)
        assert (talk_at < splash_at) == first, (case, messages)
        history = struct.unpack('<4H', game.read(game.sym['gPolishedPlayerUsedMoves'], 8))
        state = dict(calls=announced[1:], hp_lost=hp_before - int.from_bytes(game.read(target + hp, 2), 'little'),
                     sleep=game.u32(caller + status), pp=list(game.read(caller + pp, 4)),
                     moves=[ids[i] for i in struct.unpack('<4H', game.read(caller + moves, 8))],
                     history=[ids[i] for i in history if i], failed=any('but it failed' in m for m in messages),
                     missed=any('avoided' in m or 'missed' in m for m in messages))
        if len(known) == 4:
            assert game.u32(game.sym[probe + 'Called']) == 1 and game.u32(game.sym[probe + 'Errors']) == 0, case
            packed = game.u32(game.sym[probe + 'Read'])
            state.update(slot=packed & 7, draws=list(game.read(game.sym[probe + 'Bytes'], packed >> 3)),
                         defense_changes=[game.read(caller + offset, 1)[0] - start
                                          for offset, start in zip(layout[5:], before)])
        if trial == 'called_struggle':
            state['recoil'] = caller_hp - int.from_bytes(game.read(caller + hp, 2), 'little')
            # Match the cartridge's damage roll as well as its Sleep Talk draw.
            if state['hp_lost'] != expected['hp_lost']:
                continue
        if trial == 'called_sketch':
            state['party_moves'] = [ids[i] for i in party(game, enemy=trainer, details=True)[0]['moves']]
            state['unaffected'] = any('affect' in m for m in messages)
        assert state == expected, (case, state, expected, messages)
        return state
    raise AssertionError((case, expected['calls'], traces, messages))


def run(driver, output):
    reference = json.loads(REFERENCE.read_text())
    rows = release_move_records()
    targets = {r['source_move']: r['target_move'] for r in rows}
    trials = ['{{' + ', '.join(targets[m] for m in TRIALS[trial][0]) + f'}}, {int(trainer)}, {int(first)}}}'
              for trial, trainer, first in BATTLES]
    code = (ROOT/'tools/polished_port/tests/three_move_sleep_talk_fixture.c').read_text()
    code = code.replace('/* PARTNERS */', ', '.join(targets.values()))
    code = code.replace('/* LAYOUTS */', ', '.join('{' + ','.join(map(str, layout)) + '}' for layout in LAYOUTS))
    code = code.replace('/* TRIALS */', ',\n'.join(trials))
    toss = next(r['source_id'] for r in rows if r['source_move'] == 'SEISMIC_TOSS')
    code = code.replace('/* TOSS ID */', str(toss))
    output.mkdir(parents=True, exist_ok=True)
    contexts = {}
    with tempfile.TemporaryDirectory(prefix='three-move-sleep-talk-') as tmp:
        directory = Path(tmp)
        elf = compile_probe(ROOT, directory, code, wrap=('PrepareStringBattle', 'RandomUniformExcept'))
        game = Game(driver, elf, elf, output, directory)
        try:
            slots = check_slots(game, rows, reference['slots'])
            layout = struct.unpack('<5I', game.read(game.sym['gThreeTalkLayout'], 20))
            numbers = struct.unpack('<255H', game.read(game.sym['gThreeTalkMoveIds'], 510))
            ids = dict(zip(numbers, targets))
            ids[0] = 'NONE'
            game.snapshot('sleep-talk-start')
            for index, (trial, trainer, first) in enumerate(BATTLES, 1):
                case = name(trial, trainer, first)
                expected = gba_turn(trial, trainer, reference['contexts'][case])
                contexts[case] = play_turn(game, index, trial, trainer, first, expected, ids, layout,
                                           TRIALS[trial][0], 'gThreeTalk')
        finally:
            game.close()
    report = dict(source_commit=PIN, production_rom_sha256=hashlib.sha256((ROOT/'pokeemerald-johto-demo.gba').read_bytes()).hexdigest(),
                  slots=slots, contexts=contexts)
    (output/'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'Passed 6,120 three-slot reads and {len(contexts)} live Sleep Talk battles.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve())
