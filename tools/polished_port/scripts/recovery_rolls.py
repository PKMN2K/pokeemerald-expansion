"""End-of-turn status cures and Harvest in Polished Crystal trainer singles."""
from functools import lru_cache
import json
from typing import NamedTuple

from action_interrupt_cases import digest
from build_pokemon_learnsets import PIN, ROOT
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from test_suite3_contexts_emulator import draws, first_bytes

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/recovery_rolls.json'
CHECKS = ('affection', 'shed_skin', 'harvest')
ITEMS = ('NONE', 'ORAN_BERRY', 'WHITE_HERB', 'FOCUS_BAND')
STATUS = {'NONE': 0, 'POISON': 8, 'BURN': 16}


class Trial(NamedTuple):
    trainer: bool
    seed: int
    ability: str = 'STEADFAST'
    status: str = 'POISON'
    friendship: int = 0
    disabled: bool = False
    weather: str = 'NONE'
    other: str = 'STEADFAST'
    held: str = 'NONE'
    used: str = 'NONE'


@lru_cache
def byte_seeds():
    # RandomByteBelow takes the high byte of Random(). PolishedRandomRange
    # takes the low byte, as in the other affection checks.
    seeds = {}
    for seed in range(10000):
        seeds.setdefault(next(draws(seed)) >> 8, seed)
        if len(seeds) == 256:
            return tuple(seeds[i] for i in range(256))
    raise ValueError('Missing a raw recovery byte')


def controls(trainer):
    def shed(seed, **kwargs):
        return Trial(trainer, seed, 'SHED_SKIN', **kwargs)

    def harvest(seed, **kwargs):
        return Trial(trainer, seed, 'HARVEST', status='NONE', **{'used': 'ORAN_BERRY', **kwargs})

    for value in (76, 77):
        seed = byte_seeds()[value]
        yield f'healthy_{value}', shed(seed, status='NONE')
        yield f'burn_{value}', shed(seed, status='BURN')
    for friendship in (179, 180, 219, 220, 254, 255):
        yield f'friendship_{friendship}', Trial(trainer, 1, friendship=friendship)
    yield 'disabled', Trial(trainer, 1, friendship=255, disabled=True)
    yield 'affection_healthy', Trial(trainer, 1, friendship=255, status='NONE')
    yield 'retry_twice', Trial(trainer, 29903771, friendship=220)
    for seed in (1, 5, 6, 882, 29903771):
        yield f'combined_{seed}', shed(seed, friendship=220)
    yield 'gas_shed', shed(0, other='NEUTRALIZING_GAS')
    yield 'gas_affection', shed(1, friendship=220, other='NEUTRALIZING_GAS')
    yield 'hydration', Trial(trainer, 0, 'HYDRATION', weather='RAIN')
    yield 'hydration_cloud', Trial(trainer, 0, 'HYDRATION', weather='RAIN', other='CLOUD_NINE')
    for value in (127, 128):
        seed = byte_seeds()[value]
        yield f'sun_{value}', harvest(seed, weather='SUN')
        yield f'cloud_{value}', harvest(seed, weather='SUN', other='CLOUD_NINE')
        yield f'rain_{value}', harvest(seed, weather='RAIN')
    yield 'gas_harvest', harvest(0, other='NEUTRALIZING_GAS')
    yield 'occupied', harvest(0, held='FOCUS_BAND')
    yield 'sun_occupied', harvest(0, weather='SUN', held='FOCUS_BAND')
    yield 'empty', harvest(0, used='NONE')
    yield 'nonberry', harvest(0, used='WHITE_HERB')
    yield 'sun_nonberry', harvest(0, used='WHITE_HERB', weather='SUN')


def groups():
    for trainer in (False, True):
        prefix = 'trainer_' if trainer else 'player_'
        yield prefix + 'controls', list(controls(trainer))
        for check, trial in zip(CHECKS, (Trial(trainer, 0, friendship=220), Trial(trainer, 0, 'SHED_SKIN'),
                                        Trial(trainer, 0, 'HARVEST', status='NONE', used='ORAN_BERRY'))):
            seeds = first_bytes() if check == 'affection' else byte_seeds()
            yield prefix + check, [(str(b), trial._replace(seed=seed)) for b, seed in enumerate(seeds)]


def expected(t):
    stream = draws(t.seed)
    checks = []
    status, held, used = t.status, t.held, t.used
    ability = 'NONE' if t.other == 'NEUTRALIZING_GAS' else t.ability
    weather = 'NONE' if t.other == 'CLOUD_NINE' else t.weather
    if t.friendship >= 220 and not t.disabled:
        raw = [next(stream) & 255]
        while raw[-1] == 255:
            raw.append(next(stream) & 255)
        checks.append(['affection', raw])
        if raw[-1] % 5 == 0:
            status = 'NONE'
    if ability == 'SHED_SKIN':
        byte = next(stream) >> 8
        checks.append(['shed_skin', [byte]])
        if byte < 77:
            status = 'NONE'
    if ability == 'HYDRATION' and weather == 'RAIN':
        status = 'NONE'
    hp = 160 - {'NONE': 0, 'POISON': 20, 'BURN': 10}[status]
    if ability == 'HARVEST':
        passed = weather == 'SUN'
        if not passed:
            byte = next(stream) >> 8
            checks.append(['harvest', [byte]])
            passed = byte < 128
        if passed and held == 'NONE' and used == 'ORAN_BERRY':
            held, used = used, 'NONE'
    return dict(checks=checks, status=status, hp=hp, held=held, used=used, pp=[9, 9])


def pack(rows):
    samples = {'0', '1', '76', '77', '127', '128', '254', '255', 'combined_1', 'combined_882',
               'retry_twice', 'healthy_76', 'sun_128', 'cloud_128', 'occupied', 'gas_harvest'}
    return dict(battles=len(rows), sha256=digest(rows),
                samples={key: row for key, row in rows if key in samples})


def verify(report, rom_hash):
    release = json.loads(REFERENCE.read_text())
    if (release['source_commit'] != PIN or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
            or report.get('source_commit') != PIN or report.get('production_rom_sha256') != rom_hash):
        raise ValueError('incorrect source or production ROM for end-of-turn recovery')
    cases = dict(groups())
    if len(cases) != 8 or set(cases) != set(release['groups']) or report.get('groups') != release['groups']:
        raise ValueError('missing or inconsistent recovery evidence')
    for name, trials in cases.items():
        rows = [(key, expected(t)) for key, t in trials]
        if name.endswith('_controls'):
            if len(rows) != 34 or len(dict(rows)) != 34:
                raise ValueError(f'incomplete recovery controls for {name}')
        elif [row['checks'][0][1][0] for _, row in rows] != list(range(256)):
            raise ValueError(f'incomplete recovery sweep for {name}')
        if pack(rows) != release['groups'][name]:
            raise ValueError(f'wrong end-of-turn recovery results for {name}')
