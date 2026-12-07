"""Hit-count trials shared by the release recorder and the Johto emulator."""
import json
from typing import NamedTuple

from action_interrupt_cases import digest
from build_pokemon_learnsets import PIN, ROOT

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/multihit_counts.json'
CATALOG = json.loads((ROOT / 'tools/polished_port/manifests/multihit.json').read_text())
assert CATALOG['source_commit'] == PIN
MOVES = {m['source_move']: m for m in CATALOG['moves']}
VARIABLE = [name for name, move in MOVES.items() if move['source_effect'] == 'EFFECT_MULTI_HIT']
IMMUNE = {'DOUBLE_SLAP': 'GHOST', 'DOUBLE_KICK': 'GHOST', 'BONEMERANG': 'FLYING'}


class Trial(NamedTuple):
    move: str
    trainer: bool
    setup: str
    byte: int = 255

    @property
    def skill(self):
        return self.setup in ('skill', 'stacked', 'protect_skill')

    @property
    def dice(self):
        return self.setup in ('dice', 'stacked', 'unnerve', 'protect_dice')

    @property
    def target_type(self):
        return IMMUNE[self.move] if self.setup == 'immune' else 'WATER'

    @property
    def inputs(self):
        if self.setup == 'retry_twice':
            return [255, 255, 2]
        if self.byte >= 252 and not self.dice:
            return [self.byte, self.byte - 252]
        return [self.byte]


def groups():
    for move in VARIABLE:
        for setup in ('normal', 'dice'):
            # Vary the side independently of the low bit used by Loaded Dice.
            yield f'{move}_{setup}', [(str(b), Trial(move, bool(b.bit_count() & 1), setup, b)) for b in range(256)]
    controls = []
    for move in MOVES:
        for side, trainer in (('player', False), ('trainer', True)):
            setups = ['normal', 'dice', 'skill', 'stacked', 'unnerve', 'protect', 'protect_dice',
                      'protect_skill', 'flinch', 'retry_twice']
            if move in IMMUNE:
                setups.append('immune')
            for setup in setups:
                controls.append((f'{move}_{side}_{setup}', Trial(move, trainer, setup)))
    yield 'controls', controls


def expected(t):
    draws = []
    if t.setup == 'flinch':
        count = 0
    elif t.move not in VARIABLE:
        count = 2
    elif t.skill:
        count = 5
    elif t.dice:
        draws = t.inputs
        count = 4 + (draws[0] & 1)
    else:
        draws = t.inputs
        count = 2 + (draws[-1] % 6) % 4
    hits = 0 if t.setup.startswith('protect') or t.setup == 'immune' else count
    return dict(draws=draws, planned=count, strikes=hits, message=hits,
                actor_pp=10 if t.setup == 'flinch' else 9, target_pp=9)


def pack(name, rows):
    samples = ('0', '1', '251', '252', '255') if name != 'controls' else (
        'DOUBLE_SLAP_player_immune', 'FURY_STRIKES_trainer_retry_twice', 'ICICLE_SPEAR_player_protect_dice',
        'PIN_MISSILE_trainer_stacked', 'ROCK_BLAST_player_flinch', 'DOUBLE_KICK_player_dice',
        'BONEMERANG_trainer_stacked')
    return dict(turns=len(rows), sha256=digest(rows), samples={key: row for key, row in rows if key in samples})
