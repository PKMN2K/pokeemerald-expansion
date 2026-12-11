"""Accuracy and ability priority for the release's eight damaging Electric moves."""
from itertools import product
import json

import accuracy_rolls
import ground_accuracy as accuracy
import ground_matchups as matchups
from action_interrupt_cases import digest
from build_pokemon_learnsets import PIN
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from ground_matchups import inputs, parameters
from type_ai_cases import matchup

REFERENCE = accuracy.REFERENCE.with_name('electric_absorption.json')
POWERS = {name: int(power) for name, _, power, kind, _, _, _, category in accuracy_rolls.ROWS
          if kind == 'ELECTRIC' and category != 'STATUS'}
ABILITIES = tuple(name for name, kind in accuracy.ABSORBERS.items() if kind == 'ELECTRIC')
HP_FULL = 'HP is full'
HEALED = 'regained health'
GROUND_MESSAGES = {**accuracy.GROUND_MESSAGES, 11: HP_FULL, 12: HEALED}


def target_hp(t):
    return 503


def initial_hp(t):
    return {'wounded': 200, 'nearly_full': 502}.get(t.setup, target_hp(t))


def groups():
    for trainer, inverse in product((False, True), repeat=2):
        trials = []

        def add(key, move, ability, *, defense='NORMAL', second_type=None, actor='STEADFAST', setup='open',
                outcomes=('hit', 'miss', 'dodge')):
            threshold = accuracy_rolls.BASE[move] * 3 // 4
            for outcome in outcomes:
                roll = (threshold if outcome == 'miss' else threshold - 1,)
                evade = 0 if outcome == 'dodge' else None
                trials.append((key + '_' + outcome, accuracy.Trial(trainer, inverse, move, (defense, second_type or defense),
                    'NONE', ability, actor, roll, evade=evade, setup=setup)))

        for move, ability in product(POWERS, ABILITIES):
            add(move + '_' + ability, move, ability)
        for ability in ABILITIES:
            add('ground_' + ability, 'THUNDERBOLT', ability, defense='GROUND')
            add('dual_' + ability, 'THUNDERBOLT', ability, defense='FLYING', second_type='GROUND')
            add('mold_' + ability, 'THUNDERBOLT', ability, defense='ELECTRIC', actor='MOLD_BREAKER')
            for setup in ('protect', 'flying', 'underground'):
                add(setup + '_' + ability, 'THUNDERBOLT', ability, setup=setup, outcomes=('hit',))
            add('airborne_thunder_' + ability, 'THUNDER', ability, setup='flying', outcomes=('hit', 'miss'))
        for setup, ability in [('wounded', 'VOLT_ABSORB'), ('nearly_full', 'VOLT_ABSORB'),
                               ('capped', 'LIGHTNING_ROD'), ('capped', 'MOTOR_DRIVE')]:
            add(setup + '_' + ability, 'ZAP_CANNON', ability, setup=setup)
        yield ('trainer_' if trainer else 'player_') + ('inverse' if inverse else 'ordinary'), trials


def expected(t):
    checks = []
    forced = t.setup in ('protect', 'underground') or (t.setup == 'flying' and t.move != 'THUNDER')
    dodged = t.evade == 0
    if t.affection and not forced:
        checks.append([10, 1, t.sequence(10), dodged])
    missed = forced or dodged
    if not missed:
        threshold = accuracy_rolls.accuracy(t)
        passed = t.roll[-1] % 100 < threshold
        checks.append([100, threshold, t.sequence(100), passed])
        missed = not passed
    chart = matchups.type_chart(t.inverse)['ELECTRIC']
    scale = 16
    for defense in dict.fromkeys(t.defenses):
        scale = scale * matchup(chart, (defense,), False, False) // 10
    absorbed = bool(scale) and not forced and t.target_ability in ABILITIES and t.actor_ability != 'MOLD_BREAKER'
    policy = missed and not forced and not absorbed
    hp = initial_hp(t)
    stages = [6, 6] if t.setup == 'capped' else [0, 0]
    damage = []
    variation = []
    if absorbed:
        messages = [accuracy.ABSORBED]
        if t.target_ability == 'VOLT_ABSORB':
            messages.append(HP_FULL if hp == target_hp(t) else HEALED)
            hp = min(hp + target_hp(t) // 4, target_hp(t))
        else:
            index = int(t.target_ability == 'LIGHTNING_ROD')  # Speed, Special Attack
            if stages[index] == 6:
                messages.append(matchups.IMMUNE_MESSAGE)
            else:
                stages[index] += 1
    else:
        attack, defense, _, _, _ = parameters(t)
        amount = (22 * POWERS[t.move] * attack // defense // 50 + 2) * scale // 16
        if amount:
            variation = [[1, amount, [t.variation], amount]]
        if missed:
            message = accuracy.MISS
            if t.setup == 'protect':
                message = accuracy.PROTECTED
            elif dodged:
                message = accuracy.PLAYER_EVADED if t.trainer else accuracy.TRAINER_EVADED
            messages = [message, accuracy.POLICY] if policy else [message]
        elif not scale:
            messages = [matchups.IMMUNE_MESSAGE]
        else:
            damage = [amount]
            hp -= amount
            messages = [matchups.MESSAGES[scale]] if scale in matchups.MESSAGES else []
    return dict(checks=checks, critical=[[1, [12], False]], variation=variation, hits=damage, target_hp=hp,
                target_stages=stages, messages=messages, pp=[9, 9], user_item='NONE' if policy else t.item,
                target_item=t.target_item, speed=2 if policy else 0)


def pack(name, rows):
    trials = dict(groups())[name]
    if [key for key, _ in rows] != [key for key, _ in trials]:
        raise ValueError(f'Missing or reordered Electric absorption turns in {name}')
    samples = ('THUNDERBOLT_VOLT_ABSORB_miss', 'VOLT_SWITCH_MOTOR_DRIVE_dodge', 'ground_LIGHTNING_ROD_hit',
               'dual_LIGHTNING_ROD_dodge', 'mold_VOLT_ABSORB_miss', 'wounded_VOLT_ABSORB_dodge',
               'capped_LIGHTNING_ROD_miss', 'protect_MOTOR_DRIVE_hit', 'airborne_thunder_MOTOR_DRIVE_miss')
    return dict(turns=len(rows), inputs_sha256=digest(trials), sha256=digest(rows),
                samples={key: row for key, row in rows if key in samples})


def verify(report, rom_hash):
    release = json.loads(REFERENCE.read_text())
    if (release['source_commit'] != PIN or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
            or report.get('source_commit') != PIN or report.get('production_rom_sha256') != rom_hash):
        raise ValueError('Incorrect source or production ROM for Electric absorption')
    results = {name: pack(name, [(key, expected(t)) for key, t in trials]) for name, trials in groups()}
    if len(POWERS) != 8 or len(ABILITIES) != 3 or release['groups'] != results or report.get('groups') != results:
        raise ValueError('Incomplete or inconsistent Electric absorption cartridge comparison')
