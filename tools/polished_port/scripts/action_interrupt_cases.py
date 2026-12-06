"""Inputs and outcomes for the release's confusion, attraction and paralysis action checks."""
import hashlib
import json
from typing import NamedTuple

from build_pokemon_learnsets import ROOT

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/action_interrupts.json'
CHECKS = ('confusion', 'attraction', 'paralysis')
BOUNDARIES = (85, 128, 64)
TEXT_EVENTS = (
    ('asleep', 'FastAsleepText', 'STRINGID_PKMNFASTASLEEP'),
    ('woke', 'WokeUpText', 'STRINGID_PKMNWOKEUP'),
    ('confused', 'IsConfusedText', 'STRINGID_PKMNISCONFUSED'),
    ('self_hit', 'HurtItselfText', 'STRINGID_ITHURTCONFUSION'),
    ('in_love', 'InLoveWithText', 'STRINGID_PKMNINLOVE'),
    ('immobilized', 'InfatuationText', 'STRINGID_POLISHED_INFATUATION'),
    ('flinch', 'FlinchedText', 'STRINGID_POLISHED_FLINCHED'),
    ('recharge', 'MustRechargeText', 'STRINGID_PKMNMUSTRECHARGE'),
    ('failed', 'ButItFailedText', 'STRINGID_BUTITFAILED'),
    ('frozen', 'FrozenSolidText', 'STRINGID_PKMNISFROZEN'),
    ('thawed', 'WasDefrostedText', 'STRINGID_POLISHED_DEFROSTED'),
)


class Trial(NamedTuple):
    move: str = 'SEISMIC_TOSS'
    trainer: bool = False
    first: bool = True
    sleep: int = 0
    confused: int = 0
    attracted: bool = False
    paralyzed: bool = False
    rolls: tuple = (85, 127, 64)

    early_bird: bool = False
    scenes: bool = False
    solo: bool = False
    setup: str = 'ordinary'
    thaw_roll: int | None = None
    damage_profile: str = 'staged'
    flinch_ability: str | None = None
    speed_stage: int = 0

    def moves(self):
        if not self.solo and self.move == 'SLEEP_TALK':
            return ['SLEEP_TALK', 'DIG', 'FLY', 'SEISMIC_TOSS']
        return [self.move, 'NONE', 'NONE', 'NONE']


def single(check, byte, move='SEISMIC_TOSS'):
    rolls = [85, 127, 64]
    rolls[CHECKS.index(check)] = byte
    return Trial(move=move, confused=2 if check == 'confusion' else 0, attracted=check == 'attraction',
                 paralyzed=check == 'paralysis', rolls=tuple(rolls))


def groups(moves):
    for check, blocked in zip(CHECKS, (84, 128, 63)):
        yield 'moves_' + check, [(move, single(check, blocked, move)) for move in moves]
        yield 'bytes_' + check, [(str(byte), single(check, byte)) for byte in range(256)]
    turns = []
    # Sleep and paralysis are mutually exclusive major statuses.
    for label, sleep, confused, attracted, paralyzed, rolls in (
            ('confusion_stops', 3, 2, False, False, (84, 0, 0)),
            ('confusion_passes', 3, 2, False, False, (85, 0, 0)),
            ('love_stops', 3, 0, True, False, (0, 128, 0)),
            ('love_passes', 3, 0, True, False, (0, 127, 0)),
            ('self_hit_before_love', 3, 2, True, False, (0, 255, 0)),
            ('love_after_confusion', 3, 2, True, False, (255, 255, 0)),
            ('both_pass', 3, 2, True, False, (85, 127, 0)),
            ('snaps_then_love', 3, 1, True, False, (0, 128, 0)),
            ('wake_then_self_hit', 1, 2, False, False, (84, 0, 0)),
            ('wake_then_fail', 1, 2, True, False, (85, 127, 0)),
            ('self_hit_before_paralysis', 0, 2, True, True, (84, 255, 0)),
            ('love_before_paralysis', 0, 2, True, True, (85, 128, 0)),
            ('paralysis_stops', 0, 2, True, True, (85, 127, 63)),
            ('awake_then_fail', 0, 2, True, True, (85, 127, 64))):
        for trainer in (False, True):
            for first in (True, False):
                key = f"{label}_{'trainer' if trainer else 'player'}_{'first' if first else 'second'}"
                turns.append((key, Trial('SLEEP_TALK', trainer, first, sleep, confused, attracted, paralyzed, rolls)))
    yield 'sleep_talk', turns
    yield 'moves_asleep', [(move, Trial(move=move, sleep=3)) for move in moves]


def expected(trial):
    checks = []
    decrement = 2 if trial.early_bird and trial.setup != 'gas' else 1
    if trial.setup in ('flinch', 'recharge'):
        remaining, blocked = trial.sleep, trial.setup
    else:
        remaining = max(0, trial.sleep - decrement)
        blocked = 'sleep' if remaining and trial.move != 'SLEEP_TALK' else None
    for applies, name, byte, threshold in zip((trial.confused > 1, trial.attracted, trial.paralyzed),
                                               CHECKS, trial.rolls, BOUNDARIES):
        if blocked is None and name == 'paralysis' and trial.setup == 'disabled':
            blocked = 'disabled'
            break
        if blocked is None and applies:
            checks.append([name, byte])
            if (byte >= threshold if name == 'attraction' else byte < threshold):
                blocked = name
                break
    used = [] if blocked else [trial.move]
    if used == ['SLEEP_TALK'] and remaining and not trial.solo:
        used.append('SEISMIC_TOSS')
    return dict(checks=checks, blocked=blocked, pp=10 - bool(used), sleep=remaining, paralyzed=trial.paralyzed,
                self_hit=blocked == 'confusion', target_hp_lost=50 if 'SEISMIC_TOSS' in used else 0,
                used=used, history=['SPLASH'] if trial.trainer else used,
                failed=used == ['SLEEP_TALK'])


def digest(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def pack_group(name, rows):
    return dict(rows=len(rows), sha256=digest(rows)) if name != 'sleep_talk' else dict(rows)
