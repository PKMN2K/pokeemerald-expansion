#!/usr/bin/env python3
"""Compare Johto's reward opcode to the release and save the new-game settings through Flash."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import tempfile

from audit_moves_machines import compile_probe
from build_experience_awards import FIXTURE, PIN, ROOT, award_cases, effort_cases, normalization_cases
import build_battle_settlements as settlements
import test_elm_battle_emulator as elm
from test_johto_demo_emulator import Game, A, DOWN, LEFT, RIGHT, START
from test_new_bark_emulator import continue_game, save_game
from test_new_bark_intro_emulator import layout, task_active

FLAGS = ('SCALED_EXP', 'NO_EXP', 'TRADED_AS_OT', 'DEFER_EVOLUTION', 'CLASSIC_CATEGORIES', 'AFFECTION',
         'ALL_EVS', 'NO_EV_STATS')


def replay_awards(driver, output):
    data = json.loads(FIXTURE.read_text())
    cases = list(award_cases())
    rows = []
    for case, expected in zip(cases, data['awards'], strict=True):
        values = [case.species, *map(str, map(int, case[1:])), *map(str, expected)]
        rows.append('    {' + ', '.join(values) + '},')
    effort = list(effort_cases())
    effort_rows = []
    for case, expected in zip(effort, data['effort'], strict=True):
        stats = [case.before, expected[:6], expected[6:]]
        fields = [case.species, 'ITEM_' + case.item, str(case.mode), str(case.pokerus),
                  *('{' + ', '.join(map(str, values)) + '}' for values in stats)]
        effort_rows.append('    {' + ', '.join(fields) + '},')
    imports = []
    for (mode, hp, before), expected in zip(normalization_cases(), data['normalization'], strict=True):
        fields = [str(mode), str(hp), '{' + ', '.join(map(str, before)) + '}',
                  '{' + ', '.join(map(str, expected[:6])) + '}', str(expected[6])]
        imports.append('    {' + ', '.join(fields) + '},')
    template = (ROOT / 'tools/polished_port/tests/experience_awards_fixture.c').read_text()
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        code = template.replace('/* AWARD CASES */', '\n'.join(rows))
        code = code.replace('/* EFFORT CASES */', '\n'.join(effort_rows))
        code = code.replace('/* IMPORT CASES */', '\n'.join(imports))
        species_rows = [f'{{{species}, {group}}}' for species, group in data['growth_groups'].items()]
        code = code.replace('/* GROWTH SPECIES */', ',\n'.join(species_rows))
        code = code.replace('/* GROWTH CURVES */', ',\n'.join('{' + ','.join(map(str, curve)) + '}'
                                                           for curve in data['growth_curves']))
        elf = compile_probe(ROOT, directory, code)
        game = Game(driver, elf, elf, output, directory)
        try:
            for _ in range(320):
                game.frames(120)
                state, *actual = struct.unpack('<4I', game.read(game.sym['gAwardState'], 16))
                index = game.u32(game.sym['gAwardIndex'])
                if state == 3:
                    assert index == len(cases)
                    growth = game.u32(game.sym['gGrowthChecks'])
                    bounds = game.u32(game.sym['gGrowthBounds'])
                    assert (growth, bounds) == (39100, 796), (growth, bounds)
                    assert game.u32(game.sym['gEffortIndex']) == len(effort)
                    assert game.u32(game.sym['gImportIndex']) == len(imports)
                    consumers = list(struct.unpack('<3I', game.read(game.sym['gEVConsumers'], 12)))
                    assert consumers == [18, 9, 1296]
                    return len(cases), growth, bounds, len(effort), len(imports), consumers
                if state == 7:
                    raise ValueError(('EV vitamins, Tyrogue or rentals', struct.unpack('<3I', game.read(game.sym['gEVConsumers'], 12))))
                if state == 6:
                    raise ValueError(('party EV restore', game.u32(game.sym['gImportIndex']), actual))
                if state == 5:
                    index = game.u32(game.sym['gEffortIndex'])
                    raise ValueError(('EV or stat bonus', index, effort[index], data['effort'][index], actual))
                if state == 4:
                    raise ValueError(('growth mismatch', actual))
                if state == 2:
                    raise ValueError((index, cases[index], 'expected', data['awards'][index], 'got', actual))
            raise RuntimeError(f'Reward comparison stopped at {index} in state {state}')
        finally:
            game.close()


def replay_settlements(driver, output):
    data = json.loads(settlements.FIXTURE.read_text())
    teams, losses = settlements.teams(), list(settlements.losses())
    count = 17 * len(teams) + len(losses)
    code = (ROOT / 'tools/polished_port/tests/battle_settlements_fixture.c').read_text()
    code = code.replace('/* TRAINERS */', ',\n'.join(team[0] for team in teams))
    classes, roster = settlements.roster()
    boss_by_class = dict(zip(classes, data['boss_classes'], strict=True))
    code = code.replace('/* BOSS CASES */', ',\n'.join(f'{{{r["key"]}, {boss_by_class[r["cls"]]}}}' for r in roster))
    code = code.replace('/* BATCH */', str(settlements.BATCH))
    for token, rows in [('ACCOUNTS', settlements.ACCOUNTS), ('LOSSES', losses)]:
        code = code.replace('/* ' + token + ' */', ',\n'.join(
            '{' + ','.join(map(str, row)) + '}' for row in rows))
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        elf = compile_probe(ROOT, directory, code)
        game = Game(driver, elf, elf, output, directory)
        try:
            for chunk, digest in enumerate(data['sha256']):
                for _ in range(100):
                    game.frames(12, A if chunk & 1 else 0)
                    if game.u32(game.sym['gSettlementChunk']) == chunk + 1:
                        break
                else:
                    raise RuntimeError(f'Settlement batch {chunk} did not finish')
                if chunk == 0:
                    failed = game.u32(game.sym['gBossFailed'])
                    if failed:
                        raise ValueError(('boss friendship', roster[failed - 1]['key']))
                    boss_checks = game.u32(game.sym['gBossChecks'])
                    assert boss_checks == 3 * len(roster)
                first = chunk * settlements.BATCH
                n = min(settlements.BATCH, count - first)
                records = game.read(game.sym['gSettlementRows'], 16 * n)
                if hashlib.sha256(records).hexdigest() != digest:
                    (output / f'settlements-{first}.bin').write_bytes(records)
                    raise AssertionError(f'Prize or loss mismatch at records {first} through {first + n - 1}')
        finally:
            game.close()
    return {'trainer_teams': len(teams), 'badge_counts': 17, 'trainer_prizes': 17 * len(teams),
            'whiteouts': len(losses), 'boss_friendship_checks': boss_checks, 'fixture_sha256': hashlib.sha256(settlements.FIXTURE.read_bytes()).hexdigest()}


def saved_options(game):
    definitions = (ROOT / 'include/constants/flags.h').read_text()
    flags = game.u32(game.sym['gSaveBlock1Ptr']) + layout()['flags']
    active = []
    for flag in FLAGS:
        number = int(re.search(r'^#define FLAG_POLISHED_' + flag + r'\s+(0x[0-9a-fA-F]+)$', definitions, re.M)[1], 16)
        if game.read(flags + number // 8, 1)[0] & (1 << (number % 8)):
            active.append(flag)
    return active


def menu_and_flash(driver, output, mode):
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        # mGBA puts the save next to the game. Each new-game case gets its own Flash.
        rom = directory / 'johto.gba'
        rom.write_bytes((ROOT / 'pokeemerald-johto-demo.gba').read_bytes())
        game = Game(driver, rom, ROOT / 'pokeemerald-johto-demo.elf', output, directory)
        try:
            game.frames(1400)
            for key in [START] + [A] * 8:
                game.press(key, 220)
                if task_active(game, 'Task_InitialOptionsInput'):
                    break
            else:
                raise AssertionError('New Game did not open Initial battle options')
            if mode:
                game.press(DOWN)
                game.press(RIGHT if mode == 1 else LEFT)
                for _ in range(4):
                    game.press(DOWN)
                    game.press(A)
                game.press(DOWN)
                game.press(LEFT if mode == 1 else RIGHT)
            game.press(START, 450)
            assert game.position() == (6, 8) and game.map_number()[1] == 0
            expected = [] if not mode else [FLAGS[mode - 1], *FLAGS[2:6], FLAGS[5 + mode]]
            assert saved_options(game) == expected, ('new game', mode, saved_options(game), expected)
            save_game(game)
            continue_game(game)
            assert saved_options(game) == expected, ('Continue', mode, saved_options(game), expected)
            return expected
        finally:
            game.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    driver, output = args.driver.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    count, growth, bounds, effort, imports, consumers = replay_awards(driver, output)
    print(f'PASS {count} cartridge awards, {growth} growth thresholds and {bounds} level boundaries, {effort} EV and stat bonuses, {imports} party restores', flush=True)
    money = replay_settlements(driver, output)
    print(f"PASS {money['trainer_prizes']} original trainer prizes and {money['whiteouts']} whiteouts", flush=True)
    options = {}
    for mode, name in enumerate(('old', 'new', 'no')):
        options[name] = menu_and_flash(driver, output, mode)
    lab = elm.replay(driver, output)
    print('PASS four Elm teams, both gifts, pocket limits and Flash recovery', flush=True)
    record = dict(elm=lab, source_commit=PIN, species_forms=391, awards=count, effort_cases=effort, restored_parties=imports, ev_consumers=dict(zip(("vitamins", "tyrogue", "rentals"), consumers)), growth_thresholds=growth, level_boundaries=bounds, flash_options=options, settlements=money,
                  release_fixture_sha256=hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
                  production_rom_sha256=hashlib.sha256((ROOT / 'pokeemerald-johto-demo.gba').read_bytes()).hexdigest())
    (output / 'report.json').write_text(json.dumps(record, indent=2) + '\n')
    print('PASS all three experience choices after Save, reset and Continue')


if __name__ == '__main__':
    main()
