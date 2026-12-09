"""Forewarn's running maximum and tie draws in the default release."""
from functools import lru_cache
import json
from typing import NamedTuple

from action_interrupt_cases import digest
import build_pokemon_learnsets as source
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from test_suite3_contexts_emulator import draws, first_bytes

REFERENCE = source.ROOT / 'tools/polished_port/fixtures/battle_logic/forewarn_rolls.json'
TIED = ('TACKLE', 'SCRATCH', 'GUST', 'WATER_GUN')
LIMITS = {2: 254, 3: 255, 4: 252}


class Trial(NamedTuple):
    trainer: bool
    moves: tuple
    seed: int
    user: str = 'DROWZEE'
    depleted: bool = False

    @property
    def slots(self):
        return self.moves + ('NONE',) * (4 - len(self.moves))

    @property
    def pp(self):
        return [0 if m == 'NONE' or self.depleted else 10 for m in self.slots]


@lru_cache
def powers():
    files = source.sources()
    rows = [line[5:].split(',') for line in source.default_lines(files['data/moves/moves.asm']) if line.startswith('move ')]
    result = {}
    for row, identity in zip(rows, source.move_identities(files)[1:], strict=True):
        assert identity['source_move'] == row[0].strip()
        name = identity['target_move'].removeprefix('MOVE_')
        result[name] = 120 if row[1].strip() == 'EFFECT_COUNTER' else int(row[2])
    assert len(result) == 255
    return result


@lru_cache
def seeds(count):
    if count == 2:
        return first_bytes()
    # Keep earlier draws inside their accepted ranges. Sweep all 256 bytes
    # at the actual call for the third or fourth equally powerful move.
    found = {}
    for seed in range(10000):
        stream = draws(seed)
        if all(next(stream) & 255 < LIMITS[n] for n in range(2, count)):
            found.setdefault(next(stream) & 255, seed)
        if len(found) == 256:
            return tuple(found[b] for b in range(256))
    raise ValueError('Incomplete Forewarn byte sweep')


def controls(trainer):
    for species in ('VULPIX', 'NINETALES', 'DROWZEE', 'HYPNO'):
        yield species, Trial(trainer, TIED, 0, species)
    yield 'retry_twice', Trial(trainer, TIED, 29903771)
    yield 'depleted', Trial(trainer, ('SPLASH', 'HYPER_BEAM', 'GUST'), 0, depleted=True)
    yield 'empty_slot', Trial(trainer, ('GUST', 'NONE', 'HYPER_BEAM'), 0)
    yield 'only_status', Trial(trainer, ('SPLASH', 'GROWL', 'PROTECT', 'ENDURE'), 0)
    for name, moves in [
            ('reset', ('GUST', 'TACKLE', 'ICE_PUNCH', 'FIRE_PUNCH')),
            ('overtaken', ('GUST', 'TACKLE', 'SCRATCH', 'HYPER_BEAM')),
            ('interrupted', ('ICE_PUNCH', 'GUST', 'FIRE_PUNCH', 'THUNDERPUNCH')),
            ('status_between', ('GUST', 'SPLASH', 'TACKLE', 'GROWL')),
            ('counter', ('COUNTER', 'MIRROR_COAT', 'SOLAR_BEAM', 'FOCUS_BLAST')),
            ('listed', ('SONIC_BOOM', 'LOW_KICK', 'NIGHT_SHADE', 'DRAGON_RAGE')),
            ('duplicate', ('GUST', 'GUST', 'TACKLE', 'TACKLE'))]:
        for b in (0, 1, 254, 255):
            yield f'{name}_{b}', Trial(trainer, moves, first_bytes()[b])


def groups():
    table = powers()
    for trainer in (False, True):
        prefix = 'trainer_' if trainer else 'player_'
        yield prefix + 'controls', list(controls(trainer))
        for count in LIMITS:
            yield prefix + f'tie_{count}', [(str(b), Trial(trainer, TIED[:count], seed))
                                            for b, seed in enumerate(seeds(count))]
        # Compare each move to another of the same listed power where possible.
        # A status-only pair must be silent. Unique powers face the closest
        # weaker move and must win without drawing.
        catalog = []
        for i, (move, power) in enumerate(table.items()):
            peer = next((m for m in table if m != move and table[m] == power), None)
            if peer is None:
                peer = max((m for m in table if table[m] < power), key=table.get)
            catalog.append((move, Trial(trainer, (peer, move), first_bytes()[i])))
        yield prefix + 'catalog', catalog


def expected(t):
    stream = draws(t.seed)
    best, count, revealed, raw = 0, 0, None, []
    for move in t.moves:
        if move == 'NONE':
            break
        power = powers()[move]
        if not power or power < best:
            continue
        if power > best:
            best, count, revealed = power, 1, move
            continue
        count += 1
        while True:
            raw.append(next(stream) & 255)
            if raw[-1] < LIMITS[count]:
                break
        if raw[-1] % count == 0:
            revealed = move
    return dict(draws=raw, revealed=revealed)


def pack(trials, rows):
    samples = {'0', '1', '251', '252', '253', '254', '255', 'VULPIX', 'retry_twice', 'empty_slot', 'depleted',
               'only_status', 'reset_0', 'overtaken_1', 'counter_254', 'interrupted_255', 'status_between_1',
               'COUNTER', 'MIRROR_COAT', 'STRUGGLE', 'SPLASH', 'RETURN'}
    return dict(battles=len(rows), draws=sum(len(row['draws']) for _, row in rows),
                inputs_sha256=digest(trials), sha256=digest(rows),
                samples={key: row for key, row in rows if key in samples})


def verify(report, rom_hash):
    release = json.loads(REFERENCE.read_text())
    if (release['source_commit'] != source.PIN or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
            or report.get('source_commit') != source.PIN or report.get('production_rom_sha256') != rom_hash):
        raise ValueError('incorrect source or production ROM for Forewarn')
    cases = dict(groups())
    if len(cases) != 10 or set(cases) != set(release['groups']) or report.get('groups') != release['groups']:
        raise ValueError('missing or inconsistent Forewarn evidence')
    for name, trials in cases.items():
        rows = [(key, expected(t)) for key, t in trials]
        if name.endswith('_controls') and (len(rows) != 36 or len(dict(rows)) != 36):
            raise ValueError(f'incomplete Forewarn controls for {name}')
        if name.endswith('_catalog') and (len(rows) != 255 or set(dict(rows)) != set(powers())):
            raise ValueError(f'incomplete move catalog for {name}')
        if '_tie_' in name:
            index = int(name[-1]) - 2
            if [row['draws'][index] for _, row in rows] != list(range(256)):
                raise ValueError(f'incomplete tie byte coverage for {name}')
        if pack(trials, rows) != release['groups'][name]:
            raise ValueError(f'wrong Forewarn results for {name}')
