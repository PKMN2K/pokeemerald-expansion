"""Compare the three release binding moves through their first end-of-turn check."""
import json
from typing import NamedTuple

from action_interrupt_cases import digest
from build_pokemon_learnsets import PIN
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from critical_rolls import REFERENCE as CRITICAL

REFERENCE = CRITICAL.with_name('binding_rolls.json')
MOVES = ('WRAP', 'FIRE_SPIN', 'WHIRLPOOL')
CONTROLS = ('flinch', 'protect', 'flying', 'miss', 'critical', 'guard', 'armor', 'bond',
            'grip_claw', 'binding_band', 'magic_guard', 'shield_dust', 'covert_cloak',
            'sheer_force', 'substitute', 'fragile', 'guard_sub', 'infiltrator', 'infiltrator_break',
            'repeat', 'release', 'pause')


class Trial(NamedTuple):
    move: str
    trainer: bool
    setup: str
    byte: int

    focus = False
    affection = False
    target_friendship = 0
    evade = None
    stage = 0
    variation = 15

    @property
    def actor_ability(self):
        if self.setup in ('infiltrator', 'infiltrator_break'):
            return 'INFILTRATOR'
        return {'guard': 'NO_GUARD', 'guard_sub': 'NO_GUARD', 'bond': 'PARENTAL_BOND',
                'sheer_force': 'SHEER_FORCE'}.get(self.setup, 'STEADFAST')

    @property
    def target_ability(self):
        return {'armor': 'BATTLE_ARMOR', 'magic_guard': 'MAGIC_GUARD', 'pause': 'MAGIC_GUARD',
                'shield_dust': 'SHIELD_DUST'}.get(self.setup, 'STEADFAST')

    @property
    def item(self):
        return self.setup.upper() if self.setup in ('grip_claw', 'binding_band') else 'NONE'

    @property
    def target_item(self):
        return 'COVERT_CLOAK' if self.setup == 'covert_cloak' else 'NONE'

    @property
    def sub_hp(self):
        return {'substitute': 100, 'fragile': 1, 'guard_sub': 100, 'infiltrator': 100,
                'infiltrator_break': 1}.get(self.setup, 0)

    @property
    def prior(self):
        return {'repeat': 3, 'release': 1, 'pause': 1}.get(self.setup, 0)

    @property
    def prior_move(self):
        # A different current trap catches accidental replacement of its identity.
        return MOVES[MOVES.index(self.move) - 1] if self.prior else None

    def sequence(self, size):
        assert size == 100
        return [90 if self.setup == 'miss' else 89]

    @property
    def inputs(self):
        if self.setup == 'bond':
            return [[12], [0]]
        return [[0 if self.setup == 'critical' else 12]]


def inputs(t):
    return [[t.variation] for _ in t.inputs]


def parameters(t):
    return 83, 101, 'POISON', 'GHOST' if t.setup == 'immune' else 'NORMAL', 150


def target_hp(t):
    return 247


def groups():
    for trainer in (False, True):
        side = 'trainer' if trainer else 'player'
        controls = []
        for move in MOVES:
            setups = CONTROLS + (('immune',) if move == 'WRAP' else ())
            for setup in setups:
                for byte in (0, 255):
                    controls.append((f'{move}_{setup}_{byte}', Trial(move, trainer, setup, byte)))
        yield side + '_controls', controls
        for move in MOVES:
            yield f'{side}_{move}', [(str(b), Trial(move, trainer, 'sweep', b)) for b in range(256)]


def expected(t):
    blocked = t.setup == 'flinch'
    sub_blocks = t.sub_hp > 0 and t.actor_ability != 'INFILTRATOR'
    missed = sub_blocks or t.setup in ('miss', 'protect', 'immune', 'flying')
    checks, critical, variation, damage = [], [], [], []
    if not blocked and not sub_blocks and t.setup not in ('protect', 'flying', 'guard'):
        checks.append([100, 90, t.sequence(100), t.setup != 'miss'])
    for index, seq in enumerate(t.inputs):
        if blocked:
            break
        crit = t.setup != 'armor' and seq[0] == 0
        if t.setup != 'armor':
            critical.append([1, seq, crit])
        if t.setup == 'immune':
            continue
        power = 15 if t.move == 'WRAP' else 40
        value = 22 * power * 83
        if crit:
            value = value * 3 // 2
        value = value // 101 // 50 + 2
        if index:
            value = max(1, value // 4)
        if value >= 2:
            variation.append([len(critical), value, [15], value])
        if not missed:
            damage.append(value)

    sub = min(t.sub_hp, sum(damage))
    direct = 0 if sub else sum(damage)
    draws = []
    count, move = t.prior, t.prior_move
    if damage and not count:
        move = t.move
        if t.item == 'GRIP_CLAW':
            count = 7
        else:
            draws.append([len(damage), t.byte])
            count = 4 + (t.byte & 1)
    before = [move, count, direct]
    residual = 0
    if count and t.target_ability != 'MAGIC_GUARD' and t.setup != 'infiltrator':
        count -= 1
        if count:
            residual = target_hp(t) // (6 if t.item == 'BINDING_BAND' else 8)
    messages = sum(event[-1] for event in critical) if damage else 0
    return dict(checks=checks, critical=critical, variation=variation, damage=damage, messages=messages,
                counter=0 if t.trainer else messages, substitute=sub, target=direct + residual,
                pp=[10 if blocked else 9, 9], draws=draws, before=before, after=[move if count else None, count])


def check(t, row):
    assert row == expected(t), (t, row, expected(t))


def pack(name, rows):
    samples = {'0', '1', '254', '255', 'WRAP_grip_claw_0', 'FIRE_SPIN_binding_band_255',
               'WHIRLPOOL_fragile_0', 'WRAP_bond_255', 'WRAP_miss_0', 'FIRE_SPIN_infiltrator_0',
               'WRAP_guard_sub_255', 'WHIRLPOOL_infiltrator_break_255',
               'WHIRLPOOL_release_0', 'FIRE_SPIN_pause_255', 'WHIRLPOOL_repeat_255', 'WRAP_immune_0'}
    return dict(turns=len(rows), draws=sum(len(r['draws']) for _, r in rows), sha256=digest(rows),
                samples={key: row for key, row in rows if key in samples})


def verify(report, rom_hash):
    release = json.loads(REFERENCE.read_text())
    if (release['source_commit'] != PIN or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
            or report.get('source_commit') != PIN or report.get('production_rom_sha256') != rom_hash):
        raise ValueError('incorrect source or production ROM for binding moves')
    results = {}
    for name, trials in groups():
        rows = [(key, expected(t)) for key, t in trials]
        if name.endswith('_controls'):
            if len(rows) != 134:
                raise ValueError('incomplete binding controls for ' + name)
        elif [row['draws'][0][1] for _, row in rows] != list(range(256)):
            raise ValueError('incomplete binding byte sweep for ' + name)
        results[name] = pack(name, rows)
    if len(results) != 8 or release['groups'] != results or report.get('groups') != results:
        raise ValueError('incorrect binding rolls, duration or residual damage')
