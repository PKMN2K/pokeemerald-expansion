#!/usr/bin/env python3
"""Compare multi-hit draws, actual strikes and the announced count with the release."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import tempfile

import multihit_counts as cases
from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
from test_action_interrupts_emulator import press_trial
from test_johto_demo_emulator import Game
from trainer_pivot_cases import wait_for_action_menu
from trainer_transform_cases import select_next_move


def link(directory, groups):
    code = (ROOT / 'tools/polished_port/tests/multihit_counts_fixture.c').read_text()
    trials, ends = [], []
    for _, group in groups:
        assert len(group) < 512
        for _, t in group:
            move = cases.MOVES[t.move]['target_move']
            second = t.inputs[1] if len(t.inputs) > 1 else 0
            fields = (t.byte, second, t.trainer, t.skill, t.dice, t.setup == 'unnerve',
                      t.setup.startswith('protect'), t.setup == 'flinch')
            trials.append(f'{{{move}, TYPE_{t.target_type}, ' + ', '.join(str(int(n)) for n in fields) + '}')
        ends.append(len(trials))
    code = code.replace('/* TRIALS */', ',\n'.join(trials)).replace('/* GROUP ENDS */', ', '.join(map(str, ends)))
    return compile_probe(ROOT, directory, code, wrap=('PolishedMultiHitSlot', 'GetBattlerMoveTargetType',
                         'DoAttackCanceler', 'BtlController_EmitChooseAction', 'BtlController_EmitHealthBarUpdate',
                         'BtlController_EmitPrintString'))


def play_group(driver, elf, directory, group_index, group, output):
    name, trials = group
    game = Game(driver, elf, elf, output, directory)

    def number(symbol):
        return game.read(game.sym['gCount' + symbol], 1)[0]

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
            count = number('Draws')
            assert count <= 3, (name, key, count)
            draws = list(game.read(game.sym['gCountBytes'], count)) if count else []
            row = dict(draws=draws, planned=number('Planned'), strikes=number('Strikes'), message=number('Message'),
                       actor_pp=number('ActorPP'), target_pp=number('TargetPP'))
            assert number('Complete') == 1 and not number('Errors'), (name, key, row, number('Errors'))
            assert row == cases.expected(trial), (name, key, trial, row, cases.expected(trial))
            rows.append((key, row))
        print(f'Passed {len(rows)} GBA hit-count checks for {name}.', flush=True)
        return cases.pack(name, rows)
    finally:
        game.close()


def run(driver, output):
    groups = list(cases.groups())
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='multihit-counts-') as tmp:
        directory = Path(tmp)
        elf = link(directory, groups)
        with ThreadPoolExecutor(max_workers=len(groups)) as pool:
            jobs = {}
            for i, group in enumerate(groups):
                folder = directory / group[0]
                folder.mkdir()
                jobs[group[0]] = pool.submit(play_group, driver, elf, folder, i, group, output)
            measured = {key: job.result() for key, job in jobs.items()}
    assert measured == json.loads(cases.REFERENCE.read_text())['groups'], 'Multi-hit counts differ from the pinned release'
    rom = ROOT / 'pokeemerald-johto-demo.gba'
    report = dict(source_commit=PIN, production_rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest(), groups=measured)
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"Passed {sum(group['turns'] for group in measured.values())} hit-count checks against Polished Crystal.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve())
