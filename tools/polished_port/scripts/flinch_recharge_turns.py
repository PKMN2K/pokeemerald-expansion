"""Observe recharge, pending flinches and Steadfast at the release's CheckTurn."""
from action_interrupt_cases import Trial, digest
import attraction_paralysis

REFERENCE = attraction_paralysis.REFERENCE.with_name('flinch_recharge_turns.json')
TEXT_EVENTS = (('speed_rose', 'StatRoseText', 'STRINGID_STATROSE'),)


def groups(moves):
    # A pending flinch with an ability override can also coincide with Gas or recharge.
    normal = Trial(setup='flinch')
    recharge = Trial(setup='recharge')
    steadfast = Trial(flinch_ability='STEADFAST')
    focus = Trial(flinch_ability='INNER_FOCUS')
    controls = [
        ('steadfast', steadfast), ('at_limit', steadfast._replace(speed_stage=6)),
        ('recharge', recharge), ('both', steadfast._replace(setup='recharge')),
        ('flinch', normal), ('focus', focus), ('ordinary', Trial()),
        ('gas_focus', focus._replace(setup='gas')), ('gas_steadfast', steadfast._replace(setup='gas')),
        ('sleep', normal._replace(sleep=1)), ('recharge_before_wake', recharge._replace(sleep=1)),
        ('steadfast_asleep', steadfast._replace(sleep=2)), ('focus_wake', focus._replace(sleep=1)),
        ('sleep_talk', steadfast._replace(move='SLEEP_TALK', sleep=3)),
        ('focus_sleep_talk', focus._replace(move='SLEEP_TALK', sleep=3)),
        ('recharge_confused', recharge._replace(confused=2)),
        ('focus_confused', focus._replace(confused=2, rolls=(84, 127, 64))),
        ('focus_paralyzed', focus._replace(paralyzed=True, rolls=(85, 127, 63))),
        ('steadfast_paralyzed', steadfast._replace(paralyzed=True, rolls=(85, 127, 63))),
        ('focus_attracted', focus._replace(attracted=True, rolls=(85, 128, 64))),
    ]
    yield 'controls', [
        (f"{name}_{'trainer' if trainer else 'player'}_{'first' if first else 'second'}_{'on' if scenes else 'off'}",
         trial._replace(trainer=trainer, first=first, scenes=scenes))
        for name, trial in controls for trainer in (False, True) for first in (True, False) for scenes in (False, True)]
    yield 'speed_stages', [
        (f"{stage}_{'trainer' if trainer else 'player'}_{'on' if scenes else 'off'}",
         steadfast._replace(speed_stage=stage, trainer=trainer, scenes=scenes))
        for stage in range(-6, 7) for trainer in (False, True) for scenes in (False, True)]
    # Attraction catches a protected action before any selected move can execute.
    for name, trial in [('recharge', recharge), ('flinch', normal), ('steadfast', steadfast), ('inner_focus', focus)]:
        yield name, [(move, trial._replace(move=move, scenes=True, attracted=True, paralyzed=True, rolls=(85, 128, 63)))
                     for move in moves]


def expected_turn(trial):
    ability = None if trial.setup == 'gas' else trial.flinch_ability
    pending = trial.setup == 'flinch' or trial.flinch_ability is not None
    setup = trial.setup
    if setup != 'recharge' and pending and ability != 'INNER_FOCUS':
        setup = 'flinch'
    state = attraction_paralysis.expected_turn(trial._replace(setup=setup))
    stage = trial.speed_stage
    if state['blocked'] == 'flinch' and ability == 'STEADFAST' and stage < 6:
        state['events'].append('steadfast')
        if trial.scenes:
            state['events'].append('speed_animation')
        state['events'].append('speed_rose')
        stage += 1
    # CheckTurn clears the matching flag before the text. Recharge leaves
    # a simultaneous flinch for end-of-turn cleanup, bypassing Steadfast.
    at_message = []
    if state['blocked'] in ('recharge', 'flinch'):
        at_message.append([setup == 'recharge' and pending, False])
    return dict(**state, speed_stage=stage, flags_at_message=at_message, flinched=False, recharging=False)


def pack(name, rows):
    keys = {'SEISMIC_TOSS', 'SLEEP_TALK', '-6_player_on', '5_player_on', '6_player_on'}
    return dict(turns=len(rows), sha256=digest(rows),
                samples={key: state for key, state in rows if key in keys or key.endswith('_player_first_on')})
