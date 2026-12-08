"""Moody and Starf Berry share the release's five-stat rejection sampler."""
from functools import lru_cache
import json
from typing import NamedTuple

from action_interrupt_cases import digest
from build_pokemon_learnsets import PIN, ROOT
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from test_suite3_contexts_emulator import draws, first_bytes

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/stat_rolls.json'
STATS = ('ATK', 'DEF', 'SPEED', 'SPATK', 'SPDEF')
KINDS = ('raise', 'lower', 'berry')
ITEMS = ('NONE', 'STARF_BERRY', 'MIRROR_HERB', 'WHITE_HERB')
NEUTRAL = (0,) * 5
AIM = (2, 3)  # Two extra stages to catch any accidental Accuracy/Evasion changes.


class Trial(NamedTuple):
    trainer: bool
    seed: int
    stages: tuple = NEUTRAL
    ability: str = 'MOODY'
    item: str = 'NONE'
    other: str = 'STEADFAST'
    mirror: bool = False
    foe_stage: int = 0
    hp: int = 160

    @property
    def poisoned(self):
        # Drop into pinch range after both moves, before the final healing pass.
        return self.item == 'STARF_BERRY'


@lru_cache
def lower_seeds():
    # Force Attack on the first draw. Exercise every first byte of the
    # following lower, including a repeat of Attack and a range rejection.
    seeds = {}
    for seed in range(30000):
        stream = draws(seed)
        first = next(stream) & 255
        if first < 255 and first % 5 == 0:
            seeds.setdefault(next(stream) & 255, seed)
        if len(seeds) == 256:
            return tuple(seeds[i] for i in range(256))
    raise ValueError('Missing a Moody lower byte')


def controls(trainer):
    def moody(seed, **kwargs):
        return Trial(trainer, seed, **kwargs)

    def berry(seed, *, ability='STEADFAST', hp=60, **kwargs):
        return Trial(trainer, seed, item='STARF_BERRY', ability=ability, hp=hp, **kwargs)

    for mask in range(32):
        # The extrema are complementary for Moody. Starf Berry starts every
        # available stat at +5 to test clipping and the actual copied amount.
        capped = tuple(6 if mask & (1 << i) else -6 for i in range(5))
        yield f'caps_{mask}', moody(mask, stages=capped)
        yield f'berry_caps_{mask}', berry(mask, stages=tuple(max(5, s) for s in capped), mirror=True)
    for i in range(5):
        stages = tuple(-5 if n == i else -6 for n in range(5))
        yield f'exclude_{i}', moody(first_bytes()[i], stages=stages)
        yield f'only_lower_{i}', moody(first_bytes()[(i + 1) % 5], stages=stages)
    yield 'double_retry', moody(29903771)
    yield 'berry_retry', berry(29903771)
    yield 'gas', moody(0, other='NEUTRALIZING_GAS')
    yield 'white', moody(0, item='WHITE_HERB')
    yield 'mirror', moody(0, mirror=True)
    yield 'mirror_full', moody(0, mirror=True, foe_stage=6)
    yield 'mirror_clip', moody(0, mirror=True, foe_stage=5)
    yield 'mirror_one', moody(0, mirror=True, stages=(5,) * 5)
    yield 'berry_above', berry(0, hp=61)
    yield 'gluttony', berry(0, ability='GLUTTONY', hp=100)
    yield 'gluttony_above', berry(0, ability='GLUTTONY', hp=101)
    yield 'unnerve', berry(0, other='UNNERVE')
    yield 'contrary', berry(0, ability='CONTRARY', mirror=True)
    yield 'contrary_min', berry(first_bytes()[0], ability='CONTRARY', stages=(-6, 0, 0, 0, 0))
    yield 'contrary_floor', berry(1, ability='CONTRARY', stages=(-6,) * 5)
    yield 'contrary_max', berry(0, ability='CONTRARY', stages=(6,) * 5)
    yield 'combined', berry(0, ability='MOODY', mirror=True)
    yield 'combined_repeat', berry(1, ability='MOODY', mirror=True)
    yield 'combined_clip', berry(1, ability='MOODY', stages=(5, 6, 6, 6, 6), mirror=True)
    yield 'berry_mirror_full', berry(1, mirror=True, foe_stage=6)
    yield 'combined_caps', berry(29903771, ability='MOODY', stages=(6,) * 5)
    yield 'combined_gas', berry(0, ability='MOODY', other='NEUTRALIZING_GAS')


