#!/usr/bin/env python3
"""Compare Forewarn reveals and tie draws, or Anticipation messages, at the first trainer action menu."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import tempfile

from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
import anticipation_entries
import forewarn_rolls
from test_action_interrupts_emulator import press_trial
from test_johto_demo_emulator import Game
from trainer_pivot_cases import wait_for_action_menu


def link(directory, groups, anticipation=False):
    code = (ROOT / 'tools/polished_port/tests/entry_information_fixture.c').read_text()
    trials, ends = [], []
    for _, group in groups:
        assert 0 < len(group) < 512
        for _, t in group:
            moves = ', '.join('MOVE_' + m for m in t.slots)
            if anticipation:
                seed, slot = 0, anticipation_entries.holders()[t.user]['abilities'].index('ABILITY_ANTICIPATION')
                inverse, item = int(t.inverse), t.item
            else:
                seed, slot, inverse, item = t.seed, 1, 0, 'NONE'
            trials.append(f'{{{seed}, SPECIES_{t.user}, {{{moves}}}, {int(t.trainer)}, {int(t.depleted)}, '
                          f'{inverse}, {slot}, ITEM_{item}}}')
        ends.append(len(trials))
    code = code.replace('/* TRIALS */', ',\n'.join(trials)).replace('/* GROUP ENDS */', ', '.join(map(str, ends)))
    code = code.replace('/* ABILITY */', 'ABILITY_ANTICIPATION' if anticipation else 'ABILITY_FOREWARN')
    return compile_probe(ROOT, directory, code, wrap=('AbilityBattleEffects', 'BtlController_EmitPrintString',
                                                     'BtlController_EmitChooseAction'))


def play_group(driver, elf, directory, group_index, group, output, anticipation=False):
    name, trials = group
    game = Game(driver, elf, elf, output, directory)
    try:
        game.frames(160)
        press_trial(game, group_index + 1)
        game.snapshot('group')
        rows = []
        for n, (key, trial) in enumerate(trials, 1):
            game.restore('group')
            press_trial(game, n)
            wait_for_action_menu(game, (name, key))
            data = game.read(game.sym['gEntryInfo'], 13)
            entries, errors, slot, count = data[:4]
            assert entries == 1 and not errors and slot <= 4 and count <= 8, (name, key, list(data))
            if anticipation:
                assert not count and not slot and data[12] <= 1, (name, key, list(data))
                announced = bool(data[12])
                assert announced == anticipation_entries.expected(trial), (name, key, trial, announced)
                rows.append(announced)
            else:
                row = dict(draws=list(data[4:4 + count]), revealed=trial.slots[slot - 1] if slot else None)
                expected = forewarn_rolls.expected(trial)
                assert row == expected, (name, key, trial, row, expected)
                rows.append((key, row))
        print(f'Passed {len(rows)} GBA entries for {name}.', flush=True)
        return (anticipation_entries if anticipation else forewarn_rolls).pack(trials, rows)
    finally:
        game.close()


def run(driver, output, anticipation=False):
    cases = anticipation_entries if anticipation else forewarn_rolls
    groups = list(cases.groups())
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='entry-abilities-') as tmp:
        directory = Path(tmp)
        elf = link(directory, groups, anticipation)
        with ThreadPoolExecutor(max_workers=4) as pool:
            jobs = {}
            for i, group in enumerate(groups):
                folder = directory / group[0]
                folder.mkdir()
                jobs[group[0]] = pool.submit(play_group, driver, elf, folder, i, group, output, anticipation)
            measured = {key: job.result() for key, job in jobs.items()}
    rom = ROOT / 'pokeemerald-johto-demo.gba'
    report = dict(source_commit=PIN, production_rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest(), groups=measured)
    cases.verify(report, report['production_rom_sha256'])
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"Passed {sum(g['battles'] for g in measured.values())} entries against Polished Crystal.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--anticipation', action='store_true', help='Check ordinary and inverse Anticipation messages.')
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve(), args.anticipation)
