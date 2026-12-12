"""Projectile immunity, failure ordering and Blunder Policy in the default release."""
from itertools import product

import elemental_absorption as shared
import ground_accuracy as accuracy
from build_battle_suite import bullet_moves
from elemental_absorption import initial_hp, target_hp
from ground_matchups import inputs, parameters

MOVES = bullet_moves()
assert len(MOVES) == len(set(MOVES)) == 10
REFERENCE = accuracy.REFERENCE.with_name('bulletproof.json')
GROUND_MESSAGES = {**shared.GROUND_MESSAGES, 9: 'Bulletproof'}
SAMPLES = ('open_AURA_SPHERE_dodge', 'open_FOCUS_BLAST_miss', 'open_GYRO_BALL_hit', 'sub_SEED_BOMB_hit',
           'protect_ROCK_BLAST_hit', 'flying_OCTAZOOKA_hit', 'underground_ZAP_CANNON_hit', 'mold_SHADOW_BALL_miss',
           'immune_FOCUS_BLAST_miss', 'immune_SHADOW_BALL_hit', 'immune_protect_hit', 'scrappy_hit',
           'gas_hit', 'sub_damage_hit', 'punch_hit')


def groups():
    for trainer, inverse in product((False, True), repeat=2):
        trials = []

        def add(key, move, *, target='BULLETPROOF', defense='BUG', **kwargs):
            trials.extend(shared.turns(trainer, inverse, key, move, target, defense=defense, **kwargs))

        for move in MOVES:
            outcomes = ('hit', 'dodge') if move == 'AURA_SPHERE' else ('hit', 'miss', 'dodge')
            add('open_' + move, move, outcomes=outcomes)
            add('mold_' + move, move, actor='MOLD_BREAKER', outcomes=outcomes)
            for setup in ('protect', 'flying', 'underground', 'sub'):
                add(setup + '_' + move, move, setup=setup, outcomes=('hit',))
            kind = shared.MOVES[move][0]
            if kind in accuracy.IMMUNITIES:
                add('immune_' + move, move, defense=accuracy.IMMUNITIES[kind], outcomes=outcomes)
        for setup in ('protect', 'flying', 'underground'):
            add('immune_' + setup, 'SHADOW_BALL', defense='NORMAL', setup=setup, outcomes=('hit',))
        add('scrappy', 'FOCUS_BLAST', defense='GHOST', actor='SCRAPPY')
        add('guard_dig', 'FOCUS_BLAST', setup='underground', actor='NO_GUARD', outcomes=('hit',))
        add('gas', 'SEED_BOMB', actor='NEUTRALIZING_GAS')
        add('sub_damage', 'SEED_BOMB', target='STEADFAST', setup='sub')
        add('open_damage', 'SEED_BOMB', target='STEADFAST')
        add('punch', 'BULLET_PUNCH', outcomes=('hit',))
        add('water_gun', 'WATER_GUN')
        yield ('trainer_' if trainer else 'player_') + ('inverse' if inverse else 'ordinary'), trials


def expected(t):
    blocked = t.target_ability == 'BULLETPROOF' and t.move in MOVES and t.actor_ability != 'NEUTRALIZING_GAS'
    return shared.apply_substitute_and_trap(t, shared.expected(t, move_immunity='Bulletproof' if blocked else None))


def pack(name, rows):
    return shared.pack(name, rows, dict(groups())[name], SAMPLES)


def verify(report, rom_hash):
    shared.verify(REFERENCE, report, rom_hash, groups, expected, SAMPLES)
