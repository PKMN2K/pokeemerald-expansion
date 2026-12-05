"""Sleep and wake events in completed turns of the pinned trainer battle."""
from action_interrupt_cases import Trial, digest, expected
from build_pokemon_learnsets import ROOT

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/sleep_turn_presentation.json'
TEXT_EVENTS = (
    ('asleep', 'FastAsleepText', 'STRINGID_PKMNFASTASLEEP'),
    ('woke', 'WokeUpText', 'STRINGID_PKMNWOKEUP'),
    ('confused', 'IsConfusedText', 'STRINGID_PKMNISCONFUSED'),
    ('self_hit', 'HurtItselfText', 'STRINGID_ITHURTCONFUSION'),
    ('in_love', 'InLoveWithText', 'STRINGID_PKMNINLOVE'),
    ('immobilized', 'InfatuationText', 'STRINGID_PKMNIMMOBILIZEDBYLOVE'),
    ('flinch', 'FlinchedText', 'STRINGID_PKMNFLINCHED'),
    ('recharge', 'MustRechargeText', 'STRINGID_PKMNMUSTRECHARGE'),
    ('failed', 'ButItFailedText', 'STRINGID_BUTITFAILED'),
)


def groups(moves):
    for scenes in (False, True):
        yield ('asleep_scenes_on' if scenes else 'asleep_scenes_off'), [
            (move, Trial(move=move, sleep=3, scenes=scenes)) for move in moves]
    # Confusion stops the action after waking, so all 255 choices reach the
    # post-wake checks without differences from the effects of those moves.
    for early in (False, True):
        yield ('wake_early_bird' if early else 'wake_ordinary'), [
            (move, Trial(move=move, sleep=2 if early else 1, early_bird=early, confused=2, rolls=(84, 0, 0),
                         scenes=bool(i % 2))) for i, move in enumerate(moves)]
    controls = (
        ('successful_call', Trial('SLEEP_TALK', sleep=3)),
        ('no_candidate', Trial('SLEEP_TALK', sleep=3, solo=True)),
        ('self_hit', Trial('SLEEP_TALK', sleep=3, confused=2, rolls=(84, 0, 0))),
        ('love_stops', Trial('SLEEP_TALK', sleep=3, attracted=True, rolls=(0, 128, 0))),
        ('early_still_asleep', Trial('SLEEP_TALK', sleep=3, early_bird=True)),
        ('early_wakes_at_one', Trial('SEISMIC_TOSS', sleep=1, early_bird=True)),
        ('early_wakes_at_two', Trial('SLEEP_TALK', sleep=2, early_bird=True)),
        ('gas_suppresses_early_bird', Trial('SLEEP_TALK', sleep=2, early_bird=True, setup='gas')),
        ('ordinary_wake', Trial('SEISMIC_TOSS', sleep=1)),
        ('flinch_before_wake', Trial('SLEEP_TALK', sleep=2, early_bird=True, setup='flinch')),
        ('recharge_before_wake', Trial('SLEEP_TALK', sleep=1, setup='recharge')),
        ('substitute', Trial('SEISMIC_TOSS', sleep=3, setup='substitute')),
        ('substitute_call', Trial('SLEEP_TALK', sleep=3, setup='substitute')),
        ('flying', Trial('SEISMIC_TOSS', sleep=3, setup='flying')),
        ('underground', Trial('SEISMIC_TOSS', sleep=3, setup='underground')),
    )
    yield 'controls', [
        (f"{name}_{'trainer' if trainer else 'player'}_{'first' if first else 'second'}_{'on' if scenes else 'off'}",
         trial._replace(trainer=trainer, first=first, scenes=scenes))
        for name, trial in controls for trainer in (False, True) for first in (True, False) for scenes in (False, True)]


def expected_turn(trial):
    state = expected(trial)
    events = []
    if trial.setup in ('flinch', 'recharge'):
        events.append(trial.setup)
    else:
        if state['sleep']:
            if trial.scenes and trial.setup not in ('flying', 'underground'):
                events.append('sleep_animation')
            events.append('asleep')
        else:
            if trial.early_bird and trial.setup != 'gas':
                events.append('early_bird')
            events.append('woke')
        for check, _ in state['checks']:
            if check == 'confusion':
                events.append('confused')
                if state['self_hit']:
                    events.append('self_hit')
            elif check == 'attraction':
                events.append('in_love')
                if state['blocked'] == check:
                    events.append('immobilized')
        events.extend('used ' + move for move in state['used'])
        if state['failed']:
            events.append('failed')
    return dict(**state, events=events)


def pack(name, rows):
    if name == 'controls':
        samples = {key: state for key, state in rows if key.endswith('_player_first_on')}
    else:
        samples = {key: state for key, state in rows if key in ('SLEEP_TALK', 'SEISMIC_TOSS')}
    return dict(turns=len(rows), sha256=digest(rows), samples=samples)
