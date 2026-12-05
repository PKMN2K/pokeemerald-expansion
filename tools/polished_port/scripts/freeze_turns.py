"""Frozen actions in completed trainer turns on the default Polished Crystal cartridge."""
from action_interrupt_cases import Trial, digest, expected
from build_pokemon_learnsets import ROOT

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/freeze_turns.json'
SELF_THAW = ('SACRED_FIRE', 'SCALD', 'FLARE_BLITZ')


def groups(moves):
    # Stop after a thaw with confusion so each selected move tests CheckTurn
    # independently of its subsequent attack, target, accuracy and damage.
    for name, byte, scenes in (('frozen_scenes_off', 52, False), ('frozen_scenes_on', 52, True),
                               ('thaw_boundary', 51, True)):
        yield name, [(move, Trial(move, confused=2, rolls=(84, 0, 0), scenes=scenes, thaw_roll=byte))
                     for move in moves]
    yield 'thaw_bytes', [(str(byte), Trial(thaw_roll=byte, scenes=bool(byte % 2))) for byte in range(256)]
    controls = [
        ('thaw', Trial(thaw_roll=51)), ('stay_frozen', Trial(thaw_roll=52)),
        ('substitute', Trial(thaw_roll=52, setup='substitute')), ('flying', Trial(thaw_roll=52, setup='flying')),
        ('underground', Trial(thaw_roll=52, setup='underground')),
        ('flinch', Trial(thaw_roll=0, setup='flinch')), ('recharge', Trial(thaw_roll=0, setup='recharge')),
        ('thaw_before_confusion', Trial(thaw_roll=0, confused=2, rolls=(84, 0, 0))),
        ('thaw_before_attraction', Trial(thaw_roll=51, attracted=True, rolls=(0, 128, 0))),
        ('awake_sleep_talk', Trial('SLEEP_TALK', thaw_roll=0)),
    ]
    for move in SELF_THAW:
        controls.extend((move.lower() + '_' + name, Trial(move, thaw_roll=255, **settings)) for name, settings in (
            ('acts', {}), ('flinch', {'setup': 'flinch'}), ('recharge', {'setup': 'recharge'}),
            ('confused', {'confused': 2, 'rolls': (84, 0, 0)})))
    yield 'controls', [
        (f"{name}_{'trainer' if trainer else 'player'}_{'first' if first else 'second'}_{'on' if scenes else 'off'}",
         trial._replace(trainer=trainer, first=first, scenes=scenes))
        for name, trial in controls for trainer in (False, True) for first in (True, False) for scenes in (False, True)]


def expected_turn(trial):
    checks, events, used, at_message = [], [], [], []
    frozen = True
    if trial.setup in ('flinch', 'recharge'):
        blocked = trial.setup
        events.append(blocked)
    else:
        if trial.move in SELF_THAW:
            frozen = False
        else:
            checks.append(['thaw', trial.thaw_roll])
            frozen = trial.thaw_roll >= 52
        at_message.append([frozen, frozen])  # Active battler and its party slot.
        if frozen:
            blocked = 'freeze'
            events.append('frozen')
            if trial.scenes and trial.setup not in ('flying', 'underground'):
                events.append('freeze_animation')
        else:
            events.append('thawed')
            action = expected(trial)
            blocked, used = action['blocked'], action['used']
            checks.extend(action['checks'])
            for check, _ in action['checks']:
                if check == 'confusion':
                    events.append('confused')
                    if blocked == check:
                        events.append('self_hit')
                elif check == 'attraction':
                    events.append('in_love')
                    if blocked == check:
                        events.append('immobilized')
            events.extend('used ' + move for move in used)
            if action['failed']:
                events.append('failed')
    return dict(checks=checks, events=events, frozen=frozen, party_frozen=frozen, status_at_message=at_message,
                pp=10 - bool(used), blocked=blocked, used=used, history=['SPLASH'] if trial.trainer else used)


def pack(name, rows):
    keys = {'0', '51', '52', '255'} if name == 'thaw_bytes' else {*SELF_THAW, 'SEISMIC_TOSS'}
    samples = {key: state for key, state in rows if key in keys or key.endswith('_player_first_on')}
    return dict(turns=len(rows), sha256=digest(rows), samples=samples)
