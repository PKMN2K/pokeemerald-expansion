"""Compare Magnitude's byte table, announcement and damage with the release."""
import json
from typing import NamedTuple

from action_interrupt_cases import digest
from build_action_resolution import magnitude_table
from build_pokemon_learnsets import PIN
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from critical_rolls import REFERENCE as CRITICAL

REFERENCE = CRITICAL.with_name('magnitude_rolls.json')
# Inclusive last byte, power, announced number. The recorder checks the ROM table.
TABLE = magnitude_table()


class Trial(NamedTuple):
    trainer: bool
    setup: str
    byte: int
    crit: int
    variation: int = 15

    move = 'MAGNITUDE'
    focus = False
    affection = False
    target_friendship = 0
    evade = None
    item = 'NONE'

    @property
    def actor_ability(self):
        return {'guard': 'NO_GUARD', 'bond': 'PARENTAL_BOND', 'mold': 'MOLD_BREAKER'}.get(self.setup, 'STEADFAST')

    @property
    def target_ability(self):
        return {'armor': 'BATTLE_ARMOR', 'levitate': 'LEVITATE', 'mold': 'LEVITATE'}.get(self.setup, 'STEADFAST')

    @property
    def stage(self):
        return -1 if self.setup in ('miss', 'edge') else 0

    def sequence(self, size):
        assert size == 100
        if self.setup == 'retry':
            return [255, 255, 2]
        return [{'miss': 75, 'edge': 74}.get(self.setup, 99)]

    @property
    def magnitudes(self):
        return [self.byte, 255 - self.byte] if self.setup == 'bond' else [self.byte]

    @property
    def inputs(self):
        if self.setup == 'retry':
            return [[255, 255, 2]]
        return [[self.crit], [12 - self.crit]] if self.setup == 'bond' else [[self.crit]]


def parameters(t):
    return 83, 101, 'POISON', {'immune': 'FLYING', 'weak': 'FIRE', 'resist': 'GRASS'}.get(t.setup, 'WATER'), 150


def target_hp(t):
    return 500


def inputs(t):
    if t.setup == 'retry':
        return [[255, 255, 2]]
    return [[t.variation], [15 - t.variation]] if t.setup == 'bond' else [[t.variation]]


def groups():
    for trainer in (False, True):
        side = 'trainer' if trainer else 'player'
        controls = []
        for setup in ('flinch', 'protect', 'flying', 'underground', 'immune', 'levitate', 'mold',
                      'miss', 'edge', 'armor', 'substitute', 'weak', 'resist', 'guard', 'retry', 'bond'):
            for byte, crit in ((0, 12), (89, 0), (90, 12), (255, 0)):
                controls.append((f'{setup}_{byte}', Trial(trainer, setup, byte, crit, byte % 16)))
        yield side + '_controls', controls
        for crit, kind in ((12, 'normal'), (0, 'critical')):
            yield f'{side}_{kind}', [(str(b), Trial(trainer, 'sweep', b, crit)) for b in range(256)]


def expected(t):
    blocked = t.setup == 'flinch'
    immune = t.setup in ('immune', 'levitate')
    missed = immune or t.setup in ('protect', 'flying', 'miss')
    checks = []
    if not blocked and t.setup not in ('protect', 'flying', 'guard'):
        checks.append([100, 75 if t.stage else 100, t.sequence(100), t.setup != 'miss'])
    critical, strength, variation, damage = [], [], [], []
    for index, byte in enumerate(t.magnitudes):
        if blocked:
            break
        if t.setup != 'armor':
            seq = t.inputs[index]
            critical.append([1, seq, seq[-1] % 24 == 0])
        power, level = next((p, n) for last, p, n in TABLE if byte <= last)
        strength.append([len(checks), len(critical), byte, power, level])
        if immune:
            continue
        # Level 50, neutral stages, 83 Attack, 101 Defense, no same-type bonus.
        value = 22 * power * 83
        if critical and critical[-1][-1]:
            value = value * 3 // 2
        value = value // 101 // 50 + 2
        if t.setup == 'weak':
            value *= 2
        elif t.setup == 'resist':
            value //= 2
        if index:
            value = max(1, value // 4)
        if value >= 2:
            seq = inputs(t)[index]
            after = value * (85 + seq[-1] % 16) // 100
            variation.append([len(critical), value, seq, after])
            value = after
        if not missed:
            damage.append(value * (2 if t.setup == 'underground' else 1))
    messages = 0 if missed else sum(event[-1] for event in critical)
    sub = t.setup == 'substitute'
    return dict(checks=checks, critical=critical, magnitude=strength, variation=variation, damage=damage,
                messages=messages, counter=0 if t.trainer else messages, target=0 if sub else sum(damage),
                substitute=sum(damage) if sub else 0, pp=[10 if blocked else 9, 9])


def check(t, row):
    assert row == expected(t), (t, row, expected(t))


def pack(name, rows):
    samples = {'13', '14', '242', '243', 'miss_90', 'protect_0', 'levitate_255', 'bond_0', 'bond_255',
               'underground_89', 'retry_90', 'substitute_255', 'armor_89', 'flinch_255'}
    return dict(turns=len(rows), announcements=sum(len(r['magnitude']) for _, r in rows),
                sha256=digest(rows), samples={k: row for k, row in rows if k in samples})


def verify(report, rom_hash):
    source = json.loads(REFERENCE.read_text())
    if (source['source_commit'] != PIN or source['rom_sha256'] != ROM_DIGEST or source['symbols_sha256'] != SYM_DIGEST
            or report.get('source_commit') != PIN or report.get('production_rom_sha256') != rom_hash):
        raise ValueError('incorrect source or production ROM for Magnitude')
    results = {}
    for name, trials in groups():
        if not name.endswith('_controls') and [t.byte for _, t in trials] != list(range(256)):
            raise ValueError('incomplete Magnitude byte sweep for ' + name)
        results[name] = pack(name, [(key, expected(t)) for key, t in trials])
    if len(results) != 6 or source['groups'] != results or report.get('groups') != results:
        raise ValueError('incorrect Magnitude rolls, messages or damage')
