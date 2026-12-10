"""Ground damage, immunity messages and Levitate on both Polished Crystal type charts."""
from functools import lru_cache
from itertools import product
import json
from typing import NamedTuple

from action_interrupt_cases import digest
from build_pokemon_base_data import MANIFEST as BASE_DATA
import build_pokemon_learnsets as source
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from critical_rolls import REFERENCE as CRITICAL
from magnitude_rolls import TABLE as MAGNITUDES
from type_ai_cases import read_chart

REFERENCE = CRITICAL.with_name('ground_matchups.json')
ITEMS = ('IRON_BALL', 'NONE', 'AIR_BALLOON')
MAGNITUDE_BYTE = 128
MESSAGES = {4: 'mostly ineffective', 8: 'not very effective', 32: 'super effective', 64: 'extremely effective'}
IMMUNE_MESSAGE = "doesn't affect"
GROUND_MESSAGES = {1: IMMUNE_MESSAGE, 2: 'Levitate', **MESSAGES}


@lru_cache
def powers():
    rows = {}
    for line in source.default_lines(source.sources()['data/moves/moves.asm']):
        if line.startswith('move '):
            name, _, power, kind, _, _, _, category = (v.strip() for v in line[5:].split(','))
            if (kind == 'GROUND' and category != 'STATUS') or name == 'HIDDEN_POWER':
                rows[name] = int(power)
    assert len(rows) == 8
    rows['MAGNITUDE'] = next(power for last, power, _ in MAGNITUDES if MAGNITUDE_BYTE <= last)
    return rows


@lru_cache
def flying_pairs():
    records = json.loads(BASE_DATA.read_text())['records']
    return sorted({tuple(t.removeprefix('TYPE_') for t in row['types'])
                   for row in records if 'TYPE_FLYING' in row['types']})


@lru_cache
def type_chart(inverse):
    text = ((REFERENCE.parent / 'inverse_type_matchups.asm').read_text() if inverse
            else source.sources()['data/types/type_matchups.asm'])
    return read_chart(text)


@lru_cache
def ground_chart(inverse):
    return {target: multiplier for target, multiplier, _ in type_chart(inverse)['GROUND']}


class Trial(NamedTuple):
    trainer: bool
    inverse: bool
    move: str
    defenses: tuple
    target_item: str
    target_ability: str = 'STEADFAST'
    actor_ability: str = 'STEADFAST'

    setup = 'ground'
    dv_bits = 12  # Defense and Speed have odd DVs for Ground-type Hidden Power.
    focus = affection = False
    variation = 15
    magnitudes = (MAGNITUDE_BYTE,)

    @property
    def item(self):
        return 'POWER_HERB' if self.move == 'DIG' else 'NONE'

    @property
    def inputs(self):
        return [[12]] * (2 if self.move == 'BONEMERANG' else 1)


def parameters(t):
    return 83, 101, 'POISON', t.defenses[0], 150


def target_hp(t):
    return 500


def inputs(t):
    return [[t.variation] for _ in t.inputs]


def groups():
    for trainer, inverse in product((False, True), repeat=2):
        name = ('trainer_' if trainer else 'player_') + ('inverse' if inverse else 'ordinary')
        rows = []
        for pair, move, item in product(flying_pairs(), powers(), ITEMS):
            rows.append(('_'.join((*pair, move, item)), Trial(trainer, inverse, move, pair, item)))
        for control, pair, item, defender, attacker in (
                ('pure_flying', ('FLYING', 'FLYING'), 'IRON_BALL', 'STEADFAST', 'STEADFAST'),
                ('reversed', ('FLYING', 'POISON'), 'IRON_BALL', 'STEADFAST', 'STEADFAST'),
                ('quarter', ('GRASS', 'BUG'), 'IRON_BALL', 'STEADFAST', 'STEADFAST'),
                ('quad', ('ELECTRIC', 'POISON'), 'IRON_BALL', 'STEADFAST', 'STEADFAST'),
                ('levitate', ('ELECTRIC', 'POISON'), 'NONE', 'LEVITATE', 'STEADFAST'),
                ('levitate_iron', ('ELECTRIC', 'POISON'), 'IRON_BALL', 'LEVITATE', 'STEADFAST'),
                ('mold', ('ELECTRIC', 'POISON'), 'NONE', 'LEVITATE', 'MOLD_BREAKER'),
                ('mold_balloon', ('ELECTRIC', 'POISON'), 'AIR_BALLOON', 'LEVITATE', 'MOLD_BREAKER'),
                ('flying_levitate', ('STEEL', 'FLYING'), 'IRON_BALL', 'LEVITATE', 'STEADFAST')):
            for move in powers():
                rows.append((control + '_' + move, Trial(trainer, inverse, move, pair, item, defender, attacker)))
        yield name, rows
    for trainer in (False, True):
        rows = []
        for inverse, pair, item, attacker, move in product(
                (False, True), (('POISON', 'POISON'), ('POISON', 'FLYING')), ITEMS,
                ('STEADFAST', 'MOLD_BREAKER'), powers()):
            key = '_'.join(('inverse' if inverse else 'ordinary', *pair, item, attacker, move))
            rows.append((key, Trial(trainer, inverse, move, pair, item, 'LEVITATE', attacker)))
        yield ('trainer' if trainer else 'player') + '_levitate', rows


