"""Damaging sound moves at the release's priority and type-matchup checks."""
from itertools import product

import elemental_absorption as shared
from build_magic_bounce import move_list
from build_pokemon_learnsets import sources
from elemental_absorption import initial_hp, target_hp
from ground_matchups import inputs, parameters

SOUND_MOVES = move_list(sources(), 'data/moves/sound_moves.asm')
ATTACKS = tuple(move for move in SOUND_MOVES if move in shared.MOVES)
REFERENCE = shared.accuracy.REFERENCE.with_name('soundproof_attacks.json')
GROUND_MESSAGES = {**shared.GROUND_MESSAGES, 9: 'Soundproof'}
SAMPLES = ('early_BUG_BUZZ_hit', 'early_BUG_BUZZ_dodge', 'late_BUG_BUZZ_miss', 'early_DISARM_VOICE_dodge',
           'early_ghost_hit', 'late_ghost_hit', 'late_ghost_miss', 'early_protect_HYPER_VOICE_hit',
           'late_protect_HYPER_VOICE_hit', 'late_flying_BUG_BUZZ_hit', 'mold_sub_HYPER_VOICE_hit',
           'gas_DISARM_VOICE_hit', 'unlisted_hit')


def groups():
    for trainer, inverse in product((False, True), repeat=2):
        trials = []

        def add(key, move, **kwargs):
            trials.extend(shared.turns(trainer, inverse, key, move, 'SOUNDPROOF', **kwargs))

        for move in ATTACKS:
            outcomes = ('hit', 'dodge') if move == 'DISARM_VOICE' else ('hit', 'miss', 'dodge')
            for name, actor in (('early', 'STEADFAST'), ('late', 'PRANKSTER'), ('mold', 'MOLD_BREAKER'),
                                ('gas', 'NEUTRALIZING_GAS')):
                add(f'{name}_{move}', move, actor=actor, outcomes=outcomes)
                for setup in ('protect', 'flying', 'underground', 'sub'):
                    add(f'{name}_{setup}_{move}', move, setup=setup, actor=actor, outcomes=('hit',))
        for name, actor in (('early', 'STEADFAST'), ('late', 'PRANKSTER'), ('scrappy', 'SCRAPPY'), ('mold', 'MOLD_BREAKER')):
            add(name + '_ghost', 'HYPER_VOICE', actor=actor, defense='GHOST')
            for setup in ('protect', 'flying', 'underground'):
                add(name + '_ghost_' + setup, 'HYPER_VOICE', actor=actor, defense='GHOST', setup=setup, outcomes=('hit',))
        add('no_guard', 'BUG_BUZZ', actor='NO_GUARD', setup='flying', outcomes=('dodge',))
        add('unlisted', 'WATER_GUN')
        yield ('trainer_' if trainer else 'player_') + ('inverse' if inverse else 'ordinary'), trials


def expected(t):
    blocked = t.move in ATTACKS and t.actor_ability not in ('MOLD_BREAKER', 'NEUTRALIZING_GAS')
    row = shared.expected(t, move_immunity='Soundproof' if blocked else None,
                          blocks_at_priority=blocked and t.actor_ability != 'PRANKSTER')
    # TakeDamage reads the Substitute flag even on a sound attack.
    return shared.apply_substitute_and_trap(t, row)


def pack(name, rows):
    return shared.pack(name, rows, dict(groups())[name], SAMPLES)


def verify(report, rom_hash):
    shared.verify(REFERENCE, report, rom_hash, groups, expected, SAMPLES)
