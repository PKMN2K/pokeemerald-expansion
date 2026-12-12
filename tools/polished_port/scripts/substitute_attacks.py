"""Per-strike Substitute damage in the release's direct and multi-hit attacks."""
from itertools import product
from typing import NamedTuple

import critical_rolls
import direct_attack_turns
import elemental_absorption as shared
from elemental_absorption import GROUND_MESSAGES, target_hp
from ground_matchups import inputs

ATTACKS = (*direct_attack_turns.ATTACKS, *critical_rolls.MULTI)
REFERENCE = shared.accuracy.REFERENCE.with_name('substitute_attacks.json')
SAMPLES = ('intact_HYPER_VOICE', 'fragile_SHADOW_CLAW', 'exact_ICE_BEAM', 'exact_DRAINING_KISS',
           'fragile_DOUBLE_EDGE', 'intact_BRAVE_BIRD', 'fragile_DRAIN_PUNCH', 'middle_ROCK_BLAST',
           'exact_DOUBLE_KICK', 'middle_BONEMERANG', 'miss_PIN_MISSILE', 'dodge_SCRATCH',
           'protect_DOUBLE_SLAP', 'ghost_DOUBLE_KICK')
ACTOR_HP = 75
DRAIN = {row[0] for row in shared.accuracy_rolls.ROWS if row[1] == 'EFFECT_LEECH_HIT'}
RECOIL = {row[0] for row in shared.accuracy_rolls.ROWS
          if row[1] in ('EFFECT_RECOIL_HIT', 'EFFECT_FLARE_BLITZ') and row[0] != 'STRUGGLE'}


class Trial(NamedTuple):
    trainer: bool
    inverse: bool
    move: str
    sub_hp: int
    actor_ability: str
    roll: tuple
    defenses: tuple = ('WATER', 'WATER')
    setup: str = 'open'
    evade: int | None = None

    target_ability, target_item, item = 'SHIELD_DUST', 'NONE', 'BLUNDER_POLICY'
    focus, variation, stage, dv_bits = False, 15, -1, 0
    affection = shared.accuracy.Trial.affection
    target_friendship = shared.accuracy.Trial.target_friendship
    sequence = shared.accuracy.Trial.sequence

    @property
    def inputs(self):
        return [[12]] * critical_rolls.MULTI.get(self.move, 1)


def parameters(t):
    attack, defense, kind, foe, _ = shared.parameters(t)
    return attack, defense, kind, foe, ACTOR_HP


def groups():
    for trainer, inverse in product((False, True), repeat=2):
        trials = []
        for move in ATTACKS:
            accuracy = shared.accuracy_rolls.BASE[move] * 3 // 4
            multi = move in critical_rolls.MULTI
            # Skill Link fixes the five variable-length moves at five strikes.
            # Double Kick and Bonemerang still stop at two.
            trial = Trial(trainer, inverse, move, 125, 'SKILL_LINK' if multi else 'STEADFAST', (accuracy - 1,))
            amount, = shared.expected(trial)['hits']
            fragile = trial._replace(sub_hp=1, actor_ability='SKILL_LINK' if multi else 'INFILTRATOR')
            trials.extend([('intact_' + move, trial), ('exact_' + move, trial._replace(sub_hp=amount)),
                           ('fragile_' + move, fragile)])
            if multi:
                trials.extend([('middle_' + move, trial._replace(sub_hp=amount + 1)),
                               ('miss_' + move, trial._replace(roll=(accuracy,))),
                               ('protect_' + move, trial._replace(setup='protect'))])
            if move in ('DOUBLE_KICK', 'HYPER_VOICE'):
                trials.append(('ghost_' + move, trial._replace(defenses=('GHOST', 'GHOST'))))
            if move in ('SCRATCH', 'SWIFT'):
                trials.append(('dodge_' + move, trial._replace(evade=0)))
        yield ('trainer_' if trainer else 'player_') + ('inverse' if inverse else 'ordinary'), trials


def expected(t):
    row = shared.expected(t)
    del row['target_hp'], row['target_stages']
    row['policy_speed'] = row.pop('speed')
    repeats = len(t.inputs) if row['hits'] else 1
    row['critical'] *= repeats
    row['hits'] *= repeats
    row['variation'] = [[strike, *roll[1:]] for strike in range(1, repeats + 1) for roll in row['variation']]
    remaining, hp_lost, actor_hp = t.sub_hp, 0, ACTOR_HP
    events = []
    for strike, damage in enumerate(row['hits'], 1):
        if remaining:
            events.append([strike, 'took damage', remaining])
            damage = min(remaining, damage)
            remaining -= damage
            if not remaining:
                events.append([strike, 'faded', 0])
        else:
            hp_lost += damage
        if t.move in RECOIL:
            actor_hp -= max(1, damage // (3 if t.move in ('DOUBLE_EDGE', 'FLARE_BLITZ') else 4))
        if t.move in DRAIN:
            amount = damage + damage // 2 if t.move == 'DRAINING_KISS' else damage
            actor_hp = min(150, actor_hp + max(1, amount // 2))
    if t.move in critical_rolls.MULTI and row['hits']:
        events.append([repeats, 'hit count', repeats])
    return dict(row, sub_events=events, substitute_hp=remaining, hp_lost=hp_lost, actor_hp=actor_hp)


def pack(name, rows):
    return shared.pack(name, rows, dict(groups())[name], SAMPLES)


def verify(report, rom_hash):
    shared.verify(REFERENCE, report, rom_hash, groups, expected, SAMPLES)
