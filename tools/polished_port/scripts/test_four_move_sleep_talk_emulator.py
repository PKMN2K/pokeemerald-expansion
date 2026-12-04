#!/usr/bin/env python3
"""Compare full Sleep Talk move lists and resulting trainer turns with Polished Crystal v3.2.3."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import tempfile

from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
import four_move_sleep_talk as cases
from test_johto_demo_emulator import LEFT, RIGHT, Game
from test_three_move_sleep_talk_emulator import play_turn
from three_move_sleep_talk import name
from trainer_pivot_cases import release_move_records


def check_groups(game, partners, reference):
    observed = {}
    group = game.sym['gFourTalkGroup']

    def wait_for_group(number, keys=0):
        for _ in range(100):
            if game.u32(group) == number:
                return
            game.frames(10, keys)
        raise AssertionError(('group did not finish', number, game.u32(group)))

    wait_for_group(1)
    for index, (key, inputs) in enumerate(cases.groups(partners), 1):
        expected = bytes(cases.packed_result(*row) for row in inputs)
        result = game.read(game.sym['gFourTalkRow'], len(expected))
        assert game.u32(game.sym['gFourTalkErrors']) == 0, (key, 'move eligibility, draw count or fallback')
        assert result == expected, (key, next(i for i, pair in enumerate(zip(result, expected)) if pair[0] != pair[1]))
        observed[key] = cases.digest(result)
        assert observed[key] == reference[key], (key, 'cartridge results')
        wait_for_group(index + 1, RIGHT if index & 1 else LEFT)
    game.frames(2)
    return observed


def run(driver, output):
    release = json.loads(cases.REFERENCE.read_text())
    records = release_move_records()
    targets = {row['source_move']: row['target_move'] for row in records}
    code = (ROOT/'tools/polished_port/tests/four_move_sleep_talk_fixture.c').read_text()
    code = code.replace('/* PARTNERS */', ', '.join(targets.values()))
    code = code.replace('/* LAYOUTS */', ', '.join('{' + ', '.join(map(str, layout)) + '}' for layout in cases.LAYOUTS))
    trials = []
    for trial, trainer, first in cases.BATTLES:
        moves, draws = cases.TRIALS[trial]
        params = (int(trainer), int(first), draws[0] if draws else 0, int(draws == (255, 1)), cases.DISABLED_SLOT.get(trial, 0))
        trials.append('{{' + ', '.join(targets[m] for m in moves) + '}, ' + ', '.join(map(str, params)) + '}')
    code = code.replace('/* TRIALS */', ',\n'.join(trials))
    output.mkdir(parents=True, exist_ok=True)
    contexts = {}
    with tempfile.TemporaryDirectory(prefix='four-move-sleep-talk-') as tmp:
        directory = Path(tmp)
        elf = compile_probe(ROOT, directory, code, wrap=('TryPolishedSleepTalk', 'BtlController_EmitChooseAction', 'PrepareStringBattle'))
        game = Game(driver, elf, elf, output, directory)
        try:
            groups = check_groups(game, list(targets), release['groups'])
            print('Verified all 77,280 slot selections and their random draw counts.', flush=True)
            layout = struct.unpack('<7I', game.read(game.sym['gFourTalkLayout'], 28))
            ids = dict(zip(struct.unpack('<255H', game.read(game.sym['gFourTalkMoveIds'], 510)), targets))
            ids[0] = 'NONE'
            game.snapshot('sleep-talk-start')
            for index, (trial, trainer, first) in enumerate(cases.BATTLES, 1):
                key = name(trial, trainer, first)
                contexts[key] = play_turn(game, index, trial, trainer, first, release['contexts'][key], ids,
                                          layout, cases.TRIALS[trial][0], 'gFourTalk')
        finally:
            game.close()
    report = dict(source_commit=PIN, production_rom_sha256=hashlib.sha256((ROOT/'pokeemerald-johto-demo.gba').read_bytes()).hexdigest(),
                  groups=groups, contexts=contexts)
    (output/'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'Passed 77,280 four-slot selections and {len(contexts)} live Sleep Talk turns.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve())
