#!/usr/bin/env python3
"""Compare survival checks in the production Johto engine with the pinned release."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import tempfile

import survival_rolls as cases
from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
from test_action_interrupts_emulator import press_trial
from test_johto_demo_emulator import A, Game
from trainer_pivot_cases import wait_for_action_menu
from trainer_transform_cases import select_next_move


def link(directory, groups):
    code = (ROOT / 'tools/polished_port/tests/survival_rolls_fixture.c').read_text()
    trials, ends = [], []
    for name, group in groups:
        sweep = not name.endswith('_controls')
        if sweep:
            base = group[0][1]
            assert [t for _, t in group] == [base._replace(seed=s) for s in cases.first_bytes()]
            group = group[:1]
        assert len(group) < 512
        for _, t in group:
            flags = (t.trainer, t.setup == 'endure', t.setup == 'disabled', t.setup == 'protect',
                     t.setup == 'immune', t.setup == 'flinch', sweep)
            fields = (t.friendship, t.hp, t.max_hp, t.sub, t.level, *map(int, flags))
            trials.append(f'{{{t.seed}, MOVE_{t.move}, ABILITY_{t.actor_ability}, ABILITY_{t.target_ability}, '
                          f'ITEM_{t.item}, ' + ', '.join(map(str, fields)) + '}')
        ends.append(len(trials))
    code = code.replace('/* SWEEP SEEDS */', ', '.join(map(str, cases.first_bytes())))
    code = code.replace('/* TRIALS */', ',\n'.join(trials)).replace('/* GROUP ENDS */', ', '.join(map(str, ends)))
    return compile_probe(ROOT, directory, code, wrap=('PolishedAffectionEndures', 'PolishedFocusBandActivates',
                         'CalculateMoveDamage', 'DoAttackCanceler', 'BtlController_EmitSetMonData',
                         'BtlController_EmitChooseAction'))


def play_group(driver, elf, directory, group_index, group, output):
    name, trials = group
    game = Game(driver, elf, elf, output, directory)

    def number(symbol):
        return game.read(game.sym['gSurvival' + symbol], 1)[0]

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
            expected = cases.expected(trial)
            if expected['hp']:
                wait_for_action_menu(game, (name, key, 'return'))
            else:
                for _ in range(600):
                    if number('Complete'):
                        break
                    game.press(A, 12)
                else:
                    raise AssertionError((name, key, 'knockout checkpoint'))
            count = number('Count')
            assert count <= 2, (name, key, count)
            raw = game.read(game.sym['gSurvivalStrikes'], 14)
            strikes = []
            for size, affection, band, value, effect in struct.iter_unpack('<B3sBBB', raw[:7 * count]):
                assert size <= 3 and band <= 1 and effect < len(cases.EFFECTS), (name, key, raw)
                strikes.append([list(affection[:size]), value if band else None, cases.EFFECTS[effect]])
            assert not any(raw[7 * count:]), (name, key, 'roll without a strike', raw)
            row = dict(strikes=strikes, hp=number('HP'), sub=number('Sub'), item=trial.item if number('Held') else 'NONE',
                       pp=list(game.read(game.sym['gSurvivalPP'], 2)))
            assert number('Complete') == 1 and not number('Errors'), (name, key, row, number('Errors'))
            assert row == expected, (name, key, trial, row, expected)
            rows.append((key, row))
        print(f'Passed {len(rows)} GBA survival battles for {name}.', flush=True)
        return cases.pack(rows)
    finally:
        game.close()


def run(driver, output):
    groups = list(cases.groups())
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='survival-rolls-') as tmp:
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
    print(f"Passed {sum(group['battles'] for group in measured.values())} survival battles against Polished Crystal.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve())
