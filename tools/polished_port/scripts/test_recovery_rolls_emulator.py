#!/usr/bin/env python3
"""Replay end-of-turn cures and Harvest in the Johto trainer battle engine."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import tempfile

import recovery_rolls as cases
from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
from test_action_interrupts_emulator import press_trial
from test_johto_demo_emulator import A, Game
from trainer_pivot_cases import wait_for_action_menu
from trainer_transform_cases import select_next_move


def link(directory, groups):
    code = (ROOT / 'tools/polished_port/tests/recovery_rolls_fixture.c').read_text()
    trials, ends = [], []
    seeds = (cases.first_bytes(), cases.byte_seeds())
    for name, group in groups:
        sweep = 0
        if not name.endswith('_controls'):
            base = group[0][1]
            sweep = 1 if name.endswith('_affection') else 2
            stream = seeds[sweep - 1]
            assert [t for _, t in group] == [base._replace(seed=s) for s in stream]
            group = group[:1]
        assert len(group) < 512
        for _, t in group:
            weather = 'NONE' if t.weather == 'NONE' else t.weather + '_NORMAL'
            trials.append(f'{{{t.seed}, STATUS1_{t.status}, ABILITY_{t.ability}, ABILITY_{t.other}, '
                          f'ITEM_{t.held}, ITEM_{t.used}, B_WEATHER_{weather}, {t.friendship}, '
                          f'{int(t.trainer)}, {int(t.disabled)}, {sweep}}}')
        ends.append(len(trials))
    code = code.replace('/* SEEDS */', ', '.join('{' + ', '.join(map(str, row)) + '}' for row in seeds))
    code = code.replace('/* ITEMS */', ', '.join('ITEM_' + item for item in cases.ITEMS))
    code = code.replace('/* TRIALS */', ',\n'.join(trials)).replace('/* GROUP ENDS */', ', '.join(map(str, ends)))
    return compile_probe(ROOT, directory, code, wrap=('RandomByteBelow', 'PolishedAffectionCures',
                         'BtlController_EmitChooseAction'))


def play_group(driver, elf, directory, group_index, group, output):
    name, trials = group
    game = Game(driver, elf, elf, output, directory)

    def number(symbol):
        return game.read(game.sym['gRecovery' + symbol], 1)[0]

    try:
        game.frames(160)
        press_trial(game, group_index + 1)
        if not name.endswith('_controls'):
            press_trial(game, 1)
            for _ in range(600):
                if number('Waiting'):
                    break
                game.press(A, 12)
            else:
                raise AssertionError((name, 'missing initial seed selection'))
        game.snapshot('group')
        rows = []
        for n, (key, trial) in enumerate(trials, 1):
            game.restore('group')
            press_trial(game, n)
            wait_for_action_menu(game, (name, key, 'entry'))
            select_next_move(game, 0)
            wait_for_action_menu(game, (name, key, 'return'))
            count = number('Count')
            assert count <= 2, (name, key, count)
            raw = game.read(game.sym['gRecoveryChecks'], count * 5) if count else b''
            checks = []
            for kind, size, values in struct.iter_unpack('<BB3s', raw):
                assert kind < len(cases.CHECKS) and 1 <= size <= 3, (name, key, raw)
                checks.append([cases.CHECKS[kind], list(values[:size])])
            row = dict(checks=checks, status=trial.status if number('Status') else 'NONE', hp=number('HP'),
                       held=cases.ITEMS[number('Held')], used=cases.ITEMS[number('Used')],
                       pp=list(game.read(game.sym['gRecoveryPP'], 2)))
            assert number('Complete') == 1 and not number('Errors'), (name, key, row, number('Errors'))
            expected = cases.expected(trial)
            assert row == expected, (name, key, trial, row, expected)
            rows.append((key, row))
        print(f'Passed {len(rows)} GBA recovery battles for {name}.', flush=True)
        return cases.pack(rows)
    finally:
        game.close()


def run(driver, output):
    groups = list(cases.groups())
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='recovery-rolls-') as tmp:
        directory = Path(tmp)
        elf = link(directory, groups)
        with ThreadPoolExecutor(max_workers=4) as pool:
            jobs = {}
            for i, group in enumerate(groups):
                folder = directory / group[0]
                folder.mkdir()
                jobs[group[0]] = pool.submit(play_group, driver, elf, folder, i, group, output)
            measured = {key: job.result() for key, job in jobs.items()}
    rom = ROOT / 'pokeemerald-johto-demo.gba'
    report = dict(source_commit=PIN, production_rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest(), groups=measured)
    cases.verify(report, report['production_rom_sha256'])
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"Passed {sum(group['battles'] for group in measured.values())} recovery battles against Polished Crystal.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve())
