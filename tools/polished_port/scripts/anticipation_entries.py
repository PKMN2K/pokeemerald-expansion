"""Polished Crystal Anticipation at the opening of an ordinary or inverse trainer battle."""
from functools import lru_cache
import json
from typing import NamedTuple

from action_interrupt_cases import digest
from build_pokemon_base_data import MANIFEST as SPECIES
import build_pokemon_learnsets as source
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from type_ai_cases import matchup, read_chart

REFERENCE = source.ROOT / 'tools/polished_port/fixtures/battle_logic/anticipation_entries.json'


@lru_cache
def holders():
    return {r['target_species'].removeprefix('SPECIES_'): r for r in json.loads(SPECIES.read_text())['records']
            if 'ABILITY_ANTICIPATION' in r['abilities']}


@lru_cache
def attacks():
    files = source.sources()
    moves = source.move_targets(files)
    rows = {}
    for line in source.default_lines(files['data/moves/moves.asm']):
        if line.startswith('move '):
            name, _, _, kind, _, _, _, category = (v.strip() for v in line[5:].split(','))
            rows[moves[name].removeprefix('MOVE_')] = (kind, category)
    assert len(rows) == 255
    return rows


@lru_cache
def charts():
    return (read_chart(source.sources()['data/types/type_matchups.asm']),
            read_chart((REFERENCE.parent / 'inverse_type_matchups.asm').read_text()))


class Trial(NamedTuple):
    trainer: bool
    inverse: bool
    user: str
    moves: tuple
    item: str = 'NONE'
    depleted: bool = False

    @property
    def slots(self):
        return self.moves + ('NONE',) * (4 - len(self.moves))

    @property
    def pp(self):
        return [0 if move == 'NONE' or self.depleted else 10 for move in self.slots]


def controls(trainer, inverse):
    for move, (kind, category) in attacks().items():
        if kind == 'GROUND' and category != 'STATUS':
            for user in ('ZUBAT', 'GOLBAT', 'CROBAT'):
                for item in ('NONE', 'IRON_BALL', 'AIR_BALLOON'):
                    yield f'{user}_{item}_{move}', Trial(trainer, inverse, user, (move,), item)
    for user, move in [('EEVEE', 'COUNTER'), ('PONYTA_GALAR', 'SHADOW_BALL'),
                       ('RAPIDASH_GALAR', 'SLUDGE_BOMB'), ('ZUBAT', 'MIRROR_COAT')]:
        for slot in range(4):
            moves = ('SPLASH',) * slot + (move,)
            yield f'{user}_slot_{slot + 1}', Trial(trainer, inverse, user, moves)
        yield user + '_zero_pp', Trial(trainer, inverse, user, (move,), depleted=True)
        yield user + '_gap', Trial(trainer, inverse, user, ('SPLASH', 'NONE', move))
        yield user + '_empty_first', Trial(trainer, inverse, user, ('NONE', move))
    for name, user, moves in [
            ('status', 'ZUBAT', ('THUNDER_WAVE', 'HYPNOSIS', 'SWORDS_DANCE', 'PROTECT')),
            ('listed_type', 'EEVEE', ('HIDDEN_POWER', 'STRUGGLE', 'SPLASH')),
            ('two_threats', 'GOLBAT', ('THUNDERBOLT', 'ICE_BEAM')),
            ('inverse_double_weakness', 'ZUBAT', ('MACH_PUNCH',)),
            ('inverse_immunity', 'EEVEE', ('SHADOW_BALL',)),
            ('inverse_resistance', 'PONYTA_GALAR', ('PSYCHIC',)),
            ('inverse_dragon', 'RAPIDASH_GALAR', ('DRAGON_PULSE',)),
            ('mixed_matchup', 'RAPIDASH_GALAR', ('BITE', 'X_SCISSOR'))]:
        yield name, Trial(trainer, inverse, user, moves)


def groups():
    species = tuple(holders())
    assert len(species) == 6
    for trainer in (False, True):
        for inverse in (False, True):
            prefix = ('trainer_' if trainer else 'player_') + ('inverse_' if inverse else 'ordinary_')
            yield prefix + 'controls', list(controls(trainer, inverse))
            yield prefix + 'catalog', [(move, Trial(trainer, inverse, species[i % len(species)], (move,)))
                                       for i, move in enumerate(attacks())]


def expected(t):
    defenses = [v.removeprefix('TYPE_') for v in holders()[t.user]['types']]
    chart = charts()[t.inverse]
    for move in t.moves:
        if move == 'NONE':
            break
        kind, category = attacks()[move]
        if category == 'STATUS':
            continue
        if kind == 'GROUND' and (t.item == 'AIR_BALLOON' or
                ('FLYING' in defenses and not t.inverse and t.item != 'IRON_BALL')):
            continue
        if matchup(chart.get(kind, ()), defenses, False, False) >= 20:
            return True
    return False


def pack(trials, results):
    if len(trials) != len(results) or len(dict(trials)) != len(trials):
        raise ValueError('Incomplete Anticipation batch')
    return dict(battles=len(trials), inputs_sha256=digest(trials),
                shuddered=[key for (key, _), message in zip(trials, results, strict=True) if message])


def verify(report, rom_hash):
    release = json.loads(REFERENCE.read_text())
    if (release['source_commit'] != source.PIN or release['rom_sha256'] != ROM_DIGEST
            or release['symbols_sha256'] != SYM_DIGEST or report.get('source_commit') != source.PIN
            or report.get('production_rom_sha256') != rom_hash):
        raise ValueError('Incorrect source or production ROM for Anticipation')
    cases = dict(groups())
    if set(release['groups']) != set(cases) or report.get('groups') != release['groups']:
        raise ValueError('Missing or inconsistent Anticipation evidence')
    for name, trials in cases.items():
        if name.endswith('_catalog') and (set(dict(trials)) != set(attacks()) or {t.user for _, t in trials} != holders().keys()):
            raise ValueError(f'Incomplete Anticipation move or holder coverage in {name}')
        if pack(trials, [expected(t) for _, t in trials]) != release['groups'][name]:
            raise ValueError(f'Wrong Anticipation results for {name}')
