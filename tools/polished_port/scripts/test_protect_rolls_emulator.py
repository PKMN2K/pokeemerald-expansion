#!/usr/bin/env python3
"""Replay the release Protect and Endure chains on the Johto battle engine."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import tempfile

import protect_rolls as cases
from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
from test_action_interrupts_emulator import press_trial
from test_johto_demo_emulator import Game
from trainer_pivot_cases import release_move_records, wait_for_action_menu
from trainer_transform_cases import select_next_move


def link(directory, groups):
    code = (ROOT / 'tools/polished_port/tests/protect_rolls_fixture.c').read_text()
    targets = {r['source_move']: r['target_move'] for r in release_move_records()}
    trials, ends = [], []
    for _, group in groups:
        assert len(group) < 512
        for _, t in group:
            flags = ', '.join(str(int(v)) for v in (t.prior, t.trainer, t.setup == 'last', t.setup == 'flinch'))
            seeds = ', '.join(map(str, t.seeds))
            trials.append(f'{{{targets[t.actor_move]}, {targets[t.opponent_move]}, {flags}, {{{seeds}}}}}')
        ends.append(len(trials))
    code = code.replace('/* TRIALS */', ',\n'.join(trials)).replace('/* GROUP ENDS */', ', '.join(map(str, ends)))
    return compile_probe(ROOT, directory, code, wrap=('PolishedProtectChance', 'DoAttackCanceler',
                         'BtlController_EmitChooseAction'))


def play_group(driver, elf, directory, group_index, group, output):
    name, trials = group
    game = Game(driver, elf, elf, output, directory)

    def number(symbol):
        return game.read(game.sym['gProtect' + symbol], 1)[0]

    try:
        game.frames(160)
        press_trial(game, group_index + 1)
        game.snapshot('group')
        rows = []
        for n, (key, trial) in enumerate(trials, 1):
            game.restore('group')
            press_trial(game, n)
            wait_for_action_menu(game, (name, key, 'entry'))
            turns = []
            for i, expected in enumerate(cases.expected(trial)):
                select_next_move(game, 0)
                wait_for_action_menu(game, (name, key, i))
                count, effect = number('Draws'), number('Effect')
                assert count <= 8 and effect <= 2, (name, key, i, count, effect)
                raw = list(game.read(game.sym['gProtectBytes'], count)) if count else []
                row = dict(draws=raw, counter=number('Chain'), effect=(None, 'PROTECT', 'ENDURE')[effect],
                           hp=number('HP'), pp=list(game.read(game.sym['gProtectPP'], 2)))
                assert number('Turns') == i + 1 and not number('Errors'), (name, key, i, row, number('Errors'))
                assert row == expected, (name, key, i, row, expected)
                turns.append(row)
            rows.append((key, turns))
        print(f'Passed {len(rows)} GBA protection battles for {name}.', flush=True)
        return cases.pack(rows)
    finally:
        game.close()


def run(driver, output):
    groups = list(cases.groups())
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='protect-rolls-') as tmp:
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
    print(f"Passed {sum(group['turns'] for group in measured.values())} Protect and Endure turns against Polished Crystal.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve())
