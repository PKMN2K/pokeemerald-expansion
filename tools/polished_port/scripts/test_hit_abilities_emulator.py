#!/usr/bin/env python3
"""Replay post-hit ability rolls and their outcomes on the Johto build."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import tempfile

import hit_abilities as cases
from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
from test_action_interrupts_emulator import press_trial
from test_johto_demo_emulator import A, Game
from trainer_pivot_cases import wait_for_action_menu
from trainer_transform_cases import select_next_move


def link(directory, groups):
    code = (ROOT / 'tools/polished_port/tests/hit_abilities_fixture.c').read_text()
    trials, ends = [], []
    for _, group in groups:
        assert len(group) < 512
        for _, t in group:
            item = {'pads': 'PROTECTIVE_PADS', 'goggles': 'SAFETY_GOGGLES'}.get(t.setup, 'NONE')
            sub = {'substitute': 100, 'broken': 1}.get(t.setup, 0)
            fields = ', '.join(map(str, (int(t.trainer), t.first, t.second, t.spore,
                                         3 if t.setup == 'both_fail_first' else 2, sub,
                                         int(t.setup == 'protect'), int(t.setup == 'last_pp'), int(t.setup == 'same_gender'),
                                         int(t.setup == 'knockout'))))
            trials.append(f'{{MOVE_{t.move}, ABILITY_{t.user}, ABILITY_{t.target}, ITEM_{item}, TYPE_{t.immune_type}, {fields}}}')
        ends.append(len(trials))
    code = code.replace('/* TRIALS */', ',\n'.join(trials)).replace('/* GROUP ENDS */', ', '.join(map(str, ends)))
    return compile_probe(ROOT, directory, code, wrap=('PolishedEffectSporeByte', 'PolishedHitAbilityChance',
                         'PolishedSleepTurns', 'DoAttackCanceler', 'AbilityBattleEffects', 'BtlController_EmitChooseAction'))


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
            if trial.setup == 'knockout':
                for _ in range(600):
                    if number('gHitComplete'):
                        break
                    game.press(A, 12)
                else:
                    raise AssertionError((name, key, 'post-hit checkpoint'))
            else:
                wait_for_action_menu(game, (name, key, 'return'))
            count = number('gHitCount')
            assert count <= 8, (name, key, count)
            events = game.read(game.sym['gHitEvents'], 2 * count) if count else []
            kinds = ('choice', 'sleep', *cases.ABILITIES)
            draws = [[kinds[k], b] for k, b in zip(events[::2], events[1::2], strict=True)]
            row = dict(draws=draws, user=game.u32(game.sym['gHitUserStatus']), target=game.u32(game.sym['gHitTargetStatus']),
                       attracted=bool(number('gHitAttracted')), disabled=bool(number('gHitDisabled')),
                       pp=number('gHitPP'), hit=('target', 'sub', 'miss', 'knockout')[number('gHitResult')])
            assert number('gHitComplete') == 1 and not number('gHitErrors'), (name, key, trial, row, number('gHitErrors'))
            assert row == cases.expected(trial), (name, key, trial, row, cases.expected(trial))
            rows.append((key, row))
        print(f'Passed {len(rows)} GBA post-hit checks for {name}.', flush=True)
        return cases.pack(name, rows)
    finally:
        game.close()


def run(driver, output):
    groups = list(cases.groups())
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='hit-abilities-') as tmp:
        directory = Path(tmp)
        elf = link(directory, groups)
        with ThreadPoolExecutor(max_workers=len(groups)) as pool:
            jobs = {}
            for i, group in enumerate(groups):
                folder = directory / group[0]
                folder.mkdir()
                jobs[group[0]] = pool.submit(play_group, driver, elf, folder, i, group, output)
            measured = {key: job.result() for key, job in jobs.items()}
    assert measured == json.loads(cases.REFERENCE.read_text())['groups'], 'Hit ability rolls differ from the pinned release'
    rom = ROOT / 'pokeemerald-johto-demo.gba'
    report = dict(source_commit=PIN, production_rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest(), groups=measured)
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"Passed {sum(group['turns'] for group in measured.values())} post-hit checks against Polished Crystal.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve())
