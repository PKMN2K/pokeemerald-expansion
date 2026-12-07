"""Direct flinch draws in the default release's posthiteffects command."""
import json
from typing import NamedTuple

from action_interrupt_cases import digest
from build_pokemon_learnsets import PIN, ROOT

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/post_hit_flinch.json'
ITEMS = ('KINGS_ROCK', 'RAZOR_FANG')
ORIGINS = (*ITEMS, 'STENCH')
SWEEPS = (*ORIGINS, 'grace_KINGS_ROCK', 'grace_RAZOR_FANG')


def catalog():
    audit = json.loads((ROOT / 'tools/polished_port/manifests/attack_suite.json').read_text())
    assert audit['source_commit'] == PIN
    commands = {e['effect']: e['commands'] for e in audit['effects']}
    hits = {m['source_move']: m for m in audit['moves'] if 'posthiteffects' in commands[m['source_effect']]}
    intrinsic = [n for n, m in hits.items() if 'flinchtarget' in commands[m['source_effect']]]
    sounds = [n for n, m in hits.items() if m['sound']]
    multi = {n: 2 if m['source_effect'] == 'EFFECT_DOUBLE_HIT' else 5 for n, m in hits.items()
             if 'endloop' in commands[m['source_effect']]}
    assert (len(intrinsic), len(sounds), len(multi)) == (13, 3, 7)
    return hits, intrinsic, sounds, multi


HITS, INTRINSIC, SOUNDS, MULTI = catalog()


class Trial(NamedTuple):
    origin: str
    trainer: bool
    setup: str = 'normal'
    move: str = 'SCRATCH'
    byte: int = 9

    @property
    def actor_ability(self):
        if self.origin == 'STENCH' or self.setup == 'stacked':
            return 'STENCH'
        if self.origin.startswith('grace_'):
            return 'SERENE_GRACE'
        if self.setup in ('mold', 'infiltrator', 'sheer_force'):
            return 'MOLD_BREAKER' if self.setup == 'mold' else self.setup.upper()
        return 'SKILL_LINK' if MULTI.get(self.move) == 5 else 'NO_GUARD'

    @property
    def actor_item(self):
        return None if self.origin == 'STENCH' else self.origin.removeprefix('grace_')

    @property
    def target_ability(self):
        if self.setup in ('shield_dust', 'mold'):
            return 'SHIELD_DUST'
        return 'INNER_FOCUS' if self.setup == 'inner_focus' else 'STEADFAST'

    @property
    def target_item(self):
        if self.setup in ('helmet', 'attacker_ko'):
            return 'ROCKY_HELMET'
        if self.setup in ('cloak', 'intrinsic') or self.move == 'BUG_BUZZ':
            return 'COVERT_CLOAK'
        return None

    @property
    def sub_hp(self):
        return 1 if self.setup == 'broken' else 100 if self.setup in ('substitute', 'sound', 'infiltrator') else 0

    @property
    def knockout(self):
        return self.setup in ('attacker_ko', 'target_ko')

    @property
    def rolls(self):
        if self.setup == 'retry_twice':
            return [[255, 255, 2]]
        if self.move in MULTI:
            # One success at either end verifies that a pending flinch never
            # stops subsequent strikes from making their own draws.
            values = [[10] for _ in range(MULTI[self.move])]
            values[0 if self.setup == 'early' else -1] = [9]
            return values
        return [[self.byte]] if self.byte < 200 else [[self.byte, (self.byte - 200) % 25]]


def groups():
    for name in SWEEPS:
        yield name, [(str(b), Trial(name, bool(b & 1), byte=b)) for b in range(256)]
    controls, strikes = [], []
    for origin in ORIGINS:
        for side, trainer in (('player', False), ('trainer', True)):
            prefix = f'{origin}_{side}_'
            setups = ['retry_twice', 'protect', 'substitute', 'broken', 'shield_dust', 'cloak', 'inner_focus',
                      'late', 'helmet', 'attacker_ko', 'target_ko']
            if origin in ITEMS:
                setups.extend(('stacked', 'mold', 'infiltrator', 'sheer_force'))
            for setup in setups:
                move = 'THUNDERBOLT' if setup == 'sheer_force' else 'SCRATCH'
                controls.append((prefix + setup, Trial(origin, trainer, setup, move)))
            for move in INTRINSIC + SOUNDS:
                setup = 'intrinsic' if move in INTRINSIC else 'sound'
                controls.append((prefix + move, Trial(origin, trainer, setup, move)))
            for move, count in MULTI.items():
                if count == 5 and origin == 'STENCH':
                    continue  # Skill Link fixes the strike count in five-hit trials.
                for setup in ('early', 'last'):
                    strikes.append((prefix + move + '_' + setup, Trial(origin, trainer, setup, move)))
    yield 'controls', controls
    yield 'strikes', strikes


def expected(t):
    threshold = 20 if t.actor_ability == 'SERENE_GRACE' else 10
    skipped = t.setup in ('protect', 'substitute', 'shield_dust', 'intrinsic', 'target_ko')
    draws = [] if skipped else [[threshold, rolls, rolls[-1] % 100 < threshold] for rolls in t.rolls]
    flinch = any(event[-1] for event in draws)
    stopped = flinch and not t.knockout and t.setup not in ('late', 'inner_focus')
    hit = 'miss' if t.setup == 'protect' else 'sub' if t.sub_hp else 'target'
    return dict(draws=draws, hit=hit, actor_pp=9, target_pp=10 if stopped or t.knockout else 9,
                speed=int(stopped and t.target_ability == 'STEADFAST'),
                recoil=t.setup in ('helmet', 'attacker_ko'), pending=flinch and t.knockout)


def pack(name, rows):
    samples = ('9', '10', '19', '20', '200', '255') if name in SWEEPS else (
        'KINGS_ROCK_player_broken', 'STENCH_trainer_attacker_ko', 'RAZOR_FANG_player_stacked',
        'STENCH_player_HYPER_VOICE', 'KINGS_ROCK_trainer_retry_twice', 'RAZOR_FANG_player_ICICLE_SPEAR_last',
        'STENCH_trainer_DOUBLE_KICK_early')
    return dict(turns=len(rows), sha256=digest(rows), samples={key: row for key, row in rows if key in samples})
