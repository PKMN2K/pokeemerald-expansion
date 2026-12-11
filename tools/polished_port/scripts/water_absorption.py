"""Water Absorb and Dry Skin across every damaging Water move in the default release."""
from itertools import product

import elemental_absorption as shared
import ground_accuracy as accuracy
from elemental_absorption import GROUND_MESSAGES, initial_hp, target_hp
from ground_matchups import inputs, parameters

REFERENCE = accuracy.REFERENCE.with_name('water_absorption.json')
MOVES = tuple(move for move, (kind, _) in shared.MOVES.items() if kind == 'WATER')
ABILITIES = tuple(name for name, kind in accuracy.ABSORBERS.items() if kind == 'WATER')
assert len(MOVES) == 12 and len(ABILITIES) == 2
SAMPLES = ('CRABHAMMER_WATER_ABSORB_miss', 'AQUA_JET_DRY_SKIN_dodge', 'wounded_DRY_SKIN_miss',
           'nearly_full_WATER_ABSORB_dodge', 'mold_DRY_SKIN_hit', 'sub_WATER_ABSORB_hit',
           'sub_flying_DRY_SKIN_hit', 'sub_protect_WATER_ABSORB_hit', 'sub_mold_DRY_SKIN_hit',
           'sub_mold_damage_hit', 'mold_trap_hit')


def groups():
    for trainer, inverse in product((False, True), repeat=2):
        trials = []

        def add(*args, **kwargs):
            trials.extend(shared.turns(trainer, inverse, *args, **kwargs))

        for move, ability in product(MOVES, ABILITIES):
            add(move + '_' + ability, move, ability)
        for ability in ABILITIES:
            for setup in ('wounded', 'nearly_full'):
                add(setup + '_' + ability, 'HYDRO_PUMP', ability, setup=setup)
            for setup in ('protect', 'flying', 'underground'):
                add(setup + '_' + ability, 'SURF', ability, setup=setup, outcomes=('hit',))
            for setup in ('sub', 'sub_flying', 'sub_protect'):
                add(setup + '_' + ability, 'WHIRLPOOL', ability, setup=setup, outcomes=('hit',))
            add('sub_mold_' + ability, 'WHIRLPOOL', ability, setup='sub', actor='MOLD_BREAKER', outcomes=('hit',))
            add('sub_damage_' + ability, 'WATER_GUN', ability, setup='sub')
            add('mold_' + ability, 'HYDRO_PUMP', ability, defense='ROCK', second_type='GROUND', actor='MOLD_BREAKER')
        add('sub_mold_damage', 'WATER_GUN', 'DRY_SKIN', setup='sub', actor='MOLD_BREAKER')
        add('mold_trap', 'WHIRLPOOL', 'WATER_ABSORB', actor='MOLD_BREAKER')
        add('unabsorbed', 'HYDRO_PUMP', 'STEADFAST', defense='GRASS', second_type='DRAGON')
        yield ('trainer_' if trainer else 'player_') + ('inverse' if inverse else 'ordinary'), trials


def expected(t):
    row = shared.expected(t)
    substitute_hp = 100 if t.setup.startswith('sub') else 0
    if substitute_hp and row['hits']:
        damage = sum(row['hits'])
        substitute_hp -= damage
        row['target_hp'] += damage
    trapped = t.move == 'WHIRLPOOL' and bool(row['hits'])
    if trapped:
        row['target_hp'] -= target_hp(t) // 8
    row.update(substitute_hp=substitute_hp, trapped=trapped)
    return row


def pack(name, rows):
    return shared.pack(name, rows, dict(groups())[name], SAMPLES)


def verify(report, rom_hash):
    shared.verify(REFERENCE, report, rom_hash, groups, expected, SAMPLES)
