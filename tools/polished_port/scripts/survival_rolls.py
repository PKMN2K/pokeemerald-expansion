"""Per-strike endurance, affection and held-item checks in trainer singles."""
import json
from typing import NamedTuple

from action_interrupt_cases import digest
from build_pokemon_learnsets import PIN, ROOT
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from test_suite3_contexts_emulator import draws, first_bytes

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/survival_rolls.json'
# B at BattleCommand_applydamage.okay identifies the effect that actually capped damage.
EFFECTS = (None, 'ENDURE', 'STURDY', 'FOCUS_BAND', 'FOCUS_SASH', 'AFFECTION')
FIXED = {'SEISMIC_TOSS': 50, 'NIGHT_SHADE': 50, 'SONIC_BOOM': 20, 'DRAGON_RAGE': 40}


class Trial(NamedTuple):
    trainer: bool
    seed: int
    friendship: int = 0
    item: str = 'FOCUS_BAND'
    hp: int = 50
    max_hp: int = 50
    setup: str = 'ordinary'
    move: str = 'SEISMIC_TOSS'
    sub: int = 0
    sturdy: bool = False

    @property
    def level(self):
        return 0 if self.setup == 'disabled' else sum(self.friendship >= n for n in (180, 220, 255))

    @property
    def actor_ability(self):
        return 'MOLD_BREAKER' if self.setup == 'mold' else 'NO_GUARD'

    @property
    def target_ability(self):
        return 'STURDY' if self.sturdy else 'STEADFAST'


def controls(trainer):
    def case(seed, **kwargs):
        return Trial(trainer, seed, **kwargs)

    # The stream starting at seed 45 is 7, 29, 20. The failed affection check
    # reaches Band on the first strike and affection wins on the second.
    for name, seed in [('band_29', 45), ('band_30', 55), ('band_255', 1415),
                       ('two_retries_band', 8498), ('two_retries_pass', 29903771)]:
        yield name, case(seed, friendship=255, sturdy=True)
    for friendship in (0, 179, 180, 219, 220, 254, 255):
        for byte in (2, 3):
            yield f'friendship_{friendship}_{byte}', case(first_bytes()[byte], friendship=friendship, item='FOCUS_SASH')
    for setup in ('protect', 'immune', 'flinch', 'endure', 'disabled'):
        yield setup, case(45, friendship=255, setup=setup)
    for item in ('NONE', 'FOCUS_BAND', 'FOCUS_SASH'):
        for hp in (1, 49, 50):
            yield f'sturdy_{item}_{hp}', case(0, item=item, hp=hp, sturdy=True)
        yield 'mold_' + item, case(45, setup='mold', item=item, sturdy=True)
        yield 'nonlethal_' + item, case(45, item=item, hp=51, max_hp=51, sturdy=True)
    for move, hp in FIXED.items():
        yield move + '_exact', case(45, move=move, hp=hp, max_hp=hp)
        yield move + '_over', case(45, move=move, hp=hp - 1, max_hp=hp, friendship=255)
    for seed in (45, 55, 77):
        yield f'false_swipe_{seed}', case(seed, move='FALSE_SWIPE', friendship=255, hp=10)
        yield f'sub_{seed}', case(seed, friendship=255, hp=24, max_hp=100, sub=25)
        yield f'double_{seed}', case(seed, move='DOUBLE_KICK', friendship=255, hp=10, max_hp=10)
    yield 'sub_sash', case(0, item='FOCUS_SASH', hp=20, max_hp=20, sub=25)
    yield 'sub_band_one_hp', case(45, hp=1, max_hp=100, sub=25)
    yield 'sub_nonlethal', case(45, friendship=255, hp=100, max_hp=150, sub=60)
    yield 'double_band', case(45, move='DOUBLE_KICK', hp=10, max_hp=10)
    yield 'double_sash', case(0, move='DOUBLE_KICK', item='FOCUS_SASH', hp=10, max_hp=10)
    yield 'double_endure', case(45, move='DOUBLE_KICK', setup='endure', friendship=255, hp=10)
    yield 'double_affection', case(17, move='DOUBLE_KICK', friendship=255, hp=10)


