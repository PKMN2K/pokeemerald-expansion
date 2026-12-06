"""Pre-move confusion countdown, presentation and random draws in cartridge trainer turns."""
from action_interrupt_cases import Trial, digest, expected
from build_pokemon_learnsets import ROOT

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/confusion_turns.json'
TEXT_EVENTS = (
    ('clear_confusion', 'ConfusedNoMoreText', 'STRINGID_POLISHED_CONFUSED_NO_MORE'),
    ('paralyzed', 'FullyParalyzedText', 'STRINGID_POLISHED_FULLY_PARALYZED'),
)


def groups(moves):
    # Attraction stops a passing or expired check before the selected move
    # executes. Each sweep can therefore exercise all 255 moves in one turn.
    for name, turns, byte in (('self_hit', 2, 84), ('continue', 2, 85), ('expire', 1, 0)):
        yield name, [(move, Trial(move, confused=turns, attracted=True, rolls=(byte, 128, 0), scenes=True))
                     for move in moves]
    yield 'confusion_bytes', [(str(byte), Trial(confused=3, rolls=(byte, 0, 0), scenes=bool(byte % 2)))
                              for byte in range(256)]
    hit = Trial(confused=2, rolls=(84, 0, 0))
    act = Trial(confused=2, rolls=(85, 0, 0))
    controls = [
        ('clear', Trial(confused=1)), ('unaffected', Trial()),
        ('self_hit', hit), ('act', act), ('four_turns', hit._replace(confused=4)), ('five_turns', act._replace(confused=5)),
        ('sleep', hit._replace(sleep=2)), ('wake', hit._replace(sleep=1)),
        ('flinch', hit._replace(setup='flinch')), ('recharge', hit._replace(setup='recharge')),
        ('paralysis_after_pass', act._replace(paralyzed=True)),
        ('sleep_talk', hit._replace(move='SLEEP_TALK', sleep=3)),
    ]
    for setup in ('substitute', 'flying', 'underground'):
        controls.extend([(setup + '_self_hit', hit._replace(setup=setup)),
                         (setup + '_pass', act._replace(setup=setup))])
    yield 'controls', [
        (f"{name}_{'trainer' if trainer else 'player'}_{'first' if first else 'second'}_{'on' if scenes else 'off'}",
         trial._replace(trainer=trainer, first=first, scenes=scenes))
        for name, trial in controls for trainer in (False, True) for first in (True, False) for scenes in (False, True)]


def expected_turn(trial, *, trace_late_checks=False):
    state = expected(trial)
    events = []
    blocked = state['blocked']
    visible = trial.scenes and trial.setup not in ('flying', 'underground')
    timer = trial.confused
    if blocked in ('recharge', 'flinch'):
        events.append(blocked)
    else:
        if trial.sleep:
            if state['sleep'] and visible:
                events.append('sleep_animation')
            events.append('asleep' if state['sleep'] else 'woke')
        if blocked != 'sleep' and timer:
            timer -= 1
            if timer:
                events.append('confused')
                if visible:
                    events.append('confusion_animation')
                events.append('confusion_roll')
                if blocked == 'confusion':
                    events.append('self_hit')
            else:
                events.append('clear_confusion')
        if any(check == 'attraction' for check, _ in state['checks']):
            events.append('in_love')
            if trace_late_checks:
                if visible:
                    events.append('attraction_animation')
                events.append('attraction_roll')
            if blocked == 'attraction':
                events.append('immobilized')
        if blocked == 'disabled':
            events.append('disabled')
        if trace_late_checks and any(check == 'paralysis' for check, _ in state['checks']):
            events.append('paralysis_roll')
        if blocked == 'paralysis':
            events.append('paralyzed')
            if trace_late_checks and visible:
                events.append('paralysis_animation')
        events.extend('used ' + move for move in state['used'])
        if state['failed']:
            events.append('failed')
    return dict(**state, events=events, confusion_timer=timer)


def pack(name, rows):
    keys = {'0', '84', '85', '255'} if name == 'confusion_bytes' else {'SEISMIC_TOSS', 'SLEEP_TALK'}
    return dict(turns=len(rows), sha256=digest(rows),
                samples={key: state for key, state in rows if key in keys or key.endswith('_player_first_on')})