def expected(t):
    scale = 16
    chart = ground_chart(t.inverse)
    for defense in set(t.defenses):
        multiplier = chart.get(defense)
        if multiplier == 'SUPER_EFFECTIVE':
            scale *= 2
        elif multiplier == 'NOT_VERY_EFFECTIVE':
            scale //= 2
        else:
            assert multiplier is None
    messages = [MESSAGES[scale]] if scale in MESSAGES else []
    if t.target_item != 'IRON_BALL':
        if ('FLYING' in t.defenses and not t.inverse) or t.target_item == 'AIR_BALLOON':
            scale, messages = 0, [IMMUNE_MESSAGE]
        elif t.target_ability == 'LEVITATE' and t.actor_ability != 'MOLD_BREAKER':
            scale, messages = 0, ['Levitate', IMMUNE_MESSAGE]
    attack, defense, _, _, _ = parameters(t)
    damage = ((22 * powers()[t.move] * attack // defense // 50 + 2) * scale) // 16
    hits = [max(1, damage)] * len(t.inputs) if scale else []
    return dict(hits=hits, hp_lost=sum(hits), messages=messages,
                pp=[9, 9], user_item='NONE', target_item=t.target_item)


def pack(name, rows):
    trials = dict(groups())[name]
    if [k for k, _ in rows] != [k for k, _ in trials]:
        raise ValueError(f'Missing or reordered Ground matchups in {name}')
    samples = ('POISON_FLYING_EARTHQUAKE_IRON_BALL', 'BUG_FLYING_EARTHQUAKE_IRON_BALL',
               'STEEL_FLYING_BONEMERANG_IRON_BALL', 'GRASS_FLYING_HIDDEN_POWER_IRON_BALL',
               'FIRE_FLYING_DIG_NONE', 'WATER_FLYING_MAGNITUDE_AIR_BALLOON',
               'mold_EARTHQUAKE', 'levitate_iron_MUD_SLAP', 'quad_EARTH_POWER', 'quarter_BULLDOZE',
               'ordinary_POISON_POISON_NONE_STEADFAST_EARTHQUAKE', 'ordinary_POISON_FLYING_NONE_STEADFAST_EARTHQUAKE',
               'inverse_POISON_FLYING_NONE_STEADFAST_EARTHQUAKE', 'inverse_POISON_FLYING_AIR_BALLOON_STEADFAST_EARTHQUAKE',
               'ordinary_POISON_POISON_AIR_BALLOON_STEADFAST_EARTHQUAKE', 'ordinary_POISON_POISON_NONE_MOLD_BREAKER_EARTHQUAKE',
               'inverse_POISON_FLYING_IRON_BALL_STEADFAST_BONEMERANG')
    return dict(turns=len(rows), strikes=sum(len(row['hits']) for _, row in rows), inputs_sha256=digest(trials),
                sha256=digest(rows), samples={key: row for key, row in rows if key in samples})


def verify(report, rom_hash):
    release = json.loads(REFERENCE.read_text())
    if (release['source_commit'] != source.PIN or release['rom_sha256'] != ROM_DIGEST
            or release['symbols_sha256'] != SYM_DIGEST or report.get('source_commit') != source.PIN
            or report.get('production_rom_sha256') != rom_hash):
        raise ValueError('Incorrect source or production ROM for Ground attacks')
    if len(flying_pairs()) != 17 or len(powers()) != 8:
        raise ValueError('Incomplete Ground move or Flying type coverage')
    results = {name: pack(name, [(k, expected(t)) for k, t in trials]) for name, trials in groups()}
    if release['groups'] != results or report.get('groups') != results:
        raise ValueError('Missing or inconsistent Ground damage and effectiveness messages')
