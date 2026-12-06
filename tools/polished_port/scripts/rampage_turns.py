"""Release rampage length, interruption and fatigue in live trainer battles."""
import json
from typing import NamedTuple

from action_interrupt_cases import digest
from build_pokemon_learnsets import PIN, ROOT

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/rampage_turns.json'
MOVES = ('THRASH', 'PETAL_DANCE', 'OUTRAGE')
INTERRUPTS = ('flinch', 'mid_flinch', 'own_tempo', 'gas', 'confused', 'substitute',
              'recharge', 'sleep', 'mid_sleep', 'disabled', 'attraction', 'paralysis')


class Trial(NamedTuple):
    move: str
    setup: str
    trainer: bool
    first: bool
    scenes: bool
    length: int
    fatigue: int

    @property
    def turns(self):
        return 2 + (self.length & 1) if self.setup == 'complete' else 1


def groups():
    catalog = json.loads((ROOT / 'tools/polished_port/manifests/attack_suite.json').read_text())
    found = tuple(row['source_move'] for row in catalog['moves'] if row['source_effect'] == 'EFFECT_RAMPAGE')
    if catalog['source_commit'] != PIN or found != MOVES:
        raise ValueError('Unexpected release rampage moves')
    # A trainer lock leaves the player's Fight menu available after each hit.
    # Cycle the second byte independently of the first byte's low bit.
    for move in MOVES:
        yield move, [(str(b), Trial(move, 'complete', True, bool(b & 2), False, b, (b >> 1) | ((b & 1) << 7)))
                     for b in range(256)]
    yield 'protected', [(f"{move}_{'on' if scenes else 'off'}", Trial(move, 'protected', True, False, scenes, 1, 0))
                        for move in MOVES for scenes in (False, True)]
    yield 'controls', [
        (f"{move}_{setup}_{'trainer' if trainer else 'player'}_{'first' if first else 'second'}_{'on' if scenes else 'off'}",
         Trial(move, setup, trainer, first, scenes, 0, 2 * int(trainer) + int(first)))
        for move in MOVES for setup in INTERRUPTS for trainer in (False, True)
        for first in (True, False) for scenes in (False, True)]


def expected(trial):
    turns = []
    for i in range(trial.turns):
        complete = trial.setup == 'complete'
        remaining = trial.turns - 1 - i
        events = []
        if complete or trial.setup == 'protected':
            events.append('used')
            if i == 0:
                events.append(['length', trial.length])
        elif trial.setup in ('recharge', 'disabled', 'attraction', 'paralysis'):
            events.append(trial.setup)
        elif trial.setup in ('sleep', 'mid_sleep'):
            events.append('sleep')
        else:
            events.append('flinch')
        timer = 3 if trial.setup == 'confused' else 0
        if not remaining and trial.setup not in ('mid_flinch', 'mid_sleep', 'own_tempo', 'confused', 'protected'):
            events.append(['fatigue', trial.fatigue])
            timer = 2 + (trial.fatigue & 3)
            if trial.scenes:
                events.append('animation')
            events.append('fatigue_text')
        turns.append(dict(events=events, remaining=remaining, confused=timer,
                          pp=9 if complete or trial.setup == 'protected' else 10, hit=complete))
    return turns


def pack(name, rows):
    return dict(battles=len(rows), turns=sum(len(turns) for _, turns in rows), sha256=digest(rows),
                samples={k: t for k, t in rows if k in ('0', '1', '254', '255')
                         or k.startswith('THRASH_') and k.endswith('_player_first_on')})
