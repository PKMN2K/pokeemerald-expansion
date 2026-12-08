"""Inputs and independent hit predictions for the release checkhit command."""
import json
from typing import NamedTuple

from action_interrupt_cases import digest
from build_pokemon_learnsets import PIN, default_lines, sources
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from critical_rolls import MULTI, REFERENCE as CRITICAL

REFERENCE = CRITICAL.with_name('accuracy_rolls.json')
ROWS = [[v.strip() for v in line[5:].split(',')] for line in
        default_lines(sources()['data/moves/moves.asm'].split('Moves::', 1)[1]) if line.startswith('move ')]
BASE = {row[0]: int(row[4]) & 255 for row in ROWS}
NORMAL = [row[0] for row in ROWS if row[1] == 'EFFECT_NORMAL_HIT']
FIXED = ('SONIC_BOOM', 'DRAGON_RAGE', 'SEISMIC_TOSS', 'NIGHT_SHADE', 'SUPER_FANG')
assert len(BASE) == 255 and len(NORMAL) == 32 and len(MULTI) == 7


class Trial(NamedTuple):
    move: str
    trainer: bool
    setup: str
    byte: int
    evade: int | None = None
    stage: int = 0

    @property
    def affection(self):
        return self.evade is not None and self.setup != 'disabled'

    @property
    def target_friendship(self):
        return 254 if self.setup == 'below' else 255 if self.evade is not None else 0

    @property
    def actor_ability(self):
        if self.move in MULTI:
            return 'SKILL_LINK'
        return {'guard': 'NO_GUARD', 'eyes': 'COMPOUND_EYES', 'hustle': 'HUSTLE'}.get(self.setup, 'STEADFAST')

    @property
    def target_ability(self):
        return 'NO_GUARD' if self.setup == 'target_guard' else 'STEADFAST'

    @property
    def item(self):
        return {'lens': 'WIDE_LENS', 'immune': 'BLUNDER_POLICY'}.get(self.setup, 'NONE')

    # Keep the later critical command deterministic, even after an accuracy miss.
    focus = False
    variation = None

    @property
    def inputs(self):
        return [[12]] * MULTI.get(self.move, 1)

    def sequence(self, size):
        b = self.byte if size == 100 else self.evade
        if self.setup == 'retry_twice':
            return [255, 255, 2]
        if b >= (200 if size == 100 else 250):
            return [b, 255 - b]
        return [b]


def accuracy(t):
    value = BASE[t.move] * (3 + max(t.stage, 0)) // (3 + max(-t.stage, 0))
    return value * {'eyes': 130, 'hustle': 80, 'lens': 110}.get(t.setup, 100) // 100


def groups():
    for trainer in (False, True):
        side = 'trainer' if trainer else 'player'
        bounds = []
        # At -1 every checked attack has a real hit/miss boundary, even Scratch.
        for move in [*NORMAL, *MULTI, *FIXED]:
            threshold = BASE[move] * 3 // 4
            for b in (threshold - 1, threshold, 100 + threshold - 1, 100 + threshold):
                bounds.append((f'{move}_{b}', Trial(move, trainer, 'boundary', b, stage=-1)))
        yield side + '_boundaries', bounds
        controls = []
        for setup, move in (('guard', 'STONE_EDGE'), ('target_guard', 'STONE_EDGE'), ('always', 'SWIFT'),
                            ('always', 'AERIAL_ACE'), ('protect', 'SCRATCH'), ('flinch', 'SCRATCH'),
                            ('flying', 'SCRATCH'), ('underground', 'SCRATCH'), ('immune', 'SCRATCH'),
                            ('below', 'STONE_EDGE'), ('disabled', 'STONE_EDGE'), ('retry_twice', 'STONE_EDGE')):
            controls.append((setup + '_' + move, Trial(move, trainer, setup, 255, 1 if setup == 'immune' else 0)))
        for setup, move in (('eyes', 'STONE_EDGE'), ('hustle', 'SCRATCH'), ('lens', 'HYDRO_PUMP')):
            for b in (79, 80, 87, 88, 199, 200):
                controls.append((f'{setup}_{b}', Trial(move, trainer, setup, b)))
        for move in ('STONE_EDGE', 'POWER_WHIP', 'AQUA_TAIL', 'SCRATCH'):
            for evasion in (None, 0, 1):
                controls.append((f'boost_{move}_{evasion}', Trial(move, trainer, 'boost', 255, evasion, 6)))
        # A real miss against an immune target still consumes Blunder Policy.
        for move in ('SCRATCH', 'SONIC_BOOM', 'DOUBLE_KICK', 'FURY_STRIKES'):
            threshold = BASE[move] * 3 // 4
            for b, evade in ((threshold - 1, 1), (threshold, 1), (threshold - 1, 0)):
                controls.append((f'immune_{move}_{b}_{evade}', Trial(move, trainer, 'immune', b, evade, -1)))
        yield side + '_controls', controls
        for move, stage in (('STONE_EDGE', 0), ('SCRATCH', 0), ('DRAGON_PULSE', -1)):
            yield side + '_' + move, [(str(b), Trial(move, trainer, 'sweep', b, stage=stage)) for b in range(256)]
        yield side + '_affection', [(str(b), Trial('STONE_EDGE', trainer, 'affection', 79 + b % 2, b))
                                   for b in range(256)]


