#!/usr/bin/env python3
"""Compare production confusion damage and self-hit HP writes with the pinned cartridge."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import tempfile

import confusion_damage as cases
from action_interrupt_cases import Trial
from build_pokemon_learnsets import PIN, ROOT
from test_action_interrupts_emulator import link, press_trial
from test_johto_demo_emulator import A, Game
from trainer_pivot_cases import release_move_records, wait_for_action_menu
from trainer_transform_cases import select_next_move


def fixture(groups):
    code = (ROOT / 'tools/polished_port/tests/confusion_damage_fixture.h').read_text()
    profiles = []
    for p in cases.PROFILES.values():
        values = (p.level, p.attack_stage, p.defense_stage, p.attack, p.defense, p.hp, p.max_hp, 'ABILITY_' + p.ability,
                  'ITEM_' + p.item, int(p.burn), int(p.endure))
        profiles.append('{' + ', '.join(map(str, values)) + '}')
    names = list(cases.PROFILES)
    indices = [str(names.index(t.damage_profile)) for _, group in groups for _, t in group]
    return code.replace('/* DAMAGE PROFILES */', ',\n'.join(profiles)).replace('/* PROFILE INDICES */', ', '.join(indices))


def play(driver, elf, directory, group_index, group, targets):
    name, trials = group
    directory.mkdir()
    game = Game(driver, elf, elf, directory, directory)

    def byte(symbol):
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
            if name == 'vectors':
                count = game.u32(game.sym['gConfusionVectorCount'])
                assert count == 8112 and game.u32(game.sym['gConfusionVectorOutOfRange']) == 0, (key, count)
                base = game.sym['gConfusionVectorDamage']
                raw = b''.join(game.read(base + offset, min(4096, count * 2 - offset))
                               for offset in range(0, count * 2, 4096))
                rows.append((key, cases.vector_record(struct.unpack(f'<{count}H', raw))))
                continue

            select_next_move(game, 0)
            addr = game.sym['gConfusionDamageWrite']
            for _ in range(700):
                if game.u32(addr + 4):
                    break
                game.press(A, 6)
            else:
                raise AssertionError((name, key, 'self-hit HP write'))
            calc, written, raw, before, after, sent, other_lost, sub_hp, kept, pp, matched = struct.unpack('<11I', game.read(addr, 44))
            assert (calc, written, kept, matched) == (1, 1, 1, 1) and sent == after, (name, key, calc, written, kept, matched, sent, after)
            chosen = int.from_bytes(game.read(game.sym['gInterruptChosen'], 2), 'little')
            assert targets[trial.move] == chosen, (name, key, 'chosen move', chosen)
            assert byte('gInterruptCheckCount') == 1 and byte('gInterruptUseCount') == 0, (name, key, 'draw or announcement count')
            tag, roll = game.read(game.sym['gInterruptChecks'], 2)
            assert tag == 0, (name, key, 'wrong RNG tag', tag)
            if name == 'controls':
                first = game.read(game.sym['gInterruptSeen'], 1)[0]
                assert first == int(trial.trainer == trial.first), (name, key, 'turn order', first)
            state = dict(damage=raw, hp_before=before, hp_after=after, target_hp_lost=other_lost,
                         substitute_hp=sub_hp, item=cases.PROFILES[trial.damage_profile].item, pp=pp, rolls=[roll])
            assert state == cases.expected_turn(trial, raw), (name, key, state)
            rows.append((key, state))
        if name == 'vectors':
            print('Measured 8,112 damage values for each battler in the production battle engine.', flush=True)
            return dict(rows)
        print(f'Passed {len(rows)} HP writes for {name}.', flush=True)
        return cases.pack(name, rows)
    finally:
        game.close()


def run(driver, output):
    moves = {r['source_move']: r['target_move'] for r in release_move_records()}
    groups = [('vectors', [('player', Trial()), ('trainer', Trial(trainer=True))]), *cases.groups(moves)]
    with tempfile.TemporaryDirectory(prefix='confusion-damage-') as tmp:
        directory = Path(tmp)
        elf = link(directory, groups, moves, damage_fixture=fixture(groups))
        # Read the build's compiled expansion IDs; the cartridge uses its own byte IDs.
        game = Game(driver, elf, elf, directory, directory)
        try:
            targets = dict(zip(moves, struct.unpack('<255H', game.read(game.sym['gInterruptMoveIds'], 510)), strict=True))
        finally:
            game.close()
        with ThreadPoolExecutor(max_workers=len(groups)) as pool:
            jobs = {name: pool.submit(play, driver, elf, directory / name, i, (name, trials), targets)
                    for i, (name, trials) in enumerate(groups)}
            data = {name: task.result() for name, task in jobs.items()}
    rom_hash = hashlib.sha256((ROOT / 'pokeemerald-johto-demo.gba').read_bytes()).hexdigest()
    report = dict(source_commit=PIN, production_rom_sha256=rom_hash, vectors=data.pop('vectors'), groups=data)
    cases.verify(report, moves, rom_hash, PIN)
    output.mkdir(parents=True, exist_ok=True)
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'Passed {sum(len(trials) for _, trials in groups[1:])} cartridge/GBA confusion self-hits.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve())
