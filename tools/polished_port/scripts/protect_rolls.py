"""Protect and Endure trials with a contiguous input stream per attempt."""
from functools import lru_cache
import json
from typing import NamedTuple

from action_interrupt_cases import digest
from build_pokemon_learnsets import PIN, ROOT
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from test_suite3_contexts_emulator import draws

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/protect_rolls.json'
# These seeds give zero through six successful ternary rolls before the first failure.
SEEDS = (0, 4, 5, 72, 130, 405, 2640)
# At the cap, the first six streams retry 255 at each possible failure
# position. The last retries 255 on the sixth roll and still succeeds.
RETRIES = (1323, 2494, 459, 7337, 81037, 37414, 255532)
MOVES = ('PROTECT', 'ENDURE')


class Trial(NamedTuple):
    move: str
    trainer: bool
    prior: int
    seed: int
    setup: str = 'repeat'

    @property
    def actor_move(self):
        return 'SPLASH' if self.setup == 'reset' else self.move

    @property
    def opponent_move(self):
        return {'last': 'PROTECT', 'attack': 'SEISMIC_TOSS'}.get(self.setup, 'SPLASH')

    @property
    def seeds(self):
        # Seven successes saturate the counter. Fail on the sixth draw, then recover.
        return [self.seed] * 7 + [SEEDS[5], self.seed] if self.setup == 'chain' else [self.seed]


@lru_cache
def first_bytes():
    seeds = {}
    for seed in range(10000):
        seeds.setdefault(next(draws(seed)) & 255, seed)
        if len(seeds) == 256:
            return tuple(seeds[i] for i in range(256))
    raise ValueError('Unreachable first byte in Protect replay')


def groups():
    for trainer in (False, True):
        for move in MOVES:
            prefix = ('trainer_' if trainer else 'player_') + move
            for prior in (1, 6):
                yield prefix + '_' + str(prior), [(str(b), Trial(move, trainer, prior, seed))
                                                  for b, seed in enumerate(first_bytes())]
            controls = []
            for prior in range(7):
                seeds = RETRIES if prior == 6 else SEEDS
                for passed in range(prior + 1):
                    controls.append((f'stage_{prior}_pass_{passed}', Trial(move, trainer, prior, seeds[passed])))
            for label, seed in [('retry_pass', 882), ('retry_fail', 1323), ('retry_twice', 29903771)]:
                controls.append((label, Trial(move, trainer, 1, seed)))
            for setup in ('last', 'flinch', 'reset', 'attack'):
                for prior in (0, 6):
                    controls.append((f'{setup}_{prior}', Trial(move, trainer, prior, SEEDS[6], setup)))
            controls.append(('chain', Trial(move, trainer, 0, SEEDS[6], 'chain')))
            yield prefix + '_controls', controls


def expected(t):
    history = []
    prior = t.prior
    for turn, seed in enumerate(t.seeds):
        stream = draws(seed)
        raw = []
        success = t.setup not in ('flinch', 'last', 'reset')
        if success:
            for _ in range(prior):
                while True:
                    raw.append(next(stream) & 255)
                    if raw[-1] != 255:
                        break
                if raw[-1] % 3:
                    success = False
                    break
        if t.setup != 'flinch':
            prior = min(prior + 1, 6) if success else 0
        hp = (1 if t.move == 'ENDURE' else 20) if t.setup == 'attack' else 150
        history.append(dict(draws=raw, counter=prior, effect=t.move if success else None, hp=hp,
                            pp=[10 if t.setup == 'flinch' else 9 - turn, 9 - turn]))
    return history


def pack(rows):
    samples = {'0', '1', '254', '255', 'stage_6_pass_5', 'stage_6_pass_6', 'chain', 'retry_twice',
               'last_6', 'attack_6', 'reset_6', 'flinch_6'}
    return dict(battles=len(rows), turns=sum(len(turns) for _, turns in rows), sha256=digest(rows),
                samples={key: turns for key, turns in rows if key in samples})


def verify(report, rom_hash):
    release = json.loads(REFERENCE.read_text())
    if (release['source_commit'] != PIN or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
            or report.get('source_commit') != PIN or report.get('production_rom_sha256') != rom_hash):
        raise ValueError('incorrect source or production ROM for Protect and Endure')
    cases = dict(groups())
    if len(cases) != 12 or set(cases) != set(release['groups']) or report.get('groups') != release['groups']:
        raise ValueError('missing or inconsistent Protect and Endure evidence')
    for name, trials in cases.items():
        rows = [(key, expected(t)) for key, t in trials]
        if name.endswith('_controls'):
            if len(rows) != 40 or [turn['counter'] for turn in dict(rows)['chain']] != [1, 2, 3, 4, 5, 6, 6, 0, 1]:
                raise ValueError(f'incomplete Protect chain controls for {name}')
        elif [turns[0]['draws'][0] for _, turns in rows] != list(range(256)):
            raise ValueError(f'incomplete Protect byte sweep for {name}')
        if pack(rows) != release['groups'][name]:
            raise ValueError(f'wrong Protect or Endure results for {name}')