def expected(t):
    checks = []
    stopped = t.setup in ('protect', 'flinch', 'flying', 'underground')
    if not stopped and t.setup not in ('guard', 'target_guard', 'always'):
        if t.affection and t.target_friendship == 255:
            seq = t.sequence(10)
            stopped = seq[-1] % 10 == 0
            checks.append([10, 1, seq, stopped])
        if not stopped and accuracy(t) < 256:
            seq = t.sequence(100)
            stopped = seq[-1] % 100 >= accuracy(t)
            checks.append([100, accuracy(t), seq, not stopped])
    hit = not stopped and t.setup != 'immune'
    strikes = MULTI.get(t.move, 1) if hit else 0
    critical = 0 if t.move in FIXED or t.setup == 'flinch' else max(1, strikes)
    row = dict(checks=checks, critical=critical, strikes=strikes, hurt=hit, pp=[10 if t.setup == 'flinch' else 9, 9])
    if t.item == 'BLUNDER_POLICY':
        row.update(consumed=stopped, speed=2 if stopped else 0)
    return row


def pack(name, rows):
    samples = {'0', '79', '80', '199', '200', '249', '250', '255', 'retry_twice_STONE_EDGE', 'boost_POWER_WHIP_None',
               'boost_AQUA_TAIL_1', 'immune_SCRATCH_74_1', 'immune_SCRATCH_75_1', 'immune_SCRATCH_74_0',
               'below_STONE_EDGE', 'always_SWIFT', 'FURY_STRIKES_62', 'FURY_STRIKES_63'}
    return dict(turns=len(rows), sha256=digest(rows), samples={k: row for k, row in rows if k in samples})


def verify(report, rom_hash):
    release = json.loads(REFERENCE.read_text())
    if (release['source_commit'] != PIN or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
            or report.get('source_commit') != PIN or report.get('production_rom_sha256') != rom_hash):
        raise ValueError('incorrect source or production ROM for accuracy')
    cases = dict(groups())
    if len(cases) != 12 or set(release['groups']) != set(cases) or report.get('groups') != release['groups']:
        raise ValueError('incorrect accuracy rolls or turn outcomes')
    for name, trials in cases.items():
        if release['groups'][name] != pack(name, [(key, expected(t)) for key, t in trials]):
            raise ValueError(f'incorrect hit checks for {name}')
        if name.endswith('_boundaries'):
            if len(trials) != 176 or {t.move for _, t in trials} != set(NORMAL) | set(MULTI) | set(FIXED):
                raise ValueError(f'incomplete move coverage for {name}')
        elif name.endswith('_controls'):
            if len(trials) != 54:
                raise ValueError(f'incomplete bypass or modifier controls for {name}')
        elif [t.evade if name.endswith('_affection') else t.byte for _, t in trials] != list(range(256)):
            raise ValueError(f'incomplete accuracy byte sweep for {name}')
