#!/usr/bin/env python3
"""Replay held-item and Stench flinches on the Johto build."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import tempfile

import post_hit_flinch as cases
from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
from test_action_interrupts_emulator import press_trial
from test_johto_demo_emulator import A, Game
from trainer_pivot_cases import wait_for_action_menu
from trainer_transform_cases import select_next_move


def link(directory, groups):
    code = (ROOT / 'tools/polished_port/tests/post_hit_flinch_fixture.c').read_text()
    trials, ends = [], []
    for _, group in groups:
        assert len(group) < 512
        for _, t in group:
            move = cases.HITS[t.move]['target_move']
            first = ', '.join(str(rolls[0]) for rolls in t.rolls)
            second = t.rolls[0][1] if len(t.rolls[0]) > 1 else 0
            fields = ', '.join(map(str, (second, t.sub_hp, int(t.trainer), int(t.setup == 'late'),
                                         int(t.setup == 'protect'), int(t.setup == 'attacker_ko'), int(t.setup == 'target_ko'))))
            trials.append(f'{{{move}, ABILITY_{t.actor_ability}, ABILITY_{t.target_ability}, '
                          f'ITEM_{t.actor_item or "NONE"}, ITEM_{t.target_item or "NONE"}, {{{first}}}, {fields}}}')
        ends.append(len(trials))
    code = code.replace('/* TRIALS */', ',\n'.join(trials)).replace('/* GROUP ENDS */', ', '.join(map(str, ends)))
    return compile_probe(ROOT, directory, code, wrap=('PolishedEffectChance', 'TryPolishedPostHitFlinch',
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
            if trial.knockout:
                for _ in range(600):
                    if number('gFlinchComplete'):
                        break
                    game.press(A, 12)
                else:
                    raise AssertionError((name, key, 'post-hit checkpoint'))
            else:
                wait_for_action_menu(game, (name, key, 'return'))
            count = number('gFlinchCount')
            assert count <= 5, (name, key, count)
            events = game.read(game.sym['gFlinchEvents'], 6 * count) if count else []
            draws = []
            for i in range(0, len(events), 6):
                chance, passed, size = events[i:i + 3]
                assert 1 <= size <= 3, (name, key, events)
                draws.append([chance, list(events[i + 3:i + 3 + size]), bool(passed)])
            row = dict(draws=draws, hit=('target', 'sub', 'miss')[number('gFlinchHit')],
                       actor_pp=number('gFlinchActorPP'), target_pp=number('gFlinchTargetPP'),
                       speed=number('gFlinchSpeed'), recoil=bool(number('gFlinchRecoil')),
                       pending=bool(number('gFlinchPending')))
            assert number('gFlinchComplete') == 1 and not number('gFlinchErrors'), (name, key, row, number('gFlinchErrors'))
            assert row == cases.expected(trial), (name, key, trial, row, cases.expected(trial))
            rows.append((key, row))
        print(f'Passed {len(rows)} GBA direct flinch checks for {name}.', flush=True)
        return cases.pack(name, rows)
    finally:
        game.close()


def run(driver, output):
    groups = list(cases.groups())
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='post-hit-flinch-') as tmp:
        directory = Path(tmp)
        elf = link(directory, groups)
        with ThreadPoolExecutor(max_workers=len(groups)) as pool:
            jobs = {}
            for i, group in enumerate(groups):
                folder = directory / group[0]
                folder.mkdir()
                jobs[group[0]] = pool.submit(play_group, driver, elf, folder, i, group, output)
            measured = {key: job.result() for key, job in jobs.items()}
    assert measured == json.loads(cases.REFERENCE.read_text())['groups'], 'Post-hit flinches differ from the pinned release'
    rom = ROOT / 'pokeemerald-johto-demo.gba'
    report = dict(source_commit=PIN, production_rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest(), groups=measured)
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"Passed {sum(group['turns'] for group in measured.values())} direct flinch checks against Polished Crystal.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve())
