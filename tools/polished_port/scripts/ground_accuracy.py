"""Ground accuracy, immunity priority and Blunder Policy on the release cartridge."""
from itertools import product
import json
from typing import NamedTuple

import accuracy_rolls
import ground_matchups as ground
from action_interrupt_cases import digest
from build_pokemon_learnsets import PIN
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from ground_matchups import inputs, parameters, target_hp

REFERENCE = ground.REFERENCE.with_name('ground_accuracy.json')
MISS = 'attack missed'
POLICY = 'Blunder Policy raised Speed'
PLAYER_EVADED = "avoided at the player's shout"
TRAINER_EVADED = "avoided at the trainer's shout"
GROUND_MESSAGES = {**ground.GROUND_MESSAGES, 3: MISS, 5: POLICY, 6: PLAYER_EVADED, 7: TRAINER_EVADED}

POISON = ('POISON', 'POISON')
FLYING = ('POISON', 'FLYING')


class Trial(NamedTuple):
    trainer: bool
    inverse: bool
    move: str
    defenses: tuple
    target_item: str
    target_ability: str
    actor_ability: str
    roll: tuple
    stage: int = -1
    evade: int | None = None

    setup, focus = 'ground', False
    variation, magnitudes = 15, (ground.MAGNITUDE_BYTE,)

    @property
    def inputs(self):
        return [[12]] * (2 if self.move == 'BONEMERANG' else 1)

    @property
    def affection(self):
        return self.evade is not None

    @property
    def target_friendship(self):
        return 255 if self.affection else 0

    @property
    def item(self):
        return 'POWER_HERB' if self.move == 'DIG' else 'BLUNDER_POLICY'

    def sequence(self, size):
        return list(self.roll) if size == 100 else [self.evade]


def groups():
    for trainer, inverse in product((False, True), repeat=2):
        trials = []
        for move in ground.powers():
            threshold = accuracy_rolls.BASE[move] * 3 // 4
            for name, types, item, ability, actor in (
                    ('levitate', POISON, 'NONE', 'LEVITATE', 'STEADFAST'),
                    ('flying', FLYING, 'NONE', 'LEVITATE', 'STEADFAST'),
                    ('balloon', POISON, 'AIR_BALLOON', 'LEVITATE', 'STEADFAST'),
                    ('iron', FLYING, 'IRON_BALL', 'LEVITATE', 'STEADFAST'),
                    ('mold', POISON, 'NONE', 'LEVITATE', 'MOLD_BREAKER'),
                    ('open', POISON, 'NONE', 'STEADFAST', 'STEADFAST')):
                for outcome, roll in [('hit', (threshold - 1,)), ('miss', (threshold,))]:
                    trial = Trial(trainer, inverse, move, types, item, ability, actor, roll)
                    trials.append((f'{name}_{move}_{outcome}', trial))
        # Raw bytes >= 200 must be rejected before reducing the next byte.
        # Bonemerang can miss at neutral accuracy. A successful hit checks accuracy once.
        for name, types in [('levitate', POISON), ('flying', FLYING)]:
            for key, roll in [('hit', (255, 189)), ('miss', (200, 190))]:
                trials.append((f'{name}_BONEMERANG_retry_{key}', Trial(
                    trainer, inverse, 'BONEMERANG', types, 'NONE', 'LEVITATE', 'STEADFAST', roll, 0)))
        # Distinguish affection evasion from an ordinary miss and exercise the
        # typeless matchup that Hidden Power retains when its type command exits early.
        for move, (name, types, item), evade in product(('EARTHQUAKE', 'HIDDEN_POWER', 'MAGNITUDE'),
                [('levitate', POISON, 'NONE'), ('balloon', POISON, 'AIR_BALLOON'), ('ghost', ('GHOST', 'GHOST'), 'NONE')],
                (0, 1)):
            trials.append((f'{name}_{move}_affection_{evade}', Trial(
                trainer, inverse, move, types, item, 'LEVITATE', 'STEADFAST', (99,), evade=evade)))
        yield ('trainer_' if trainer else 'player_') + ('inverse' if inverse else 'ordinary'), trials


def expected(t):
    checks = []
    evaded = t.evade == 0
    if t.affection:
        checks.append([10, 1, t.sequence(10), evaded])
    missed = evaded
    if not evaded:
        threshold = accuracy_rolls.accuracy(t)
        passed = t.roll[-1] % 100 < threshold
        checks.append([100, threshold, t.sequence(100), passed])
        missed = not passed
    row = ground.expected(t)
    damage = row['hits']
    levitate = row['messages'] == ['Levitate', ground.IMMUNE_MESSAGE]
    if t.move == 'HIDDEN_POWER':
        row['hidden_type'] = 'UNKNOWN_T' if missed else 'GROUND'
    if missed and t.move == 'HIDDEN_POWER':
        # BattleCommand_hiddenpower returns on wAttackMissed. These Poison,
        # Flying and Ghost trials all take neutral discarded damage from UNKNOWN_T.
        levitate = False
        attack, defense, _, _, _ = parameters(t)
        damage = [22 * ground.powers()[t.move] * attack // defense // 50 + 2]
    policy = missed and not levitate and t.item == 'BLUNDER_POLICY'
    if missed:
        if not levitate:
            reason = (PLAYER_EVADED if t.trainer else TRAINER_EVADED) if evaded else MISS
            row['messages'] = [reason, POLICY] if policy else [reason]
        row.update(hits=[], hp_lost=0)
    strikes = max(1, len(row['hits']))
    row.update(checks=checks, critical=[[1, [12], False] for _ in range(strikes)],
               variation=[[i + 1, n, [t.variation], n] for i, n in enumerate(damage[:strikes])],
               magnitude=[[len(checks), 1, ground.MAGNITUDE_BYTE, ground.powers()['MAGNITUDE'], 7]]
               if t.move == 'MAGNITUDE' else [], speed=2 if policy else 0,
               user_item='NONE' if policy or t.item == 'POWER_HERB' else t.item)
    return row


def pack(name, rows):
    trials = dict(groups())[name]
    if [k for k, _ in rows] != [k for k, _ in trials]:
        raise ValueError(f'Missing or reordered Ground accuracy trials in {name}')
    samples = {'levitate_EARTHQUAKE_miss', 'flying_EARTHQUAKE_miss', 'balloon_EARTHQUAKE_hit',
               'open_BONEMERANG_hit', 'levitate_BONEMERANG_retry_miss', 'mold_BONEMERANG_miss',
               'levitate_HIDDEN_POWER_hit', 'levitate_HIDDEN_POWER_miss', 'ghost_HIDDEN_POWER_affection_0',
               'balloon_MAGNITUDE_affection_0', 'iron_DIG_miss'}
    return dict(turns=len(rows), inputs_sha256=digest(trials), sha256=digest(rows),
                samples={k: v for k, v in rows if k in samples})


def verify(report, rom_hash):
    release = json.loads(REFERENCE.read_text())
    if (release['source_commit'] != PIN or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
            or report.get('source_commit') != PIN or report.get('production_rom_sha256') != rom_hash):
        raise ValueError('Incorrect source or production ROM for Ground accuracy')
    predicted = {name: pack(name, [(k, expected(t)) for k, t in trials]) for name, trials in groups()}
    if release['groups'] != predicted or report.get('groups') != predicted:
        raise ValueError('Missing or inconsistent Ground accuracy, damage rolls, messages or held items')
