"""Complete trainer turns for RunHitAbilities and its byte-consuming branches."""
from typing import NamedTuple

from action_interrupt_cases import digest
from build_pokemon_learnsets import ROOT

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/hit_abilities.json'
ABILITIES = ('POISON_TOUCH', 'POISON_POINT', 'STATIC', 'FLAME_BODY', 'EFFECT_SPORE', 'CUTE_CHARM', 'CURSED_BODY')
IMMUNE_TYPES = {'POISON_TOUCH': 'STEEL', 'POISON_POINT': 'POISON', 'STATIC': 'ELECTRIC',
                'FLAME_BODY': 'FIRE', 'EFFECT_SPORE': 'POISON'}
STATUSES = {'POISON_TOUCH': 8, 'POISON_POINT': 8, 'STATIC': 64, 'FLAME_BODY': 16}


class Trial(NamedTuple):
    ability: str
    trainer: bool
    setup: str = 'normal'
    first: int = 2
    second: int = 0
    spore: int = 0

    @property
    def move(self):
        return 'WATER_GUN' if self.setup == 'ranged' else 'SCRATCH'

    @property
    def user(self):
        if self.ability == 'POISON_TOUCH' or self.setup.startswith('both'):
            return 'POISON_TOUCH'
        return 'OVERCOAT' if self.setup == 'overcoat' else 'NO_GUARD'

    @property
    def target(self):
        return 'NO_GUARD' if self.ability == 'POISON_TOUCH' else self.ability

    @property
    def immune_type(self):
        return IMMUNE_TYPES[self.ability] if self.setup == 'immune' else 'GRASS' if self.setup == 'grass' else 'WATER'

    @property
    def rolls(self):
        if self.first < 250:
            return [self.first]
        return [self.first, self.second] + ([2] if self.second == 255 else [])


def groups():
    for ability in ABILITIES:
        yield ability, [(str(i), Trial(ability, bool(i & 1), first=i, second=i % 10,
                                        spore=(0, 85, 169)[i % 3])) for i in range(256)]
    yield 'spore_choice', [(str(i), Trial('EFFECT_SPORE', bool(i & 1), spore=i)) for i in range(256)]
    rows = []
    for ability in ABILITIES:
        setups = ['ranged', 'protect', 'substitute', 'broken', 'pads', 'retry_twice']
        if ability in IMMUNE_TYPES:
            setups.append('immune')
        if ability == 'EFFECT_SPORE':
            setups.extend(('overcoat', 'grass', 'goggles'))
        if ability == 'CUTE_CHARM':
            setups.append('same_gender')
        if ability == 'CURSED_BODY':
            setups.append('last_pp')
        if ability != 'POISON_TOUCH':
            setups.extend(('both', 'both_fail_first', 'both_fail_second'))
        for setup in setups:
            for trainer in (False, True):
                key = f"{ability}_{setup}_{'trainer' if trainer else 'player'}"
                first, second = (255, 255) if setup == 'retry_twice' else (3 if setup == 'both_fail_second' else 2, 0)
                rows.append((key, Trial(ability, trainer, setup, first, second,
                                        169 if setup.startswith('both') else 0)))
    yield 'controls', rows
    yield 'knockouts', [(f"{ability}_{'trainer' if trainer else 'player'}", Trial(ability, trainer, 'knockout'))
                        for ability in ABILITIES for trainer in (False, True)]


def expected(t):
    sub = t.setup in ('broken', 'substitute')
    row = dict(draws=[], user=0, target=0, attracted=False, disabled=False, pp=0 if t.setup == 'last_pp' else 9,
               hit='miss' if t.setup == 'protect' else 'sub' if sub else 'target')
    if t.setup == 'knockout':
        row['hit'] = 'knockout'
        if t.ability == 'CUTE_CHARM':
            return row
    if t.setup in ('protect', 'substitute', 'grass', 'goggles', 'overcoat'):
        return row
    if t.ability != 'CURSED_BODY' and t.setup in ('ranged', 'pads'):
        return row
    if t.ability == 'POISON_TOUCH' and sub:
        return row
    if t.setup.startswith('both'):
        first = 3 if t.setup == 'both_fail_first' else 2
        row['draws'].append(['POISON_TOUCH', first])
        if first < 3:
            row['target'] = 8
    if t.ability == 'EFFECT_SPORE':
        row['draws'].append(['choice', t.spore])
    row['draws'].extend([t.ability, byte] for byte in t.rolls)
    if t.setup == 'knockout' and t.ability == 'POISON_TOUCH':
        return row
    if t.rolls[-1] % 10 >= 3 or t.setup in ('immune', 'last_pp', 'same_gender'):
        return row
    if t.ability == 'EFFECT_SPORE':
        row['user'] = 8 if t.spore < 85 else 64 if t.spore < 169 else 2
        if t.spore >= 169:
            row['draws'].append(['sleep', 1])
    elif t.ability == 'CUTE_CHARM':
        row['attracted'] = True
    elif t.ability == 'CURSED_BODY':
        row['disabled'] = True
    else:
        row['target' if t.ability == 'POISON_TOUCH' else 'user'] = STATUSES[t.ability]
    return row


def pack(name, rows):
    samples = ('84', '85', '168', '169', '255') if name == 'spore_choice' else ('2', '3', '250', '255')
    return dict(turns=len(rows), sha256=digest(rows), samples={k: v for k, v in rows if name == 'knockouts' or k in samples or k in (
        'STATIC_both_player', 'CURSED_BODY_last_pp_trainer', 'EFFECT_SPORE_retry_twice_player',
        'EFFECT_SPORE_both_trainer', 'POISON_TOUCH_broken_trainer', 'CUTE_CHARM_same_gender_trainer')})
