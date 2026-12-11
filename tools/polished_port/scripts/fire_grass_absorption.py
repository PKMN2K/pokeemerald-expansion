"""Flash Fire and Sap Sipper across all damaging Fire and Grass moves in the release."""
from itertools import product

import elemental_absorption as shared
import ground_accuracy as accuracy
import ground_matchups as matchups
from elemental_absorption import GROUND_MESSAGES, initial_hp, target_hp
from ground_matchups import inputs

REFERENCE = accuracy.REFERENCE.with_name('fire_grass_absorption.json')
MOVES = {kind: tuple(m for m, (k, _) in shared.MOVES.items() if k == kind) for kind in ('FIRE', 'GRASS')}
assert len(MOVES['FIRE']) == 8 and len(MOVES['GRASS']) == 10
SAMPLES = ('EMBER_open_miss', 'FLARE_BLITZ_powered_dodge', 'RAZOR_LEAF_attack_capped_hit',
           'SOLAR_BEAM_open_miss', 'GIGA_DRAIN_open_dodge', 'near_cap_hit', 'sub_FIRE_SPIN_hit',
           'sub_protect_FIRE_SPIN_hit', 'sub_mold_hit', 'mold_trap_hit', 'mold_drain_hit',
           'mold_recoil_hit', 'mold_rampage_hit', 'sub_grass_hit', 'sub_damage_hit')


def parameters(t):
    attack, defense, user, target, _ = matchups.parameters(t)
    return attack, defense, user, target, 75


def groups():
    for trainer, inverse in product((False, True), repeat=2):
        trials = []

        def add(*args, **kwargs):
            trials.extend(shared.turns(trainer, inverse, *args, **kwargs))

        for kind, ability, prior in [('FIRE', 'FLASH_FIRE', 'powered'), ('GRASS', 'SAP_SIPPER', 'attack_capped')]:
            for move, setup in product(MOVES[kind], ('open', prior)):
                add(move + '_' + setup, move, ability, setup=setup)
            move = 'FIRE_BLAST' if kind == 'FIRE' else 'POWER_WHIP'
            for setup in ('protect', 'flying', 'underground'):
                add(move + '_' + setup, move, ability, setup=setup, outcomes=('hit',))
            add('mold_' + move, move, ability, actor='MOLD_BREAKER', defense='FIRE' if kind == 'FIRE' else 'GRASS')
        add('near_cap', 'GIGA_DRAIN', 'SAP_SIPPER', setup='attack_plus_five')
        for setup in ('sub', 'sub_flying', 'sub_protect'):
            add(setup + '_FIRE_SPIN', 'FIRE_SPIN', 'FLASH_FIRE', setup=setup, outcomes=('hit',))
        add('sub_mold', 'FIRE_SPIN', 'FLASH_FIRE', setup='sub', actor='MOLD_BREAKER', outcomes=('hit',))
        add('sub_grass', 'SEED_BOMB', 'SAP_SIPPER', setup='sub')
        add('sub_damage', 'SEED_BOMB', 'SAP_SIPPER', setup='sub', actor='MOLD_BREAKER')
        add('mold_trap', 'FIRE_SPIN', 'FLASH_FIRE', actor='MOLD_BREAKER', defense='GRASS', second_type='BUG')
        add('mold_drain', 'GIGA_DRAIN', 'SAP_SIPPER', actor='MOLD_BREAKER', defense='WATER', second_type='GROUND')
        add('mold_recoil', 'FLARE_BLITZ', 'FLASH_FIRE', actor='MOLD_BREAKER', defense='FIRE')
        add('mold_speed', 'FLAME_CHARGE', 'FLASH_FIRE', actor='MOLD_BREAKER', defense='FIRE')
        if trainer:  # A successful trainer rampage still returns to the player's action menu.
            add('mold_rampage', 'PETAL_DANCE', 'SAP_SIPPER', actor='MOLD_BREAKER')
        yield ('trainer_' if trainer else 'player_') + ('inverse' if inverse else 'ordinary'), trials


def expected(t):
    row = shared.apply_substitute_and_trap(t, shared.expected(t))
    damage = sum(row['hits'])
    hp = parameters(t)[-1]
    if damage and t.move == 'FLARE_BLITZ':
        hp -= max(1, damage // 3)
    if damage and t.move in ('ABSORB', 'MEGA_DRAIN', 'GIGA_DRAIN'):
        hp = min(150, hp + max(1, damage // 2))
    if damage and t.move == 'FLAME_CHARGE':
        row['speed'] += 1
    row.update(actor_hp=hp, rampage=t.move == 'PETAL_DANCE' and bool(damage))
    return row


def pack(name, rows):
    return shared.pack(name, rows, dict(groups())[name], SAMPLES)


def verify(report, rom_hash):
    shared.verify(REFERENCE, report, rom_hash, groups, expected, SAMPLES)
