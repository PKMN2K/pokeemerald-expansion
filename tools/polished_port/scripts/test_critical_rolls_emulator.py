#!/usr/bin/env python3
"""Compare Johto accuracy, critical and damage checks with the release."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import tempfile

import accuracy_rolls
import binding_rolls
import critical_rolls
import damage_rolls
import electric_absorption
import fire_grass_absorption
import bulletproof_turns
import soundproof_turns
import direct_attack_turns
import substitute_attacks
import screen_attacks
import water_absorption
import ground_accuracy
import ground_matchups
import magnitude_rolls
from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
from test_action_interrupts_emulator import press_trial
from test_johto_demo_emulator import A, Game
from trainer_pivot_cases import wait_for_action_menu
from trainer_transform_cases import select_next_move

ABSORPTION_CASES = (electric_absorption, water_absorption, fire_grass_absorption, bulletproof_turns, soundproof_turns)
ACCURACY_MATCHUPS = (ground_accuracy, direct_attack_turns, substitute_attacks, screen_attacks, *ABSORPTION_CASES)
MATCHUP_CASES = (ground_matchups, *ACCURACY_MATCHUPS)
HIT_CASES = (accuracy_rolls, magnitude_rolls, binding_rolls, *ACCURACY_MATCHUPS)


def link(directory, groups, cases=critical_rolls):
    code = (ROOT / 'tools/polished_port/tests/critical_rolls_fixture.c').read_text()
    trials, ends = [], []
    for _, group in groups:
        sweep = cases is binding_rolls and group[0][1].setup == 'sweep'
        if sweep:
            base = group[0][1]
            assert all(t == base._replace(byte=t.byte) for _, t in group)
            group = group[:1]
        assert len(group) < 512
        for _, t in group:
            move = critical_rolls.MOVES[t.move]['target_move']
            first = ', '.join(str(seq[0]) for seq in t.inputs)
            second = ', '.join(str(seq[1] if len(seq) > 1 else 0) for seq in t.inputs)
            sub_hp = 100 if t.setup in ('substitute', 'sub', 'sub_flying', 'sub_protect') else 0
            if cases is substitute_attacks:
                sub_hp = t.sub_hp
            binding = '{}'
            if cases is binding_rolls:
                sub_hp = t.sub_hp
                prior = critical_rolls.MOVES[t.prior_move]['target_move'] if t.prior else 'MOVE_NONE'
                binding = f'{{{prior}, ITEM_{t.target_item}, {t.prior}, {t.byte}, TRUE, {int(sweep)}}}'
            flags = (t.trainer, t.affection, t.focus, t.setup in ('protect', 'protect_immune', 'sub_protect'), t.setup == 'immune',
                     t.setup == 'flinch', sub_hp, t.setup == 'accuracy',
                     t.setup in ('flying', 'sub_flying'), t.setup == 'underground')
            friendship = {'below': 254, 'zero_power': 0}.get(t.setup, 255)
            hit = '{}'
            ground = '{}'
            if cases in MATCHUP_CASES:
                hidden = ground_accuracy.HIDDEN_TYPES[t.dv_bits] if t.move == 'HIDDEN_POWER' else 'NONE'
                ground = f'{{TRUE, {int(t.inverse)}, TYPE_{t.defenses[1]}, ITEM_{t.target_item}, {t.dv_bits}, TYPE_{hidden}}}'
            absorption = '{}'
            if cases in ABSORPTION_CASES:
                attack_stage = {'attack_plus_five': 5, 'attack_capped': 6}.get(t.setup, 0)
                absorption = (f'{{{cases.initial_hp(t)}, {int(t.setup == "capped")}, {int(cases is fire_grass_absorption)}, '
                              f'{int(t.setup == "powered")}, {attack_stage}}}')
            is_magnitude = isinstance(t, magnitude_rolls.Trial) or (cases in MATCHUP_CASES and t.move == 'MAGNITUDE')
            magnitude = ', '.join(map(str, t.magnitudes)) if is_magnitude else '0'
            if cases in HIT_CASES:
                friendship = 0
                on_hit = ', '.join(map(str, t.sequence(100)[:2]))
                evade = ', '.join(map(str, t.sequence(10)[:2])) if t.evade is not None else '0'
                hit = f'{{TRUE, {6 + t.stage}, {t.target_friendship}, {{{on_hit}}}, {{{evade}}}}}'
            variation = '{}'
            if t.variation is not None:
                attack, defense, user, target, hp = cases.parameters(t)
                inputs = cases.inputs(t)
                start = ', '.join(str(seq[0]) for seq in inputs)
                retry = ', '.join(str(seq[1] if len(seq) > 1 else 0) for seq in inputs)
                variation = f'{{{attack}, {defense}, TYPE_{user}, TYPE_{target}, {hp}, {cases.target_hp(t)}, {{{start}}}, {{{retry}}}}}'
            screens = '{}'
            if cases is screen_attacks:
                screens = f'{{{cases.OWN}, {t.screens}, {cases.SPECIAL_DEFENSE}}}'
            trials.append(f'{{{move}, ABILITY_{t.actor_ability}, ABILITY_{t.target_ability}, ITEM_{t.item}, '
                          f'{{{first}}}, {{{second}}}, {friendship}, '
                          + ', '.join(str(int(flag)) for flag in flags)
                          + f', {variation}, {hit}, {{{magnitude}}}, {binding}, {ground}, {absorption}, {int(cases is substitute_attacks)}, {screens}}}')
        ends.append(len(trials))
    code = code.replace('/* TRIALS */', ',\n'.join(trials)).replace('/* GROUP ENDS */', ', '.join(map(str, ends)))
    return compile_probe(ROOT, directory, code, wrap=('PolishedBindingTurns', 'PolishedMagnitudeByte',
                         'PolishedCriticalChance', 'PolishedDamageVariation', 'CalculateMoveDamage',
                         'PolishedAffectionEvades', 'PolishedAccuracyChance',
                         'DoAttackCanceler', 'BtlController_EmitChooseAction', 'BtlController_EmitPrintString',
                         'CreateAbilityPopUp', 'CanMoveBeBlockedByTarget', 'ConsumePolishedMissedDamageRolls',
                         'CalcTypeEffectivenessMultiplier'))


def play_group(driver, elf, directory, group_index, group, output, cases=critical_rolls):
    name, trials = group
    game = Game(driver, elf, elf, output, directory)

    def number(symbol):
        return game.read(game.sym['gCrit' + symbol], 1)[0]

    try:
        game.frames(160)
        press_trial(game, group_index + 1)
        sweep = cases is binding_rolls and trials[0][1].setup == 'sweep'
        if sweep:
            press_trial(game, 1)
            for _ in range(600):
                if number('BindWaiting'):
                    break
                game.press(A, 12)
            else:
                raise AssertionError((name, 'missing binding byte selection'))
        game.snapshot('group')
        rows = []
        for n, (key, trial) in enumerate(trials, 1):
            game.restore('group')
            press_trial(game, trial.byte + 1 if sweep else n)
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
            if cases in HIT_CASES:
                checks = []
                nchecks = number('HitChecks')
                assert nchecks <= 2, (name, key, nchecks)
                raw = game.read(game.sym['gCritHitEvents'], 7 * nchecks) if nchecks else b''
                for size, threshold, passed, length, seq in struct.iter_unpack('<BBBB3s', raw):
                    assert 1 <= length <= 3, (name, key, length)
                    checks.append([size, threshold, list(seq[:length]), bool(passed)])
            if cases in (damage_rolls, magnitude_rolls, binding_rolls, *ACCURACY_MATCHUPS):
                rolls = number('Rolls')
                assert rolls <= 5, (name, key, rolls)
                raw = game.read(game.sym['gCritVariation'], rolls * 9) if rolls else b''
                variation = []
                for prior, before, after, size, seq in struct.iter_unpack('<BHHB3s', raw):
                    assert 1 <= size <= 3, (name, key, size)
                    variation.append([prior, before, list(seq[:size]), after])
            if cases in (magnitude_rolls, ground_accuracy):
                n = number('Announcements')
                assert n == number('Strengths') and n <= 2, (name, key, n)
                raw = game.read(game.sym['gCritMagnitude'], n * 5) if n else b''
                magnitude = [list(v) for v in struct.iter_unpack('<5B', raw)]
            if cases in MATCHUP_CASES:
                n = number('GroundMessageCount')
                assert n <= (4 if cases is screen_attacks else 2) and number('ItemRetained'), (name, key, n, trial.target_item)
                events = game.read(game.sym['gCritGroundMessages'], n) if n else []
                raw = game.read(game.sym['gCritDamage'], strikes * 2) if strikes else b''
                row = dict(hits=list(struct.unpack(f'<{strikes}H', raw)),
                           messages=[cases.GROUND_MESSAGES[event] for event in events],
                           pp=[number('ActorPP'), number('TargetPP')],
                           user_item='NONE' if number('Consumed') else trial.item, target_item=trial.target_item)
                if cases in ABSORPTION_CASES:
                    row.update(target_hp=int.from_bytes(game.read(game.sym['gCritTargetHP'], 2), 'little'),
                               target_stages=list(game.read(game.sym['gCritTargetStages'], 2)))
                else:
                    row['hp_lost'] = int.from_bytes(game.read(game.sym['gCritTargetLoss'], 2), 'little')
                if cases is fire_grass_absorption:
                    row.update(flash_fire=bool(number('FlashFire')), attack_stage=number('TargetAttack'),
                               actor_hp=int.from_bytes(game.read(game.sym['gCritActorHP'], 2), 'little'),
                               rampage=bool(number('Rampage')))
                if cases in (water_absorption, fire_grass_absorption, bulletproof_turns, soundproof_turns):
                    row.update(substitute_hp=(100 if trial.setup.startswith('sub') else 0) - number('SubLoss'),
                               trapped=bool(number('TargetTrapped')))
                if cases is screen_attacks:
                    flags = game.read(game.sym['gCritFlags'], strikes) if strikes else []
                    crits = [strike for strike, flag in enumerate(flags, 1) if flag]
                    assert len(crits) == number('Messages'), (name, key, crits)
                    timers = game.read(game.sym['gCritScreenTimers'], 4)
                    row.update(landed_crits=crits, own_screens=list(timers[:2]), target_screens=list(timers[2:]))
                if cases is substitute_attacks:
                    sub_event_count = number('SubEventCount')
                    assert sub_event_count <= 7, (name, key, sub_event_count)
                    events = game.read(game.sym['gCritSubEvents'], sub_event_count * 3) if sub_event_count else b''
                    labels = ('took damage', 'faded', 'hit count')
                    row.update(sub_events=[[strike, labels[kind], value] for strike, kind, value in struct.iter_unpack('BBB', events)],
                               substitute_hp=trial.sub_hp - number('SubLoss'),
                               actor_hp=int.from_bytes(game.read(game.sym['gCritActorHP'], 2), 'little'))
                if cases in ACCURACY_MATCHUPS:
                    if trial.move == 'HIDDEN_POWER':
                        row['hidden_type'] = {1: 'UNKNOWN_T', 2: ground_accuracy.HIDDEN_TYPES[trial.dv_bits]}[number('HiddenType')]
                    row.update(checks=checks, critical=draws, variation=variation)
                    if cases in (direct_attack_turns, substitute_attacks, screen_attacks):
                        row['policy_speed'] = number('PolicySpeed')
                    else:
                        row['speed'] = number('Speed')
                    if cases is ground_accuracy:
                        row['magnitude'] = magnitude
                assert number('Complete') == 1 and not number('Errors'), (name, key, row, number('Errors'))
                assert row == cases.expected(trial), (name, key, row, cases.expected(trial))
                rows.append((key, row))
                continue
            if cases is accuracy_rolls:
                row = dict(checks=checks, critical=count, strikes=strikes, hurt=number('Hit') == 0,
                           pp=[number('ActorPP'), number('TargetPP')])
                if trial.item == 'BLUNDER_POLICY':
                    row.update(consumed=bool(number('Consumed')), speed=number('Speed'))
                assert number('Complete') == 1 and not number('Errors'), (name, key, row, number('Errors'))
                assert row == cases.expected(trial), (name, key, trial, row, cases.expected(trial))
                rows.append((key, row))
                continue
            if cases in (damage_rolls, magnitude_rolls, binding_rolls):
                damage = list(struct.unpack(f'<{strikes}H', game.read(game.sym['gCritDamage'], strikes * 2))) if strikes else []
                row = dict(critical=draws, variation=variation, damage=damage, messages=number('Messages'),
                           counter=number('Counter'), target=int.from_bytes(game.read(game.sym['gCritTargetLoss'], 2), 'little'), substitute=number('SubLoss'),
                           pp=[number('ActorPP'), number('TargetPP')])
                assert number('Complete') == 1 and not number('Errors'), (name, key, row, number('Errors'))
                if cases is magnitude_rolls:
                    row.update(checks=checks, magnitude=magnitude)
                if cases is binding_rolls:
                    n = number('BindCount')
                    assert n <= 1, (name, key, n)
                    draws = [list(game.read(game.sym['gCritBindDraw'], 2))] if n else []
                    moves = (None, trial.move, trial.prior_move)
                    before, count, direct, after, remaining, total = game.read(game.sym['gCritBindState'], 6)
                    assert total == row['target'], (name, key, total, row)
                    row.update(checks=checks, draws=draws, before=[moves[before], count, direct],
                               after=[moves[after], remaining])
                cases.check(trial, row)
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
        elf = link(directory, groups, cases)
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
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--accuracy-rolls', action='store_true', help='Compare hit checks and affection evasion.')
    modes.add_argument('--bulletproof', action='store_true', help='Compare projectile immunity with the release.')
    modes.add_argument('--soundproof', action='store_true', help='Compare damaging sound moves with the release.')
    modes.add_argument('--direct-attacks', action='store_true', help='Compare typed direct attacks with the release.')
    modes.add_argument('--screen-attacks', action='store_true', help='Compare damage, critical hits and both screen counters.')
    modes.add_argument('--substitute-attacks', action='store_true', help='Compare each strike through a Substitute with the release.')
    modes.add_argument('--fire-grass-absorption', action='store_true', help='Compare Flash Fire and Sap Sipper turns.')
    modes.add_argument('--water-absorption', action='store_true', help='Compare Water damage, misses and absorption.')
    modes.add_argument('--electric-absorption', action='store_true', help='Compare Electric damage, misses and absorption.')
    modes.add_argument('--ground-accuracy', action='store_true', help='Compare Ground and Hidden Power accuracy, immunities and Blunder Policy.')
    modes.add_argument('--ground-matchups', action='store_true', help='Compare Ground damage, immunity text and Levitate overlays.')
    modes.add_argument('--magnitude-rolls', action='store_true', help='Compare Magnitude power, messages and damage.')
    modes.add_argument('--binding-rolls', action='store_true', help='Compare binding checks, duration and residual damage.')
    modes.add_argument('--damage-rolls', action='store_true', help='Compare the damage roll and HP on each strike.')
    args = parser.parse_args()
    cases = next(module for enabled, module in (
        (args.bulletproof, bulletproof_turns), (args.soundproof, soundproof_turns),
        (args.direct_attacks, direct_attack_turns), (args.substitute_attacks, substitute_attacks), (args.screen_attacks, screen_attacks),
        (args.electric_absorption, electric_absorption), (args.water_absorption, water_absorption),
        (args.fire_grass_absorption, fire_grass_absorption), (args.ground_accuracy, ground_accuracy), (args.ground_matchups, ground_matchups), (args.binding_rolls, binding_rolls), (args.magnitude_rolls, magnitude_rolls),
        (args.accuracy_rolls, accuracy_rolls), (args.damage_rolls, damage_rolls), (True, critical_rolls)) if enabled)
    run(args.driver.resolve(), args.output.resolve(), cases)
