"""CheckTurn from attraction through Disable and full paralysis in the release ROM."""
from action_interrupt_cases import Trial, digest
import confusion_turns

REFERENCE = confusion_turns.REFERENCE.with_name('attraction_paralysis.json')
TEXT_EVENTS = (('disabled', 'DisabledMoveText', 'STRINGID_PKMNMOVEISDISABLED'),)


def groups(moves):
    # Inject Disable after selection, as if a faster opponent disabled slot one.
    # The three sweeps stop at consecutive checks without executing any move.
    love = Trial(attracted=True, paralyzed=True, rolls=(85, 128, 63))
    sparks = love._replace(rolls=(85, 127, 63))
    passed = sparks._replace(rolls=(85, 127, 64))
    for name, trial in [('attraction', love._replace(setup='disabled')),
                        ('disable', sparks._replace(setup='disabled')), ('paralysis', sparks)]:
        yield name, [(move, trial._replace(move=move, scenes=True)) for move in moves]
    yield 'attraction_bytes', [(str(b), passed._replace(rolls=(85, b, 64), scenes=bool(b & 1))) for b in range(256)]
    yield 'paralysis_bytes', [(str(b), passed._replace(rolls=(85, 127, b), scenes=bool(b & 1))) for b in range(256)]
    controls = [
        ('unaffected', Trial()), ('love_stop', love), ('paralysis_stop', sparks), ('both_pass', passed),
        ('only_love', love._replace(paralyzed=False)), ('only_paralysis', sparks._replace(attracted=False)),
        ('disable', sparks._replace(setup='disabled')), ('love_before_disable', love._replace(setup='disabled')),
        ('recharge', love._replace(setup='recharge')), ('flinch', love._replace(setup='flinch')),
        ('sleep', love._replace(sleep=2, paralyzed=False)), ('wake', love._replace(sleep=1, paralyzed=False)),
        ('confusion', love._replace(confused=2, rolls=(84, 128, 63))),
        ('confusion_pass', sparks._replace(confused=2)), ('confusion_expires', passed._replace(confused=1)),
        ('sleep_talk', love._replace(move='SLEEP_TALK', sleep=3, paralyzed=False)),
    ]
    for setup in ('substitute', 'flying', 'underground'):
        controls.extend([(setup + '_love', love._replace(setup=setup)),
                         (setup + '_paralysis', sparks._replace(setup=setup))])
    yield 'controls', [
        (f"{name}_{'trainer' if trainer else 'player'}_{'first' if first else 'second'}_{'on' if scenes else 'off'}",
         trial._replace(trainer=trainer, first=first, scenes=scenes))
        for name, trial in controls for trainer in (False, True) for first in (True, False) for scenes in (False, True)]


def expected_turn(trial):
    state = confusion_turns.expected_turn(trial, trace_late_checks=True)
    return dict(**state, attracted=trial.attracted, party_paralyzed=trial.paralyzed,
                disable_timer=2 if trial.setup == 'disabled' else 0)


def pack(name, rows):
    keys = {'0', '127', '128', '255'} if name == 'attraction_bytes' else {'0', '63', '64', '255'}
    return dict(turns=len(rows), sha256=digest(rows),
                samples={key: state for key, state in rows
                         if key in keys or key == 'SEISMIC_TOSS' or key.endswith('_player_first_on')})
