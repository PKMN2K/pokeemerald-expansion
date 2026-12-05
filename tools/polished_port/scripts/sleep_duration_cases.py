"""Trainer turns covering the release's two sleep-duration rolls and fixed Rest."""
from typing import NamedTuple

from action_interrupt_cases import digest
from build_pokemon_learnsets import ROOT

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/sleep_durations.json'
SLEEP_MOVES = ('SING', 'SLEEP_POWDER', 'HYPNOSIS', 'SPORE')


class Trial(NamedTuple):
    source: str
    trainer: bool
    first: bool
    rolls: tuple

    @property
    def move(self):
        return 'SCRATCH' if self.source == 'EFFECT_SPORE' else self.source

    @property
    def targets_other(self):
        return self.source in SLEEP_MOVES


def groups():
    # FF is the sole rejected byte. Retain both one and two consecutive retries.
    sequences = [(i,) for i in range(255)] + [(255, 0), (255, 1), (255, 255, 2)]
    for source in (*SLEEP_MOVES, 'EFFECT_SPORE'):
        yield source, [('-'.join(f'{b:02x}' for b in rolls), Trial(source, bool(i & 1), bool(i & 2), rolls))
                       for i, rolls in enumerate(sequences)]
    yield 'REST', [(f"{'trainer' if side else 'player'}_{'first' if first else 'second'}", Trial('REST', side, first, ()))
                   for side in (False, True) for first in (False, True)]


def expected(t):
    stored = 3 if t.source == 'REST' else (2 if t.targets_other else 1) + t.rolls[-1] % 3
    other_blocked = t.targets_other and t.first
    return dict(rolls=list(t.rolls), stored=stored, remaining=stored - other_blocked,
                actor_pp=9, other_pp=10 if other_blocked else 9, actor_first=t.first,
                contact_hit=t.source == 'EFFECT_SPORE', healed=t.source == 'REST')


def pack(source, rows):
    samples = dict(rows) if source == 'REST' else {k: v for k, v in rows if k in ('00', '01', 'fe', 'ff-00', 'ff-01', 'ff-ff-02')}
    return dict(turns=len(rows), sha256=digest(rows), samples=samples)
