#!/usr/bin/env python3
"""Replay the pinned self and target secondary-effect decisions on the Johto build."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import tempfile

import secondary_chance as cases
from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
from test_action_interrupts_emulator import press_trial
from test_johto_demo_emulator import Game
from trainer_pivot_cases import wait_for_action_menu
from trainer_transform_cases import select_next_move


def link(directory, groups):
    code = (ROOT / 'tools/polished_port/tests/secondary_chance_fixture.c').read_text()
    trials, ends = [], []
    for _, group in groups:
        assert len(group) < 512
        for _, t in group:
            setup = t.setup.upper()
            if t.setup in ('byte', 'below', 'at', 'retry_twice'):
                setup = 'NORMAL'
            elif t.setup.startswith('grace_'):
                setup = 'GRACE'
            first, second = (t.rolls + (0, 0))[:2]
            status_first, status_second = (t.status_rolls + (0, 0))[:2]
            fields = ', '.join(map(str, (int(t.trainer), int(t.move.affects_user), first, second,
                                         int(bool(t.status_rolls)), status_first, status_second,
                                         t.status_rolls[-1] % 3 if t.status_rolls else 0)))
            trials.append(f'{{{t.move.target}, SETUP_{setup}, {fields}}}')
        ends.append(len(trials))
    code = code.replace('/* TRIALS */', ',\n'.join(trials)).replace('/* GROUP ENDS */', ', '.join(map(str, ends)))
    return compile_probe(ROOT, directory, code, wrap=('PolishedEffectChance', 'PolishedTriAttackIndex', 'SetMoveEffect',
                         'DoAttackCanceler', 'BtlController_EmitChooseAction'))


def play_group(driver, elf, directory, group_index, group, output):
    name, trials = group
    game = Game(driver, elf, elf, output, directory)

    def number(symbol):
        return game.read(game.sym[symbol], 1)[0]

    try:
        game.frames(160)
        press_trial(game, group_index + 1)
        game.snapshot('group')
        rows = []
        for n, (key, trial) in enumerate(trials, 1):
            game.restore('group')
            press_trial(game, n)
            wait_for_action_menu(game, (name, key, 'entry'))
            select_next_move(game, 0)
            wait_for_action_menu(game, (name, key, 'return'))
            count = number('gEffectDraws')
            assert count <= 3, (name, key, count)
            rolls = list(game.read(game.sym['gEffectBytes'], count)) if count else []
            row = dict(rolls=rolls, threshold=number('gEffectThreshold'), passed=bool(number('gEffectPassed')),
                       pp=number('gEffectPP'), hit=('target', 'sub', 'miss')[number('gEffectHit')])
            if trial.status_rolls:
                count = number('gStatusDraws')
                assert count <= 3, (name, key, count)
                status_rolls = list(game.read(game.sym['gStatusBytes'], count)) if count else []
                statuses = {0: None, 0x10: 'burn', 0x20: 'freeze', 0x40: 'paralysis'}
                row.update(status_rolls=status_rolls,
                           choice=cases.TRI_STATUSES[number('gStatusIndex')] if count else None,
                           target=statuses[game.u32(game.sym['gTargetStatus'])],
                           user=statuses[game.u32(game.sym['gUserStatus'])])
            assert number('gEffectComplete') == 1 and not number('gEffectErrors'), (
                name, key, trial, row, number('gEffectDispatched'), number('gEffectErrors'))
            assert row == cases.expected(trial), (name, key, trial, row, cases.expected(trial))
            rows.append((key, row))
        print(f'Passed {len(rows)} GBA secondary-effect turns for {name}.', flush=True)
        return cases.pack(name, rows)
    finally:
        game.close()


def run(driver, output):
    groups = list(cases.groups())
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='secondary-chance-') as tmp:
        directory = Path(tmp)
        elf = link(directory, groups)
        with ThreadPoolExecutor(max_workers=len(groups)) as pool:
            jobs = {}
            for i, group in enumerate(groups):
                folder = directory / group[0]
                folder.mkdir()
                jobs[group[0]] = pool.submit(play_group, driver, elf, folder, i, group, output)
            measured = {key: job.result() for key, job in jobs.items()}
    assert measured == json.loads(cases.REFERENCE.read_text())['groups'], 'Secondary rolls differ from the pinned release'
    rom = ROOT / 'pokeemerald-johto-demo.gba'
    report = dict(source_commit=PIN, production_rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest(), groups=measured)
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"Passed {sum(group['turns'] for group in measured.values())} secondary-effect turns against Polished Crystal.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve())