def groups():
    for trainer in (False, True):
        prefix = 'trainer_' if trainer else 'player_'
        yield prefix + 'controls', list(controls(trainer))
        for name, base in [('raise', Trial(trainer, 0)), ('lower', Trial(trainer, 0)),
                           ('only_lower', Trial(trainer, 0, stages=(6,) * 5)),
                           ('berry', Trial(trainer, 0, ability='STEADFAST', item='STARF_BERRY', hp=60))]:
            seeds = lower_seeds() if name == 'lower' else first_bytes()
            yield prefix + name, [(str(b), base._replace(seed=seed)) for b, seed in enumerate(seeds)]


def expected(t):
    stream = draws(t.seed)
    stages, foe = list(t.stages), [t.foe_stage] * 5
    picks, pending = [], [0] * 5
    item = t.item
    mirror = t.mirror
    hp = t.hp - (20 if t.poisoned else 0)
    ability = 'NONE' if t.other == 'NEUTRALIZING_GAS' else t.ability

    def choose(kind, eligible):
        raw = []
        while True:
            byte = next(stream) & 255
            raw.append(byte)
            slot = byte % 5
            if byte != 255 and eligible & (1 << slot):
                picks.append([kind, eligible, raw, STATS[slot]])
                return slot

    def raise_stat(slot):
        change = min(2, 6 - stages[slot])
        stages[slot] += change
        pending[slot] += change

    def uncapped():
        return sum(1 << i for i, stage in enumerate(stages) if stage < 6)

    def try_berry():
        nonlocal item
        if (item != 'STARF_BERRY' or hp > (80 if ability == 'GLUTTONY' else 40)
                or t.other == 'UNNERVE' or not uncapped()):
            return
        slot = choose('berry', uncapped())
        if ability != 'CONTRARY':
            raise_stat(slot)
            item = 'NONE'
        elif stages[slot] > -6:
            stages[slot] = max(-6, stages[slot] - 2)
            item = 'NONE'

    # SubtractHP checks the berry immediately. A failed attempt can leave it
    # available for HandleHealingItems after Moody has changed the masks.
    try_berry()
    if ability == 'MOODY':
        up = uncapped()
        down = sum(1 << i for i, stage in enumerate(stages) if stage > -6)
        if up:
            slot = choose('raise', up)
            raise_stat(slot)
            down &= ~(1 << slot)
        if down:
            stages[choose('lower', down)] -= 1

    try_berry()
    if mirror and any(amount and foe[i] < 6 for i, amount in enumerate(pending)):
        foe = [min(6, stage + amount) for stage, amount in zip(foe, pending)]
        mirror = False
    return dict(picks=picks, stages=stages + list(AIM), foe=foe + [0, 0], hp=hp,
                items=[item, 'MIRROR_HERB' if mirror else 'NONE'], pp=[9, 9])


def pack(rows):
    samples = {'0', '1', '4', '5', '254', '255', 'caps_31', 'berry_caps_30', 'berry_caps_31',
               'double_retry', 'exclude_0', 'only_lower_0', 'gas', 'contrary_min', 'contrary_floor',
               'combined', 'combined_caps', 'combined_repeat', 'combined_clip'}
    return dict(battles=len(rows), draws=sum(len(p[2]) for _, r in rows for p in r['picks']), sha256=digest(rows),
                samples={key: row for key, row in rows if key in samples})


def verify(report, rom_hash):
    release = json.loads(REFERENCE.read_text())
    if (release['source_commit'] != PIN or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
            or report.get('source_commit') != PIN or report.get('production_rom_sha256') != rom_hash):
        raise ValueError('incorrect source or production ROM for stat selection')
    cases = dict(groups())
    if len(cases) != 10 or set(cases) != set(release['groups']) or report.get('groups') != release['groups']:
        raise ValueError('missing or inconsistent stat selection evidence')
    for name, trials in cases.items():
        rows = [(key, expected(t)) for key, t in trials]
        if name.endswith('_controls'):
            masks = {f'{prefix}caps_{mask}' for mask in range(32) for prefix in ('', 'berry_')}
            if len(rows) != 96 or len(dict(rows)) != 96 or not masks.issubset(dict(rows)):
                raise ValueError(f'incomplete capped stat coverage for {name}')
        else:
            position = int(name.split('_', 1)[1] == 'lower')
            if [row['picks'][position][2][0] for _, row in rows] != list(range(256)):
                raise ValueError(f'incomplete stat byte coverage for {name}')
        if pack(rows) != release['groups'][name]:
            raise ValueError(f'wrong stat selection results for {name}')
