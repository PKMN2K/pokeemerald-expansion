#!/usr/bin/env python3
"""Replay move-inflicted confusion through the next Fight menu on the Johto build."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import tempfile

import confusion_duration as cases
from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
from test_action_interrupts_emulator import press_trial
from test_johto_demo_emulator import Game
from test_short_sleep_talk_emulator import turn_messages
from trainer_pivot_cases import release_move_records, wait_for_action_menu
from trainer_transform_cases import select_next_move

MESSAGES = dict(used='USEDMOVE', confused='PKMNWASCONFUSED', already='PKMNALREADYCONFUSED',
                unaffected='POLISHED_DOESNT_AFFECT', safeguard='PKMNUSEDSAFEGUARD',
                native_prevention='PKMNPREVENTSCONFUSIONWITH')


def link(directory, groups):
    targets = {r['source_move']: r['target_move'] for r in release_move_records()}
    code = (ROOT / 'tools/polished_port/tests/confusion_duration_fixture.c').read_text()
    trials, ends = [], []
    for _, group in groups:
        for _, t in group:
            trials.append(f'{{{targets[t.move]}, SETUP_{t.setup.upper()}, {int(t.trainer)}, {int(t.scenes)}, {t.byte}}}')
        ends.append(len(trials))
    code = code.replace('/* TRIALS */', ',\n'.join(trials)).replace('/* GROUP ENDS */', ', '.join(map(str, ends)))
    code = code.replace('/* MESSAGE IDS */', ', '.join('STRINGID_' + name for name in MESSAGES.values()))
    return compile_probe(ROOT, directory, code, wrap=('PolishedRampageOrConfusionTurns', 'PolishedEffectChance',
                         'DoAttackCanceler', 'BtlController_EmitChooseAction', 'BtlController_EmitPrintString',
                         'BtlController_EmitMoveAnimation', 'LaunchStatusAnimation', 'CreateAbilityPopUp'))


def play_group(driver, elf, directory, group_index, group, output):
    name, trials = group
    game = Game(driver, elf, elf, output, directory)

    def number(symbol):
        return game.read(game.sym[symbol], 1)[0]

    try:
        game.frames(160)
        game.press(group_index + 1)
        game.snapshot('group')
        rows = []
        for n, (key, trial) in enumerate(trials, 1):
            game.restore('group')
            press_trial(game, n)
            wait_for_action_menu(game, (name, key))
            select_next_move(game, 0)
            messages = turn_messages(game, (name, key))
            assert number('gConfuseComplete') == 1 and not number('gConfuseErrors'), (name, key, messages)
            count = number('gConfuseEventCount')
            assert 0 < count <= 16, (name, key, count)
            events = []
            for kind, value in struct.iter_unpack('BB', game.read(game.sym['gConfuseEvents'], count * 2)):
                if kind == 0:
                    events.append(['duration', value])
                elif kind in (1, 2, 3):
                    events.append(('move', 'animation', 'own_tempo')[kind - 1])
                else:
                    assert kind == 4 and value < len(MESSAGES), (name, key, kind, value)
                    events.append(tuple(MESSAGES)[value])
            confused, pp, hit, attack = game.read(game.sym['gConfuseState'], 4)
            row = dict(events=events, confused=confused, pp=pp, hit=bool(hit), attack=attack)
            assert row == cases.expected(trial), (name, key, row, cases.expected(trial), messages)
            target = 'slowbro' if trial.trainer else 'the opposing stantler'
            for event, msg in [('confused', f'{target} became confused!'), ('already', f'{target} is already confused!'),
                               ('unaffected', f"it doesn’t affect {target}!"),
                               ('safeguard', f'{target} is protected by safeguard!')]:
                assert (msg in messages) == (event in events), (name, key, msg, messages)
            rows.append((key, row))
        print(f'Passed {len(rows)} GBA confusion turns for {name}.', flush=True)
        return cases.pack(name, rows)
    finally:
        game.close()


def run(driver, output):
    groups = list(cases.groups())
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='confusion-duration-') as tmp:
        directory = Path(tmp)
        elf = link(directory, groups)
        with ThreadPoolExecutor(max_workers=len(groups)) as pool:
            jobs = {}
            for i, group in enumerate(groups):
                folder = directory / group[0]
                folder.mkdir()
                jobs[group[0]] = pool.submit(play_group, driver, elf, folder, i, group, output)
            measured = {key: job.result() for key, job in jobs.items()}
    reference = json.loads(cases.REFERENCE.read_text())
    assert measured == reference['groups'], 'Confusion results differ from the pinned release'
    rom = ROOT / 'pokeemerald-johto-demo.gba'
    report = dict(source_commit=PIN, production_rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest(), groups=measured)
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"Passed {sum(group['battles'] for group in measured.values())} confusion turns against Polished Crystal.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve())
