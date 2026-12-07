#!/usr/bin/env python3
"""Replay sleep duration, rejected draws and completed turns against the release."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import tempfile

import sleep_duration_cases as cases
from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
from test_action_interrupts_emulator import press_trial
from test_johto_demo_emulator import Game
from test_short_sleep_talk_emulator import turn_messages
from trainer_pivot_cases import release_move_records, wait_for_action_menu
from trainer_transform_cases import select_next_move


def link(directory, groups):
    targets = {r['source_move']: r['target_move'] for r in release_move_records()}
    code = (ROOT / 'tools/polished_port/tests/sleep_duration_fixture.c').read_text()
    trials, ends = [], []
    for _, group in groups:
        for _, t in group:
            byte = t.rolls[0] if t.rolls else 0
            fields = (int(t.trainer), int(t.first), byte, t.rolls[-1] if t.rolls else 0, len(t.rolls))
            trials.append('{' + targets[t.move] + ', ' + ', '.join(map(str, fields)) + '}')
        ends.append(len(trials))
    code = code.replace('/* TRIALS */', ',\n'.join(trials)).replace('/* GROUP ENDS */', ', '.join(map(str, ends)))
    return compile_probe(ROOT, directory, code, wrap=('PolishedSleepTurns', 'PolishedEffectSporeByte', 'PolishedHitAbilityChance',
                        'DoAttackCanceler', 'BtlController_EmitChooseAction', 'BtlController_EmitSetMonData'))


def play_group(driver, elf, directory, index, group, output):
    source, trials = group
    game = Game(driver, elf, elf, output, directory)
    def number(name):
        return game.read(game.sym[name], 1)[0]
    def half(addr):
        return int.from_bytes(game.read(addr, 2), 'little')
    try:
        game.frames(160)
        game.press(index + 1)
        game.snapshot('sleep-group')
        size, hp, max_hp, pp, status = struct.unpack('<5I', game.read(game.sym['gSleepLayout'], 20))
        rows = []
        for n, (key, t) in enumerate(trials, 1):
            game.restore('sleep-group')
            press_trial(game, n)
            wait_for_action_menu(game, (source, key))
            base = game.sym['gBattleMons']
            actor, other = base + int(t.trainer) * size, base + int(not t.trainer) * size
            sleeper, awake = (other, actor) if t.targets_other else (actor, other)
            own_hp, other_hp = half(actor + hp), half(other + hp)
            assert not (game.u32(actor + status) or game.u32(other + status))
            assert game.read(actor + pp, 1) == game.read(other + pp, 1) == b'\x0a'
            select_next_move(game, 0)
            messages = turn_messages(game, (source, key))
            draws = number('gSleepDraws')
            order = list(game.read(game.sym['gSleepOrder'], 2))
            assert not number('gSleepErrors') and draws <= 3, (source, key, 'draws or move', draws, messages)
            assert number('gSleepOrderCount') == 2 and sorted(order) == [0, 1] and not game.u32(awake + status)
            state = dict(rolls=list(game.read(game.sym['gSleepBytes'], 3)[:draws]), stored=number('gSleepStored'),
                         remaining=game.u32(sleeper + status), actor_pp=game.read(actor + pp, 1)[0],
                         other_pp=game.read(other + pp, 1)[0], actor_first=order[0] == int(t.trainer),
                         contact_hit=half(other + hp) < other_hp, healed=own_hp < half(actor + hp) == half(actor + max_hp))
            assert state == cases.expected(t), (source, key, state, cases.expected(t), messages)
            rows.append((key, state))
        print(f'Passed {len(rows)} GBA sleep turns for {source}.', flush=True)
        return cases.pack(source, rows)
    finally:
        game.close()


def run(driver, output):
    reference = json.loads(cases.REFERENCE.read_text())
    groups = list(cases.groups())
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='sleep-duration-') as tmp:
        directory = Path(tmp)
        elf = link(directory, groups)
        with ThreadPoolExecutor(max_workers=len(groups)) as pool:
            jobs = {}
            for i, group in enumerate(groups):
                folder = directory / group[0]
                folder.mkdir()
                jobs[group[0]] = pool.submit(play_group, driver, elf, folder, i, group, output)
            measured = {key: job.result() for key, job in jobs.items()}
    assert measured == reference['groups'], 'Sleep duration differs from the pinned release'
    rom = ROOT / 'pokeemerald-johto-demo.gba'
    report = dict(source_commit=PIN, production_rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest(), groups=measured)
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'Passed {sum(len(rows) for _, rows in groups)} trainer turns against Polished Crystal.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve())
