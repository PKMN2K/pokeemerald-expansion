"""Replay accuracy, type matchups and Protect for the typed direct-attack catalog."""
from itertools import product

import elemental_absorption as shared
from build_attack_suite import typed_direct_attacks
from elemental_absorption import GROUND_MESSAGES, target_hp
from ground_matchups import inputs, parameters

ATTACKS = typed_direct_attacks()
REFERENCE = shared.accuracy.REFERENCE.with_name('direct_attack_matchups.json')
# For types with a natural immunity, use it on both charts. For the others,
# choose actual dual typings that give different ordinary and inverse damage.
DEFENSES = {
    'NORMAL': ('GHOST',), 'FIGHTING': ('GHOST',), 'ELECTRIC': ('GROUND',), 'GROUND': ('FLYING',),
    'POISON': ('STEEL',), 'PSYCHIC': ('DARK',), 'GHOST': ('NORMAL',), 'DRAGON': ('FAIRY',),
    'FIRE': ('GRASS', 'STEEL'), 'WATER': ('FIRE', 'ROCK'), 'GRASS': ('FIRE', 'FLYING'),
    'ICE': ('GRASS', 'DRAGON'), 'FLYING': ('ELECTRIC', 'STEEL'), 'BUG': ('PSYCHIC', 'DARK'),
    'ROCK': ('FIRE', 'FLYING'), 'DARK': ('FIGHTING', 'DARK'), 'STEEL': ('WATER', 'STEEL'),
    'FAIRY': ('DRAGON', 'FIGHTING'),
}
SAMPLES = ('matchup_SCRATCH_hit', 'matchup_SHADOW_CLAW_hit', 'matchup_BRICK_BREAK_hit',
           'matchup_ICE_BEAM_hit', 'matchup_CRUNCH_hit', 'matchup_POISON_JAB_hit', 'open_POISON_JAB_hit',
           'protect_STONE_EDGE_hit', 'protect_ICE_PUNCH_hit', 'matchup_SWIFT_dodge',
           'matchup_DRAGON_CLAW_miss', 'matchup_DRAGON_CLAW_dodge', 'no_guard_FOCUS_BLAST_dodge')


def groups():
    for trainer, inverse in product((False, True), repeat=2):
        trials = []
        for move in ATTACKS:
            kind, _ = shared.MOVES[move]
            defenses = DEFENSES[kind]
            # Shield Dust isolates the damage and PP checks from target status or flinching.
            # Switch between an accuracy miss and an affection dodge on each side and chart.
            failure = 'dodge' if move in shared.ALWAYS_HIT or trainer != inverse else 'miss'
            trials.extend(shared.turns(trainer, inverse, 'matchup_' + move, move, 'SHIELD_DUST',
                          defense=defenses[0], second_type=defenses[-1], outcomes=('hit', failure)))
            trials.extend(shared.turns(trainer, inverse, 'protect_' + move, move, 'SHIELD_DUST',
                          defense='WATER', setup='protect', outcomes=('hit',)))
            if len(defenses) == 1:
                trials.extend(shared.turns(trainer, inverse, 'open_' + move, move, 'SHIELD_DUST',
                              defense='WATER', outcomes=('hit',)))
        trials.extend(shared.turns(trainer, inverse, 'no_guard_FOCUS_BLAST', 'FOCUS_BLAST', 'SHIELD_DUST',
                      defense='WATER', actor='NO_GUARD', setup='flying', outcomes=('dodge',)))
        yield ('trainer_' if trainer else 'player_') + ('inverse' if inverse else 'ordinary'), trials


def expected(t):
    row = shared.expected(t)
    row['hp_lost'] = target_hp(t) - row.pop('target_hp')
    del row['target_stages']
    # Capture Speed at the item announcement. Flame Charge or Ancient Power can
    # separately raise the attacker's Speed after dealing damage.
    row['policy_speed'] = row.pop('speed')
    return row


def pack(name, rows):
    return shared.pack(name, rows, dict(groups())[name], SAMPLES)


def verify(report, rom_hash):
    shared.verify(REFERENCE, report, rom_hash, groups, expected, SAMPLES)
