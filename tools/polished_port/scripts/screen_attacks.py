"""Reflect and Light Screen on the pinned release's single and multi-hit attacks."""
from itertools import product
from typing import NamedTuple

import critical_rolls
import direct_attack_turns
import elemental_absorption as shared
from elemental_absorption import target_hp
from ground_matchups import inputs
from type_ai_cases import matchup

ATTACKS = (*direct_attack_turns.ATTACKS, *critical_rolls.MULTI)
REFERENCE = shared.accuracy.REFERENCE.with_name('screen_attacks.json')
# The release stores Reflect turns in the low nibble and Light Screen turns in the high nibble.
REFLECT, LIGHT_SCREEN, OWN = 0x04, 0x60, 0x32
BOTH = REFLECT | LIGHT_SCREEN
SPECIAL_DEFENSE = 137
PHYSICAL = {row[0] for row in shared.accuracy_rolls.ROWS if row[-1] == 'PHYSICAL'}
BROKE_REFLECT, BROKE_LIGHT, CRITICAL = 'broke Reflect', 'broke Light Screen', 'critical hit'
GROUND_MESSAGES = {**shared.GROUND_MESSAGES, 17: BROKE_REFLECT, 18: BROKE_LIGHT, 19: CRITICAL}
SAMPLES = ('reflect_SCRATCH', 'light_SCRATCH', 'reflect_PSYSTRIKE', 'light_PSYSTRIKE',
           'reflect_ICE_BEAM', 'light_ICE_BEAM', 'critical_ROCK_BLAST', 'mixed_ICICLE_SPEAR',
           'infiltrator_ICE_BEAM', 'infiltrator_DOUBLE_KICK', 'reflect_BRICK_BREAK', 'light_BRICK_BREAK',
           'critical_BRICK_BREAK', 'own_BRICK_BREAK', 'protect_BRICK_BREAK', 'miss_BRICK_BREAK', 'ghost_BRICK_BREAK',
           'normal_critical_BRICK_BREAK')


class Trial(NamedTuple):
    trainer: bool
    inverse: bool
    move: str
    screens: int
    actor_ability: str
    critical_hits: tuple
    roll: tuple
    defenses: tuple = ('WATER', 'WATER')
    setup: str = 'open'

    target_ability, target_item, item = 'SHIELD_DUST', 'NONE', 'BLUNDER_POLICY'
    focus, affection, target_friendship, stage, variation, dv_bits, evade = False, False, 0, -1, 15, 0, None
    sequence = shared.accuracy.Trial.sequence

    @property
    def inputs(self):
        return [[0 if strike in self.critical_hits else 12] for strike in range(1, critical_rolls.MULTI.get(self.move, 1) + 1)]


def parameters(t):
    return 83, 171, 'POISON', t.defenses[0], 150


def groups():
    for trainer, inverse in product((False, True), repeat=2):
        side = ('trainer_' if trainer else 'player_') + ('inverse' if inverse else 'ordinary')
        screens, bypass = [], []
        for move in ATTACKS:
            count = critical_rolls.MULTI.get(move, 1)
            accuracy = shared.accuracy_rolls.BASE[move] * 3 // 4
            t = Trial(trainer, inverse, move, REFLECT, 'SKILL_LINK' if count > 1 else 'STEADFAST', (), (accuracy - 1,))
            screens.extend([('reflect_' + move, t), ('light_' + move, t._replace(screens=LIGHT_SCREEN))])
            both = t._replace(screens=BOTH)
            bypass.append(('critical_' + move, both._replace(critical_hits=tuple(range(1, count + 1)))))
            if count == 5:
                bypass.append(('mixed_' + move, both._replace(critical_hits=(2, 4))))
            else:
                bypass.append(('infiltrator_' + move, both._replace(actor_ability='INFILTRATOR')))
            if move == 'BRICK_BREAK':
                screens.extend([('own_' + move, t._replace(screens=0)), ('miss_' + move, both._replace(roll=(accuracy,))),
                                ('protect_' + move, both._replace(setup='protect')),
                                ('ghost_' + move, both._replace(defenses=('GHOST', 'GHOST'))),
                                ('normal_critical_' + move, both._replace(defenses=('NORMAL', 'NORMAL'), critical_hits=(1,)))])
        yield side + '_screens', screens
        yield side + '_bypass', bypass


def remaining(packed):
    return [max(0, (packed & 15) - 1), max(0, (packed >> 4) - 1)]


def expected(t):
    row = direct_attack_turns.expected(t)
    landed = bool(row['hits'])
    kind, power = shared.MOVES[t.move]
    chart = shared.matchups.type_chart(t.inverse)[kind]
    scale = 16
    for defense_type in dict.fromkeys(t.defenses):
        scale = scale * matchup(chart, (defense_type,), False, False) // 10
    base_attack, base_defense, user_type, _, _ = parameters(t)
    if kind == user_type:
        scale += scale // 2
    hits, draws, variation, landed_crits = [], [], [], []
    numerator = row['critical'][0][0]
    for strike, seq in enumerate(t.inputs if landed else t.inputs[:1], 1):
        crit = seq[0] < numerator
        draws.append([numerator, seq, crit])
        if not scale:
            continue
        attack, defense = base_attack, base_defense
        if t.move not in PHYSICAL and t.move != 'PSYSTRIKE':
            defense = SPECIAL_DEFENSE
        screen = REFLECT if t.move in PHYSICAL else LIGHT_SCREEN
        if t.screens & screen and not crit and t.actor_ability != 'INFILTRATOR' and t.move != 'BRICK_BREAK':
            defense *= 2
        # TruncateHL_BC halves BOTH stats until each fits in a byte.
        while max(attack, defense) > 255:
            attack, defense = max(1, attack // 2), max(1, defense // 2)
        value = 22 * power * attack
        if crit:
            value = value * 3 // 2
        damage = (value // defense // 50 + 2) * scale // 16
        if damage > 1:
            variation.append([strike, damage, [t.variation], damage])
        if landed:
            hits.append(damage)
            if crit:
                landed_crits.append(strike)
    screens = t.screens
    if t.move == 'BRICK_BREAK' and landed:
        events = [CRITICAL] if landed_crits else []
        if screens & REFLECT:
            events.append(BROKE_REFLECT)
        if screens & LIGHT_SCREEN:
            events.append(BROKE_LIGHT)
        row['messages'] = events + row['messages']
        screens = 0
    return dict(row, hits=hits, hp_lost=sum(hits), variation=variation, critical=draws, landed_crits=landed_crits,
                own_screens=remaining(OWN), target_screens=remaining(screens))


def pack(name, rows):
    return shared.pack(name, rows, dict(groups())[name], SAMPLES)


def verify(report, rom_hash):
    shared.verify(REFERENCE, report, rom_hash, groups, expected, SAMPLES)
