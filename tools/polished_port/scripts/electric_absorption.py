"""Accuracy and ability priority for the release's eight damaging Electric moves."""
from itertools import product

import elemental_absorption as shared
import ground_accuracy as accuracy
from elemental_absorption import GROUND_MESSAGES, expected, initial_hp, target_hp
from ground_matchups import inputs, parameters

REFERENCE = accuracy.REFERENCE.with_name('electric_absorption.json')
MOVES = tuple(move for move, (kind, _) in shared.MOVES.items() if kind == 'ELECTRIC')
ABILITIES = tuple(name for name, kind in accuracy.ABSORBERS.items() if kind == 'ELECTRIC')
assert len(MOVES) == 8 and len(ABILITIES) == 3
SAMPLES = ('THUNDERBOLT_VOLT_ABSORB_miss', 'VOLT_SWITCH_MOTOR_DRIVE_dodge', 'ground_LIGHTNING_ROD_hit',
           'dual_LIGHTNING_ROD_dodge', 'mold_VOLT_ABSORB_miss', 'wounded_VOLT_ABSORB_dodge',
           'capped_LIGHTNING_ROD_miss', 'protect_MOTOR_DRIVE_hit', 'airborne_thunder_MOTOR_DRIVE_miss')


def groups():
    for trainer, inverse in product((False, True), repeat=2):
        trials = []

        def add(*args, **kwargs):
            trials.extend(shared.turns(trainer, inverse, *args, **kwargs))

        for move, ability in product(MOVES, ABILITIES):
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


def pack(name, rows):
    return shared.pack(name, rows, dict(groups())[name], SAMPLES)


def verify(report, rom_hash):
    shared.verify(REFERENCE, report, rom_hash, groups, expected, SAMPLES)
