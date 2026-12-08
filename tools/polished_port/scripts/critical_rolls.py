"""Critical-roll inputs shared by the pinned release and Johto battle replays."""
import json
from typing import NamedTuple

from action_interrupt_cases import digest
from build_pokemon_learnsets import PIN, ROOT
from trainer_pivot_cases import release_move_records

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/critical_rolls.json'
MOVES = {m['source_move']: m for m in release_move_records()}
CORE = json.loads((ROOT / 'tools/polished_port/manifests/battle_core.json').read_text())
MULTIHIT = json.loads((ROOT / 'tools/polished_port/manifests/multihit.json').read_text())
assert CORE['source_commit'] == MULTIHIT['source_commit'] == PIN
HIGH = CORE['rules']['critical_high_moves']
MULTI = {m['source_move']: 5 if m['source_effect'] == 'EFFECT_MULTI_HIT' else 2 for m in MULTIHIT['moves']}


class Trial(NamedTuple):
    move: str
    trainer: bool
    setup: str
    byte: int
    affection: bool = False
    variation: int | None = None

    @property
    def focus(self):
        return self.setup in ('focus', 'guaranteed', 'guaranteed_armor')

    @property
    def actor_ability(self):
        if self.setup in ('luck', 'stacked'):
            return 'SUPER_LUCK'
        if self.setup in ('flying', 'underground', 'accuracy'):
            return 'STEADFAST'
        if self.setup == 'mold':
            return 'MOLD_BREAKER'
        return 'SKILL_LINK' if self.move in MULTI else 'NO_GUARD'

    @property
    def target_ability(self):
        if self.setup in ('soundproof', 'armor_tail'):
            return self.setup.upper()
        if self.setup in ('armor', 'guaranteed_armor', 'mold'):
            return 'BATTLE_ARMOR'
        return 'SHELL_ARMOR' if self.setup == 'shell' else 'STEADFAST'

    @property
    def item(self):
        return {'scope': 'SCOPE_LENS', 'razor': 'RAZOR_CLAW', 'stacked': 'SCOPE_LENS'}.get(self.setup, 'NONE')

    @property
    def inputs(self):
        if self.setup == 'retry_twice':
            return [[255, 255, 2]]
        if self.move in MULTI:
            # Alternate the critical and normal strikes, starting in either phase.
            return [[240 + ((self.byte + n) & 1), (self.byte + n) & 1] for n in range(MULTI[self.move])]
        return [[self.byte, self.byte - 240] if self.byte >= 240 else [self.byte]]


def groups():
    boundaries = {'scope': (2, 3), 'razor': (2, 3), 'luck': (2, 3), 'stacked': (11, 12), 'retry_twice': (255,)}
    for trainer in (False, True):
        side = 'trainer' if trainer else 'player'
        controls = []
        for move in HIGH:
            for b in (2, 3):
                controls.append((f'{move}_{b}', Trial(move, trainer, 'normal', b)))
        for setup in ('armor', 'shell', 'mold', 'guaranteed', 'guaranteed_armor', 'luck', 'scope', 'razor',
                      'stacked', 'retry_twice', 'below', 'flinch', 'protect', 'immune', 'substitute'):
            move = 'SLASH' if setup in ('guaranteed', 'guaranteed_armor', 'retry_twice') else 'SCRATCH'
            for b in boundaries.get(setup, (0,)):
                controls.append((f'{setup}_{b}', Trial(move, trainer, setup, b, setup == 'below')))
        yield side, controls
        yield side + '_strikes', [(f'{move}_{b}', Trial(move, trainer, 'normal', b)) for move in MULTI for b in (0, 1)]
    misses = (('accuracy', 'STONE_EDGE'), ('flying', 'SCRATCH'), ('underground', 'SCRATCH'),
              ('armor_tail', 'QUICK_ATTACK'), ('soundproof', 'HYPER_VOICE'), ('protect', 'SEISMIC_TOSS'),
              ('immune', 'SEISMIC_TOSS'))
    yield 'misses', [(f'{side}_{setup}', Trial(move, bool(side), setup, 240))
                     for side in range(2) for setup, move in misses]
    for affection in (False, True):
        for stage, (move, setup) in enumerate((('SCRATCH', 'normal'), ('SLASH', 'normal'), ('SCRATCH', 'focus'))):
            yield f'stage_{stage}' + ('_affection' if affection else ''), [
                (str(b), Trial(move, bool(b.bit_count() & 1), setup, b, affection)) for b in range(256)]


def expected(t):
    stage = int(t.move in HIGH) + 2 * t.focus + int(t.item != 'NONE') + int(t.actor_ability == 'SUPER_LUCK')
    threshold = CORE['rules']['critical_numerators'][min(stage, 3)]
    if t.affection and t.setup != 'below':
        threshold *= 2
    # Protection and type immunity reach the roll. checkpriority, the two
    # armor abilities and scripts without a critical command skip it.
    blocked = (t.setup in ('armor', 'shell', 'guaranteed_armor', 'flinch', 'armor_tail', 'soundproof')
               or t.move == 'SEISMIC_TOSS')
    missed = t.setup in ('protect', 'immune', 'flinch', 'flying', 'underground', 'accuracy', 'armor_tail', 'soundproof')
    draws = [] if blocked or stage >= 3 else [[threshold, seq, seq[-1] % 24 < threshold] for seq in t.inputs]
    critical = [] if missed else [not blocked and (stage >= 3 or row[-1] % 24 < threshold) for row in t.inputs]
    return dict(draws=draws, critical=critical, messages=sum(critical), counter=0 if t.trainer else sum(critical),
                hit='miss' if missed else 'sub' if t.setup == 'substitute' else 'target',
                actor_pp=10 if t.setup == 'flinch' else 9, target_pp=9)


def pack(name, rows):
    samples = ('0', '239', '240', '255') if name.startswith('stage_') else (
        '0_accuracy', '1_soundproof', 'guaranteed_0', 'retry_twice_255', 'armor_0', 'protect_0', 'DOUBLE_KICK_0', 'FURY_STRIKES_1')
    return dict(turns=len(rows), sha256=digest(rows), samples={key: row for key, row in rows if key in samples})
