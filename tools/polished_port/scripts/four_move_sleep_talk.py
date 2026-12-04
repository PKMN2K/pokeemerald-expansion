"""Four-slot Sleep Talk inputs and the release's physical-slot and byte-consumption contract."""
import hashlib
from itertools import permutations

from build_pokemon_learnsets import ROOT

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/four_move_sleep_talk.json'
LAYOUTS = tuple(permutations(range(4)))
EXCLUDED = {'DIG', 'FLY', 'SKETCH', 'METRONOME', 'SLEEP_TALK', 'SOLAR_BEAM'}


def catalog_cases(layout, partners):
    # Positions of Sleep Talk, Scratch, Seismic Toss and the source identity under test.
    talk, scratch, toss, candidate = layout
    for disabled in (0, scratch + 1, toss + 1, candidate + 1):
        for partner in partners:
            moves = ['NONE'] * 4
            moves[talk], moves[scratch], moves[toss], moves[candidate] = 'SLEEP_TALK', 'SCRATCH', 'SEISMIC_TOSS', partner
            for byte in (0, 1, 2):
                yield moves, disabled, byte


def mask_cases(mask):
    moves = ['SCRATCH' if mask & (1 << slot) else 'DIG' for slot in range(4)]
    moves[moves.index('DIG')] = 'SLEEP_TALK'
    for byte in range(256):
        yield moves, 0, byte


def groups(partners):
    for layout in LAYOUTS:
        yield 'catalog_' + ''.join(map(str, layout)), catalog_cases(layout, partners)
    for mask in range(15):  # At least one blocked slot contains Sleep Talk.
        yield f'mask_{mask}', mask_cases(mask)


def select(moves, disabled, draws):
    blocked = moves[disabled - 1] if disabled else None
    slots = [slot + 1 for slot in (3, 2, 1, 0) if moves[slot] not in EXCLUDED and moves[slot] != blocked]
    if not slots:
        return 0
    limit = 256 - 256 % len(slots)
    for consumed, raw in enumerate(draws, 1):
        if raw < limit:
            return (consumed << 3) | slots[raw % len(slots)]

    raise ValueError(f'No accepted random byte in {draws}')


def packed_result(moves, disabled, byte):
    # Both matrix fixtures follow a rejected 255 with another 255, then 2.
    return select(moves, disabled, (byte, 255, 2))


def digest(row):
    return hashlib.sha256(bytes(row)).hexdigest()


def expected_groups(partners):
    return {key: digest(packed_result(*case) for case in cases) for key, cases in groups(partners)}


TRIALS = {}
PARTNERS = ('SEISMIC_TOSS', 'DEFENSE_CURL', 'AMNESIA')
for slot in range(4):
    moves = PARTNERS[:slot] + ('SLEEP_TALK',) + PARTNERS[slot:]
    for rank in range(3):
        draws = (rank,)
        if (slot, rank) == (0, 2):
            draws = (255, 255, 2)
        elif (slot, rank) == (1, 1):
            draws = (255, 1)
        elif (slot, rank) == (3, 2):
            draws = (254,)
        TRIALS[f'slot{slot + 1}_rank{rank}'] = moves, draws

TRIALS.update({
    'two': (('DIG', 'DEFENSE_CURL', 'SLEEP_TALK', 'SEISMIC_TOSS'), (255,)),
    'one': (('FLY', 'SLEEP_TALK', 'SEISMIC_TOSS', 'SKETCH'), (255,)),
    'blocked': (('METRONOME', 'FLY', 'DIG', 'SLEEP_TALK'), ()),
    'duplicate': (('SEISMIC_TOSS', 'SLEEP_TALK', 'SEISMIC_TOSS', 'AMNESIA'), (1,)),
    'disabled_duplicate': (('SEISMIC_TOSS', 'SLEEP_TALK', 'SEISMIC_TOSS', 'AMNESIA'), (255,)),
    'disabled_last': (('SLEEP_TALK', 'SKETCH', 'FLY', 'SEISMIC_TOSS'), ()),
    'called_struggle': (('SLEEP_TALK', 'DIG', 'STRUGGLE', 'FLY'), (255,)),
})
DISABLED_SLOT = {'disabled_duplicate': 3, 'disabled_last': 4}  # One-based, as on the release.
BATTLES = [(trial, enemy, first) for trial in TRIALS for enemy in (False, True) for first in (False, True)]


def expected_turn(trial, trainer):
    moves, draws = TRIALS[trial]
    packed = select(moves, DISABLED_SLOT.get(trial, 0), draws)
    slot = packed & 7
    assert packed >> 3 == len(draws)
    called = [moves[slot - 1]] if slot else []
    pp = [0] * 4
    pp[moves.index('SLEEP_TALK')] = 9
    state = dict(slot=slot, draws=list(draws), calls=called, pp=pp, sleep=2, moves=list(moves),
                 history=['SPLASH'] if trainer else ['SLEEP_TALK', *called], failed=not slot, missed=False,
                 hp_lost=50 if called == ['SEISMIC_TOSS'] else 0,
                 defense_changes=[int(called == ['DEFENSE_CURL']), 2 * int(called == ['AMNESIA'])])
    if called == ['STRUGGLE']:
        state.update(hp_lost=1 if trainer else 5, recoil=37 if trainer else 38)
    return state
