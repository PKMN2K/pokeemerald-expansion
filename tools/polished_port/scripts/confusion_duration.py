"""Move-inflicted confusion across the complete pinned attack catalog."""
import json
from typing import NamedTuple

from action_interrupt_cases import digest
from build_pokemon_learnsets import PIN, ROOT

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/confusion_duration.json'
DIRECT = ('SUPERSONIC', 'CONFUSE_RAY', 'SWEET_KISS')
DAMAGING = ('PSYBEAM', 'CONFUSION', 'WATER_PULSE', 'DIZZY_PUNCH', 'DYNAMICPUNCH', 'HURRICANE')


class Trial(NamedTuple):
    move: str
    setup: str
    trainer: bool
    scenes: bool
    byte: int


def groups():
    catalog = json.loads((ROOT / 'tools/polished_port/manifests/attack_suite.json').read_text())
    effects = {'EFFECT_CONFUSE': DIRECT, 'EFFECT_CONFUSE_HIT': DAMAGING, 'EFFECT_SWAGGER': ('SWAGGER',)}
    found = {effect: tuple(r['source_move'] for r in catalog['moves'] if r['source_effect'] == effect)
             for effect in effects}
    if catalog['source_commit'] != PIN or found != effects:
        raise ValueError('Unexpected release confusion moves')
    for move in DIRECT + DAMAGING + ('SWAGGER',):
        # The target acts first so the next menu still shows the initial timer.
        # Alternate sides independently of the two bits that determine duration.
        rows = [(str(b), Trial(move, 'apply', bool(b & 4), False, b)) for b in range(256)]
        setups = ['apply', 'already', 'own_tempo', 'safeguard', 'guard_tempo']
        if move in DAMAGING:
            setups.extend(['shield_dust', 'covert_cloak'])
            if move != 'DYNAMICPUNCH':
                setups.append('no_proc')
        for setup in setups:
            for trainer in (False, True):
                for scenes in (False, True):
                    key = f"{setup}_{'trainer' if trainer else 'player'}_{'on' if scenes else 'off'}"
                    rows.append((key, Trial(move, setup, trainer, scenes, 2 * int(trainer) + int(scenes))))
        yield move, rows


def expected(t):
    direct = t.move in DIRECT
    events = ['used']
    if t.scenes and not direct:
        events.append('move')
    timer = 4 if t.setup == 'already' else 0
    if t.setup == 'apply':
        events.append(['duration', t.byte])
        timer = 2 + (t.byte & 3)
        if t.scenes:
            if direct:
                events.append('move')
            events.append('animation')
        events.append('confused')
    elif direct:
        if t.setup == 'own_tempo':
            events.extend(['own_tempo', 'unaffected'])
        elif t.setup == 'already':
            events.append('already')
        else:
            events.append('safeguard')
    return dict(events=events, confused=timer, pp=9, hit=t.move in DAMAGING, attack=2 if t.move == 'SWAGGER' else 0)


def pack(name, rows):
    return dict(battles=len(rows), sha256=digest(rows),
                samples={k: v for k, v in rows if k in ('0', '255', 'apply_trainer_on', 'own_tempo_player_on')
                         or name in ('CONFUSE_RAY', 'HURRICANE', 'SWAGGER') and k.endswith('_player_on')})
