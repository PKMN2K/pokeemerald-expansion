"""Ground and Hidden Power accuracy, immunity priority and Blunder Policy on the release cartridge."""
from itertools import product
import json
from typing import NamedTuple

import accuracy_rolls
import ground_matchups as ground
from action_interrupt_cases import digest
from build_pokemon_learnsets import PIN
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from ground_matchups import inputs, parameters, target_hp
from type_ai_cases import matchup

REFERENCE = ground.REFERENCE.with_name('ground_accuracy.json')
MISS = 'attack missed'
POLICY = 'Blunder Policy raised Speed'
PLAYER_EVADED = "avoided at the player's shout"
TRAINER_EVADED = "avoided at the trainer's shout"
ABSORBED = 'absorption ability'
PROTECTED = 'protecting itself'
GROUND_MESSAGES = {**ground.GROUND_MESSAGES, 3: MISS, 5: POLICY, 6: PLAYER_EVADED, 7: TRAINER_EVADED,
                   9: ABSORBED, 10: PROTECTED}

HIDDEN_TYPES = json.loads((ground.BASE_DATA.parent / 'hidden_power.json').read_text())['type_by_dv_parity']
# TypeNullificationAbilities in the default release. Levitate uses the separate Ground check.
ABSORBERS = {'VOLT_ABSORB': 'ELECTRIC', 'LIGHTNING_ROD': 'ELECTRIC', 'MOTOR_DRIVE': 'ELECTRIC',
             'DRY_SKIN': 'WATER', 'WATER_ABSORB': 'WATER', 'FLASH_FIRE': 'FIRE', 'SAP_SIPPER': 'GRASS'}
IMMUNITIES = {'FIGHTING': 'GHOST', 'POISON': 'STEEL', 'GROUND': 'FLYING', 'GHOST': 'NORMAL',
              'ELECTRIC': 'GROUND', 'PSYCHIC': 'DARK', 'DRAGON': 'FAIRY'}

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
    dv_bits: int = 12
    setup: str = 'ground'

    focus = False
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
        return 'POWER_HERB' if self.move in ('DIG', 'SOLAR_BEAM') else 'BLUNDER_POLICY'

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

    for trainer, inverse in product((False, True), repeat=2):
        trials = []

        def add(key, bits, target_type, ability='STEADFAST', *, affection=False):
            outcomes = [('hit', 74, None), ('miss', 75, None)]
            if affection:
                outcomes.append(('affection', 74, 0))
            for outcome, roll, evade in outcomes:
                trials.append((f'{key}_{outcome}', Trial(trainer, inverse, 'HIDDEN_POWER', (target_type, target_type),
                    'NONE', ability, 'STEADFAST', (roll,), evade=evade, dv_bits=bits)))

        for bits in range(64):
            add(f'dv_{bits:02d}', bits, 'GRASS')
        for kind, immune_type in IMMUNITIES.items():
            add(f'immunity_{kind}', HIDDEN_TYPES.index(kind), immune_type)
        for ability, kind in ABSORBERS.items():
            add(ability, HIDDEN_TYPES.index(kind), 'NORMAL', ability, affection=True)
        for setup in ('protect', 'flying', 'underground'):
            trials.append((setup, Trial(trainer, inverse, 'HIDDEN_POWER', ('FIRE', 'FIRE'), 'NONE', 'WATER_ABSORB',
                'STEADFAST', (), dv_bits=HIDDEN_TYPES.index('WATER'), setup=setup)))
        yield ('trainer_hidden_' if trainer else 'player_hidden_') + ('inverse' if inverse else 'ordinary'), trials


def hidden_matchup(t, missed):
    kind = 'UNKNOWN_T' if missed else HIDDEN_TYPES[t.dv_bits]
    if kind == 'GROUND':
        return dict(ground.expected(t), hidden_type=kind)

    scale = 16
    chart = ground.type_chart(t.inverse).get(kind, ())
    for defense in set(t.defenses):
        scale = scale * matchup(chart, (defense,), False, False) // 10
    if not scale:
        messages = [ground.IMMUNE_MESSAGE]
    elif ABSORBERS.get(t.target_ability) == kind and t.actor_ability != 'MOLD_BREAKER':
        scale, messages = 0, [ABSORBED]
    else:
        messages = [ground.MESSAGES[scale]] if scale in ground.MESSAGES else []
    attack, defense, user_type, _, _ = parameters(t)
    if kind == user_type:
        scale += scale // 2
    base = 22 * ground.powers()['HIDDEN_POWER'] * attack // defense // 50 + 2
    hits = [max(1, base * scale // 16)] if scale else []
    return dict(hits=hits, hp_lost=sum(hits), messages=messages, pp=[9, 9], user_item=t.item,
                target_item=t.target_item, hidden_type=kind)


def expected(t):
    checks = []
    evaded = t.evade == 0
    if t.affection:
        checks.append([10, 1, t.sequence(10), evaded])
    forced = t.setup in ('protect', 'flying', 'underground')
    missed = evaded or forced
    if not missed:
        threshold = accuracy_rolls.accuracy(t)
        passed = t.roll[-1] % 100 < threshold
        checks.append([100, threshold, t.sequence(100), passed])
        missed = not passed
    row = hidden_matchup(t, missed) if t.move == 'HIDDEN_POWER' else ground.expected(t)
    damage = row['hits']
    levitate = row['messages'] == ['Levitate', ground.IMMUNE_MESSAGE]
    policy = missed and not forced and not levitate and t.item == 'BLUNDER_POLICY'
    if missed:
        if not levitate:
            reason = (PLAYER_EVADED if t.trainer else TRAINER_EVADED) if evaded else MISS
            if t.setup == 'protect':
                reason = PROTECTED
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
               'balloon_MAGNITUDE_affection_0', 'iron_DIG_miss', 'dv_00_hit', 'dv_32_hit', 'dv_32_miss',
               'dv_63_hit', 'dv_63_miss', 'immunity_GHOST_hit', 'immunity_ELECTRIC_miss',
               'VOLT_ABSORB_hit', 'VOLT_ABSORB_miss', 'WATER_ABSORB_hit', 'FLASH_FIRE_affection',
               'protect', 'flying', 'underground'}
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
