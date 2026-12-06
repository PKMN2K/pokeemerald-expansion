"""The pinned effectchance and selfeffectchance commands on complete trainer turns."""
from collections import Counter
import json
from typing import NamedTuple

from action_interrupt_cases import digest
import build_pokemon_learnsets as source

REFERENCE = source.ROOT / 'tools/polished_port/fixtures/battle_logic/secondary_chance.json'
RATES = {10: 28, 20: 8, 30: 22, 50: 1, 100: 7}
CONTROLS = ('below', 'at', 'grace_below', 'grace_at', 'retry_twice', 'sheer_force',
            'shield_dust', 'covert_cloak', 'substitute', 'broken', 'safeguard')


class Move(NamedTuple):
    name: str
    number: int
    target: str
    chance: int
    affects_user: bool


class Trial(NamedTuple):
    move: Move
    setup: str
    trainer: bool
    rolls: tuple

    @property
    def threshold(self):
        return self.move.chance * (2 if self.setup.startswith('grace_') else 1)


def catalog():
    files = source.sources()
    attacks = json.loads((source.ROOT / 'tools/polished_port/manifests/attack_suite.json').read_text())
    scripts = {s['effect']: s['commands'] for s in attacks['effects']}
    table = [[v.strip() for v in line[5:].split(',')] for line in
             source.default_lines(files['data/moves/moves.asm'].split('Moves::', 1)[1]) if line.startswith('move ')]
    moves, sound_controls = [], []
    for row, identity, attack in zip(table, source.move_identities(files)[1:], attacks['moves'], strict=True):
        assert row[0] == attack['source_move'] == identity['source_move'] and row[1] == attack['source_effect']
        commands = [c for c in scripts[row[1]] if c in ('effectchance', 'selfeffectchance')]
        if commands:
            assert len(commands) == 1
            moves.append(Move(row[0], identity['source_id'], identity['target_move'], int(row[6]),
                              commands[0] == 'selfeffectchance'))
        elif attack['sound'] and row[7] != 'STATUS':
            assert int(row[6]) == 0
            sound_controls.append(Move(row[0], identity['source_id'], identity['target_move'], 0, False))
    if (attacks['source_commit'] != source.PIN or Counter(m.chance for m in moves) != RATES
            or sum(m.affects_user for m in moves) != 5):
        raise ValueError('Unexpected secondary-effect command catalog')
    assert {m.name for m in sound_controls} == {'DISARM_VOICE', 'HYPER_VOICE'}
    return moves, sound_controls


def groups():
    moves, sound_controls = catalog()
    # Rotate the representative for each rate. A rejected byte is followed by
    # a known accepted byte from the second copy of the 0..99 range.
    for rate in RATES:
        same_rate = [m for m in moves if m.chance == rate]
        rows = []
        for b in range(256):
            m = same_rate[b % len(same_rate)]
            rolls = (b,) if b < 200 else (b, 100 + (b - 200) * 17 % 100)
            rows.append((str(b), Trial(m, 'byte', bool(b & 1), rolls)))
        yield f'rate_{rate}', rows
    # Bound each batch to the driver's nine-bit trial index.
    for i in range(5):
        rows = []
        for m in moves[i::5]:
            for setup in CONTROLS:
                for trainer in (False, True):
                    key = f"{m.name}_{setup}_{'trainer' if trainer else 'player'}"
                    threshold = m.chance * (2 if setup.startswith('grace_') else 1)
                    if setup == 'retry_twice':
                        rolls = (255, 255, 2)
                    elif setup.endswith('below'):
                        rolls = (min(100, threshold) - 1,)
                    elif setup.endswith('at'):
                        rolls = (min(199, 100 + threshold),)
                    else:
                        rolls = (0,)
                    rows.append((key, Trial(m, setup, trainer, rolls)))
        yield f'commands_{i}', rows
    # Bug Buzz is covered above. The other two damaging sound moves have no
    # effectchance command, so they must hit the substitute without a roll.
    yield 'sound', [(f"{m.name}_{setup}_{'trainer' if trainer else 'player'}", Trial(m, setup, trainer, ()))
                    for m in sound_controls for setup in ('substitute', 'broken') for trainer in (False, True)]


def expected(t):
    # TakeDamage checks the actual substitute flag, even for Bug Buzz.
    sub = t.setup in ('substitute', 'broken')
    blocked = t.setup == 'sheer_force' or (not t.move.affects_user
              and (sub or t.setup in ('shield_dust', 'covert_cloak')))
    return dict(rolls=[] if blocked else list(t.rolls), threshold=0 if blocked else t.threshold,
                passed=not blocked and t.rolls[-1] % 100 < t.threshold, pp=9, hit='sub' if sub else 'target')


def pack(name, rows):
    return dict(turns=len(rows), sha256=digest(rows),
                samples={key: row for key, row in rows if key in ('0', '99', '100', '199', '200', '255')
                         or key.startswith(('PSYBEAM_', 'ANCIENTPOWER_')) and key.endswith('_trainer')
                         or name == 'sound'})
