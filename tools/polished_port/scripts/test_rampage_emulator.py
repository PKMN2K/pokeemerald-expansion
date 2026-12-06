#!/usr/bin/env python3
"""Replay all three release rampages through the next Fight menu."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import tempfile

import rampage_turns as cases
from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
from test_action_interrupts_emulator import press_trial
from test_johto_demo_emulator import Game
from test_short_sleep_talk_emulator import turn_messages
from trainer_pivot_cases import release_move_records, wait_for_action_menu
from trainer_transform_cases import select_next_move

MESSAGES = dict(used='USEDMOVE', fatigue_text='PKMNFATIGUECONFUSION', flinch='POLISHED_FLINCHED',
                recharge='PKMNMUSTRECHARGE', sleep='PKMNFASTASLEEP', disabled='PKMNMOVEISDISABLED',
                attraction='POLISHED_INFATUATION', paralysis='POLISHED_FULLY_PARALYZED')


def link(directory, groups):
    targets = {r['source_move']: r['target_move'] for r in release_move_records()}
    code = (ROOT / 'tools/polished_port/tests/rampage_fixture.c').read_text()
    trials, ends = [], []
    for _, group in groups:
        for _, t in group:
            fields = (int(t.trainer), int(t.first), int(t.scenes), t.length, t.fatigue)
            trials.append('{' + targets[t.move] + ', SETUP_' + t.setup.upper() + ', ' + ', '.join(map(str, fields)) + '}')
        ends.append(len(trials))
    code = code.replace('/* TRIALS */', ',\n'.join(trials)).replace('/* GROUP ENDS */', ', '.join(map(str, ends)))
    code = code.replace('/* MESSAGE IDS */', ', '.join('STRINGID_' + name for name in MESSAGES.values()))
    return compile_probe(ROOT, directory, code, wrap=('PolishedRampageOrConfusionTurns', 'RandomUniform', 'RandomByteBelow',
                         'DoAttackCanceler', 'BtlController_EmitChooseAction', 'BtlController_EmitPrintString',
                         'LaunchStatusAnimation'))


def play_group(driver, elf, directory, group_index, group, output):
    name, trials = group
    game = Game(driver, elf, elf, output, directory)

    def number(symbol):
        return game.read(game.sym[symbol], 1)[0]

    try:
        game.frames(160)
        game.press(group_index + 1)
        game.snapshot('group')
        rows = []
        for n, (key, trial) in enumerate(trials, 1):
            game.restore('group')
            press_trial(game, n)
            wait_for_action_menu(game, (name, key))
            turns, cursor = [], 0
            for i in range(trial.turns):
                select_next_move(game, 0)
                messages = turn_messages(game, (name, key, i))
                assert number('gRampageTurns') == i + 1 and not number('gRampageErrors'), (name, key, i, messages)
                count = number('gRampageEventCount')
                assert cursor <= count <= 16, (name, key, count)
                log = game.read(game.sym['gRampageEvents'], count * 2)
                events = []
                for kind, value in struct.iter_unpack('BB', log[cursor * 2:]):
                    if kind in (0, 1):
                        events.append([('length', 'fatigue')[kind], value])
                    elif kind == 2:
                        events.append('animation')
                    else:
                        assert kind == 3 and value < len(MESSAGES), (name, key, kind, value)
                        events.append(tuple(MESSAGES)[value])
                cursor = count
                subject = 'the opposing stantler' if trial.trainer else 'slowbro'
                assert (f'{subject} became confused due to fatigue!' in messages) == ('fatigue_text' in events), (key, messages)
                remaining, confused, pp, hit = game.read(game.sym['gRampageState'], 4)
                turns.append(dict(events=events, remaining=remaining, confused=confused, pp=pp, hit=bool(hit)))
                assert turns[-1] == cases.expected(trial)[i], (name, key, i, turns[-1], cases.expected(trial)[i], messages)
            rows.append((key, turns))
        print(f'Passed {len(rows)} GBA rampage battles for {name}.', flush=True)
        return cases.pack(name, rows)
    finally:
        game.close()


def run(driver, output):
    groups = list(cases.groups())
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='rampage-') as tmp:
        directory = Path(tmp)
        elf = link(directory, groups)
        with ThreadPoolExecutor(max_workers=len(groups)) as pool:
            jobs = {}
            for i, group in enumerate(groups):
                folder = directory / group[0]
                folder.mkdir()
                jobs[group[0]] = pool.submit(play_group, driver, elf, folder, i, group, output)
            measured = {key: job.result() for key, job in jobs.items()}
    reference = json.loads(cases.REFERENCE.read_text())
    assert measured == reference['groups'], 'Rampage turns differ from the pinned release'
    rom = ROOT / 'pokeemerald-johto-demo.gba'
    report = dict(source_commit=PIN, production_rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest(), groups=measured)
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"Passed {sum(group['turns'] for group in measured.values())} turns against Polished Crystal.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve())
