"""Three-slot Sleep Talk cases shared by the cartridge recorder and the GBA replay."""
from itertools import permutations

from build_pokemon_learnsets import ROOT

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/three_move_sleep_talk.json'
# Each layout locates Sleep Talk, Scratch and the move under test.
LAYOUTS = list(permutations(range(3)))
# The bytes choose a rank at the cartridge's RandomRange input. The GBA battles
# reach these branches by varying the timing of the Fight menu selection.
TRIALS = {
    'hit': (('SLEEP_TALK', 'TACKLE', 'SEISMIC_TOSS'), (1,)),
    'empty': (('SLEEP_TALK', 'TACKLE', 'SEISMIC_TOSS'), (0,)),
    'repeat_empty': (('TACKLE', 'SLEEP_TALK', 'SEISMIC_TOSS'), (1, 1, 0)),
    'repeat_hit': (('TACKLE', 'SEISMIC_TOSS', 'SLEEP_TALK'), (0, 1)),
    'no_candidate': (('DIG', 'FLY', 'SLEEP_TALK'), ()),
    'self_only': (('TACKLE', 'SLEEP_TALK', 'DIG'), (0,)),
    'called_dig': (('SLEEP_TALK', 'TACKLE', 'DIG'), (0,)),
    'called_fly': (('SLEEP_TALK', 'TACKLE', 'FLY'), (0,)),
    'called_solar_beam': (('SLEEP_TALK', 'TACKLE', 'SOLAR_BEAM'), (0,)),
    'called_metronome': (('SLEEP_TALK', 'TACKLE', 'METRONOME'), (0,)),
    'called_struggle': (('SLEEP_TALK', 'TACKLE', 'STRUGGLE'), (1,)),
    'called_sketch': (('SLEEP_TALK', 'TACKLE', 'SKETCH'), (0,)),
}
BATTLES = [(trial, trainer, first) for trial in TRIALS for trainer in (False, True) for first in (False, True)]


def name(trial, trainer, first):
    return f'{trial}_{"trainer" if trainer else "player"}_{"first" if first else "last"}'


def gba_turn(trial, trainer, recorded):
    if trial != 'self_only':
        return recorded
    # The cartridge has no exit. The GBA returns to the action menu after the
    # first recursive call, so a slower player gets to show Splash this turn.
    return dict(recorded, calls=['SLEEP_TALK'], failed=True,
                history=['SPLASH'] if trainer else ['SLEEP_TALK'])
