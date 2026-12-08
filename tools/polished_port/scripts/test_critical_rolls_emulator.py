#!/usr/bin/env python3
"""Compare per-strike critical checks, messages and evolution credit with the release."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import tempfile

import critical_rolls
import damage_rolls
from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
from test_action_interrupts_emulator import press_trial
from test_johto_demo_emulator import Game
from trainer_pivot_cases import wait_for_action_menu
from trainer_transform_cases import select_next_move


def link(directory, groups):
    code = (ROOT / 'tools/polished_port/tests/critical_rolls_fixture.c').read_text()
    trials, ends = [], []
    for _, group in groups:
        assert len(group) < 512
        for _, t in group:
            move = critical_rolls.MOVES[t.move]['target_move']
            first = ', '.join(str(seq[0]) for seq in t.inputs)
            second = ', '.join(str(seq[1] if len(seq) > 1 else 0) for seq in t.inputs)
            flags = (t.trainer, t.affection, t.focus, t.setup in ('protect', 'protect_immune'), t.setup == 'immune',
                     t.setup == 'flinch', t.setup == 'substitute', t.setup == 'accuracy',
                     t.setup == 'flying', t.setup == 'underground')
            friendship = {'below': 254, 'zero_power': 0}.get(t.setup, 255)
            variation = '{}'
            if t.variation is not None:
                attack, defense, user, target, hp = damage_rolls.parameters(t)
                inputs = damage_rolls.inputs(t)
                start = ', '.join(str(seq[0]) for seq in inputs)
                retry = ', '.join(str(seq[1] if len(seq) > 1 else 0) for seq in inputs)
                variation = f'{{{attack}, {defense}, TYPE_{user}, TYPE_{target}, {hp}, {damage_rolls.target_hp(t)}, {{{start}}}, {{{retry}}}}}'
            trials.append(f'{{{move}, ABILITY_{t.actor_ability}, ABILITY_{t.target_ability}, ITEM_{t.item}, '
                          f'{{{first}}}, {{{second}}}, {friendship}, '
                          + ', '.join(str(int(flag)) for flag in flags) + ', ' + variation + '}')
        ends.append(len(trials))
    code = code.replace('/* TRIALS */', ',\n'.join(trials)).replace('/* GROUP ENDS */', ', '.join(map(str, ends)))
    return compile_probe(ROOT, directory, code, wrap=('PolishedCriticalChance', 'PolishedDamageVariation', 'CalculateMoveDamage', 'RandomWeightedArray',
                         'DoAttackCanceler', 'BtlController_EmitChooseAction', 'BtlController_EmitPrintString'))


def play_group(driver, elf, directory, group_index, group, output, cases=critical_rolls):
    name, trials = group
    game = Game(driver, elf, elf, output, directory)

    def number(symbol):
        return game.read(game.sym['gCrit' + symbol], 1)[0]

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
            count, strikes = number('Draws'), number('Strikes')
            assert count <= 5 and strikes <= 5, (name, key, count, strikes)
            events = game.read(game.sym['gCritEvents'], 6 * count) if count else []
            draws = []
            for i in range(0, len(events), 6):
                threshold, passed, size = events[i:i + 3]
                assert 1 <= size <= 3, (name, key, events)
                draws.append([threshold, list(events[i + 3:i + 3 + size]), bool(passed)])
            if cases is damage_rolls:
                rolls = number('Rolls')
                assert rolls <= 5, (name, key, rolls)
                raw = game.read(game.sym['gCritVariation'], rolls * 9) if rolls else b''
                variation = []
                for prior, before, after, size, seq in struct.iter_unpack('<BHHB3s', raw):
                    assert 1 <= size <= 3, (name, key, size)
                    variation.append([prior, before, list(seq[:size]), after])
                damage = list(struct.unpack(f'<{strikes}H', game.read(game.sym['gCritDamage'], strikes * 2))) if strikes else []
                row = dict(critical=draws, variation=variation, damage=damage, messages=number('Messages'),
                           counter=number('Counter'), target=int.from_bytes(game.read(game.sym['gCritTargetLoss'], 2), 'little'), substitute=number('SubLoss'),
                           pp=[number('ActorPP'), number('TargetPP')])
                assert number('Complete') == 1 and not number('Errors'), (name, key, row, number('Errors'))
                damage_rolls.check(trial, row)
                rows.append((key, row))
                continue
            flags = list(map(bool, game.read(game.sym['gCritFlags'], strikes))) if strikes else []
            row = dict(draws=draws, critical=flags, messages=number('Messages'), counter=number('Counter'),
                       hit=('target', 'sub', 'miss')[number('Hit')], actor_pp=number('ActorPP'), target_pp=number('TargetPP'))
            assert number('Complete') == 1 and not number('Errors'), (name, key, row, number('Errors'))
            assert row == cases.expected(trial), (name, key, trial, row, cases.expected(trial))
            rows.append((key, row))
        print(f'Passed {len(rows)} GBA checks for {cases.__name__}/{name}.', flush=True)
        return cases.pack(name, rows)
    finally:
        game.close()


def run(driver, output, cases=critical_rolls):
    groups = list(cases.groups())
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='critical-rolls-') as tmp:
        directory = Path(tmp)
        elf = link(directory, groups)
        with ThreadPoolExecutor(max_workers=len(groups)) as pool:
            jobs = {}
            for i, group in enumerate(groups):
                folder = directory / group[0]
                folder.mkdir()
                jobs[group[0]] = pool.submit(play_group, driver, elf, folder, i, group, output, cases)
            measured = {key: job.result() for key, job in jobs.items()}
    release = json.loads(cases.REFERENCE.read_text())['groups']
    assert measured == release, [name for name, result in measured.items() if release.get(name) != result]
    rom = ROOT / 'pokeemerald-johto-demo.gba'
    report = dict(source_commit=PIN, production_rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest(), groups=measured)
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"Passed {sum(group['turns'] for group in measured.values())} {cases.__name__} checks against Polished Crystal.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--damage-rolls', action='store_true', help='Compare the damage roll and HP on each strike.')
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve(), damage_rolls if args.damage_rolls else critical_rolls)