def groups():
    for trainer in (False, True):
        prefix = 'trainer_' if trainer else 'player_'
        yield prefix + 'controls', list(controls(trainer))
        for friendship in (180, 220, 255):
            yield prefix + str(friendship), [(str(b), Trial(trainer, seed, friendship, 'FOCUS_SASH'))
                                             for b, seed in enumerate(first_bytes())]
        yield prefix + 'band', [(str(b), Trial(trainer, seed, sturdy=True)) for b, seed in enumerate(first_bytes())]
        yield prefix + 'nonlethal', [(str(b), Trial(trainer, seed, 255, hp=51, max_hp=51))
                                      for b, seed in enumerate(first_bytes())]


def expected(t):
    stream = draws(t.seed)
    hp, item, sub = t.hp, t.item, t.sub
    strikes = []
    for _ in range(2 if t.move == 'DOUBLE_KICK' else 1):
        if not hp or t.setup in ('protect', 'immune', 'flinch'):
            break
        affection, band, effect = [], None, None
        if t.setup == 'endure':
            effect = 'ENDURE'
        elif t.level:
            while not affection or affection[-1] >= 240:
                affection.append(next(stream) & 255)
            if affection[-1] % 20 <= t.level:
                effect = 'AFFECTION'
        if not effect:
            if item == 'FOCUS_BAND':
                band = next(stream) & 255
                if band < 30:
                    effect = item
            elif hp == t.max_hp:
                if item == 'FOCUS_SASH':
                    effect = item
                elif t.sturdy and t.setup != 'mold':
                    effect = 'STURDY'
        # The physical controls always exceed the defender's deliberately low HP.
        damage = hp - 1 if t.move == 'FALSE_SWIPE' else hp if t.move == 'DOUBLE_KICK' else FIXED[t.move]
        if damage < hp:
            effect = None
        elif effect:
            damage = hp - 1
            if effect == 'FOCUS_SASH':
                item = 'NONE'
        if sub:
            sub = max(0, sub - damage)
        else:
            hp = max(0, hp - damage)
        strikes.append([affection, band, effect])
    return dict(strikes=strikes, hp=hp, sub=sub, item=item, pp=[10 if t.setup == 'flinch' else 9, 9 if hp else 10])


def pack(rows):
    keys = {'0', '29', '30', '240', '255', 'double_45', 'two_retries_band', 'sub_45', 'sub_sash',
            'nonlethal_FOCUS_BAND', 'false_swipe_45', 'endure', 'band_30', 'double_sash'}
    return dict(battles=len(rows), strikes=sum(len(r['strikes']) for _, r in rows),
                knockouts=sum(r['hp'] == 0 for _, r in rows), sha256=digest(rows),
                samples={key: row for key, row in rows if key in keys})


def verify(report, rom_hash):
    source = json.loads(REFERENCE.read_text())
    if (source['source_commit'] != PIN or source['rom_sha256'] != ROM_DIGEST or source['symbols_sha256'] != SYM_DIGEST
            or report.get('source_commit') != PIN or report.get('production_rom_sha256') != rom_hash):
        raise ValueError('incorrect source or production ROM for survival checks')
    expected_groups = {}
    for name, trials in groups():
        rows = [(key, expected(t)) for key, t in trials]
        if not name.endswith('_controls'):
            first = [r['strikes'][0][1] if name.endswith('_band') else r['strikes'][0][0][0] for _, r in rows]
            if first != list(range(256)):
                raise ValueError('incomplete survival byte sweep for ' + name)
        expected_groups[name] = pack(rows)
    if len(expected_groups) != 12 or source['groups'] != expected_groups or report.get('groups') != expected_groups:
        raise ValueError('missing or inconsistent survival checks')
