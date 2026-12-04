"""Exercise the pinned Smart AI trainer move scores in the Johto ROM."""
from concurrent.futures import ThreadPoolExecutor
from itertools import islice, product
from typing import NamedTuple
import re
import struct

from trainer_move_history_cases import CALLED_MOVES, replay_history
import trainer_replacement_cases as replacements
import trainer_pivot_cases as pivots
import trainer_hazard_pack_cases as hazard_packs
import trainer_delayed_trace_cases as delayed_trace
import trainer_skill_swap_pack_cases as skill_swap
import trainer_called_skill_swap_pack_cases as called_swap
import trainer_transform_cases as transforms
import basic_ai_field_cases as basic_cases
import smart_ai_reactive_cases as reactive_cases
import smart_ai_matchup_cases as matchup_cases
import smart_ai_tactics_cases as tactics_cases

from audit_moves_machines import ROOT, compile_probe
from build_battle_suite import authenticated_sources, source
from test_johto_demo_emulator import A, B, DOWN, LEFT, RIGHT, START, UP, Game
from test_new_bark_battle_emulator import choose_cell, controller

WEATHER = {'clear': 'B_WEATHER_NONE', 'rain': 'B_WEATHER_RAIN_NORMAL',
           'sun': 'B_WEATHER_SUN_NORMAL', 'sand': 'B_WEATHER_SANDSTORM', 'hail': 'B_WEATHER_HAIL'}
SETTERS = basic_cases.SETTERS
RECOVERY = basic_cases.RECOVERY
SPEED_CONTROL = {'AGILITY', 'STRING_SHOT', 'SCARY_FACE'}
PARALYZE = {'GLARE', 'THUNDER_WAVE', 'STUN_SPORE'}
HP_MOVES = {'SUBSTITUTE', 'DESTINY_BOND', 'BELLY_DRUM', 'PAIN_SPLIT', 'EXPLOSION', 'HYPER_BEAM', 'GIGA_IMPACT', 'PURSUIT'}
SELECT = 4

R_BUTTON = 256
L_BUTTON = 512
STATUS_HANDLERS = {
    'AlwaysHit': {'AERIAL_ACE', 'SWIFT', 'FEINT_ATTACK', 'AURA_SPHERE', 'DISARM_VOICE'},
    'Confuse': {'SUPERSONIC', 'CONFUSE_RAY', 'SWEET_KISS'},
    'Attract': {'ATTRACT'}, 'Swagger': {'SWAGGER'}, 'Stomp': {'BODY_SLAM', 'STOMP'},
    'Defrost': {'FLARE_BLITZ', 'SACRED_FIRE'}, 'SpDefenseUp2': {'AMNESIA'}, 'SleepTalk': {'SLEEP_TALK'},
}
STATUS_MOVES = set().union(*STATUS_HANDLERS.values())


class StatusState(NamedTuple):
    accuracy: int = 0
    evasion: int = 0
    sp_defense: int = 0
    minimized: bool = False
    early_bird: bool = False
    status: int | str = 0  # Integer sleep counter, or a non-sleep GBA status constant.


def status_score(move, hp, maximum, target, target_max, first, state, stream):
    if move in STATUS_HANDLERS['AlwaysHit']:
        eligible = state.accuracy <= -3 or state.evasion >= 3
        return 2 if eligible and next(stream) & 255 >= 50 else 0
    if move in STATUS_HANDLERS['Confuse']:
        if target > target_max // 2:
            return 0
        return -int(next(stream) & 255 >= 25) - int(target <= target_max // 4)
    if move in ('SWAGGER', 'ATTRACT'):
        byte = next(stream) & 255
        return int(byte < 200) if first else -int(byte >= 50)
    if move in STATUS_HANDLERS['Stomp']:
        return int(state.minimized and next(stream) & 255 >= 50)
    if move in STATUS_HANDLERS['Defrost']:
        return 5 if state.status == 'STATUS1_FREEZE' else 0
    if move == 'AMNESIA':
        if hp <= maximum // 2 or state.sp_defense >= 4:
            return -1
        return 2 if state.sp_defense < 2 and next(stream) & 255 >= 50 else 0
    assert move == 'SLEEP_TALK'
    sleep = state.status if isinstance(state.status, int) else 0
    return 10 if sleep >= 2 + state.early_bird else -10


def status_cases(row, draws):
    def emit(slots, state, *, hp=100, target=100, first=False, mask=0, seed=7):
        return row(slots, hp, 101, target, 'clear', 'clear', mask, seed, first=first, target_max=101, state=state)

    sure_hit = [('AERIAL_ACE', 'SWIFT', 'FEINT_ATTACK', 'DISARM_VOICE'),
                ('AURA_SPHERE', 'BODY_SLAM', 'STOMP', 'AMNESIA')]
    for slots, acc, evasion, minimized, mask in product(sure_hit, (-3, -2, 0), (0, 2, 3), (False, True), (0, 1, 5, 15)):
        yield emit(slots, StatusState(accuracy=acc, evasion=evasion, minimized=minimized), mask=mask)
    for slots, first, target, mask in product(
            [('SUPERSONIC', 'CONFUSE_RAY', 'SWEET_KISS', 'ATTRACT'), ('SWAGGER', 'ATTRACT', 'SWEET_KISS', 'REFLECT')],
            (False, True), (25, 26, 50, 51), (0, 2, 9, 15)):
        yield emit(slots, StatusState(), first=first, target=target, mask=mask)
    for hp, sp_defense in product((50, 51, 101), (-6, 1, 2, 3, 4, 6)):
        yield emit(('AMNESIA', 'AMNESIA', 'CONFUSE_RAY', 'ATTRACT'), StatusState(sp_defense=sp_defense), hp=hp)
    for status, early_bird, mask in product(
            (0, 1, 2, 3, 7, 'STATUS1_FREEZE', 'STATUS1_FROSTBITE', 'STATUS1_BURN'), (False, True), (0, 1, 6)):
        yield emit(('SLEEP_TALK', 'SACRED_FIRE', 'FLARE_BLITZ', 'STOMP'),
                   StatusState(status=status, early_bird=early_bird), mask=mask)
    # First-slot checks pin both edges without consuming a draw in an earlier slot.
    for move, cutoff, first in [('SWIFT', 50, False), ('CONFUSE_RAY', 25, False), ('BODY_SLAM', 50, False),
                                ('ATTRACT', 200, True), ('SWAGGER', 50, False), ('AMNESIA', 50, False)]:
        for byte in (cutoff - 1, cutoff):
            seed = next(n for n in range(65536) if next(draws(n)) & 255 == byte)
            yield emit((move, 'SLEEP_TALK', 'STOMP', 'ATTRACT'), StatusState(accuracy=-3, minimized=True),
                       target=25, first=first, seed=seed)


def hp_score(move, hp, maximum, target, target_max, attack_stage, last_against_reserve, stream):
    half = 2 * hp <= maximum
    quarter = 4 * hp <= maximum
    if move == 'SUBSTITUTE':
        return -10 * half
    if move == 'DESTINY_BOND':
        return -int(not quarter)
    if move == 'PAIN_SPLIT':
        return -int(target < 2 * hp)
    if move == 'BELLY_DRUM':
        if attack_stage >= 3:
            return -5
        return -(1 + 5 * half) if hp < maximum else 0
    if move == 'EXPLOSION':
        if last_against_reserve or not half:
            return -3
        return -3 if not quarter and next(stream) & 255 >= 20 else 0
    if move == 'PURSUIT':
        if 4 * target <= target_max:
            return 2 * int(next(stream) & 255 >= 128)
        return -int(next(stream) & 255 >= 50)
    assert move in ('HYPER_BEAM', 'GIGA_IMPACT')
    if not half and next(stream) & 255 >= 40:
        return -1 - int(next(stream) & 255 >= 128)
    return int(quarter and next(stream) & 255 >= 128)


def hp_cases(row, draws):
    fixed = ('SUBSTITUTE', 'DESTINY_BOND', 'BELLY_DRUM', 'PAIN_SPLIT')
    for maximum in (100, 301, 714):
        for hp in (1, maximum // 4, maximum // 4 + 1, maximum // 2, maximum // 2 + 1, maximum - 1, maximum):
            for diff, stage, mask in product((-1, 0, 1), (-6, 2, 3, 6), (0, 6)):
                yield row(fixed, hp, maximum, 2 * hp + diff, 'clear', 'clear', mask, 1,
                          target_max=2 * maximum + 1, attack_stage=stage)

    mixed = ('EXPLOSION', 'HYPER_BEAM', 'GIGA_IMPACT', 'PURSUIT')
    for hp, target, last, mask in product((25, 26, 50, 51), (75, 76), (False, True), (0, 1, 5, 15)):
        for slots in (mixed, mixed[::-1]):
            yield row(slots, hp, 100, target, 'clear', 'clear', mask, 7, target_max=301, last_against_reserve=last)

    # Force each random branch on both sides of its threshold, including the
    # conditional second penalty for recharge moves at high HP.
    trials = [('EXPLOSION', 50, 100, 20, False),
              ('PURSUIT', 100, 25, 128, False), ('PURSUIT', 100, 26, 50, False)]
    for move in ('HYPER_BEAM', 'GIGA_IMPACT'):
        trials.extend(((move, 25, 100, 128, False), (move, 51, 100, 40, False),
                       (move, 51, 100, 128, True)))
    for move, hp, target, cutoff, second_draw in trials:
        for byte in (cutoff - 1, cutoff):
            for seed in range(65536):
                stream = draws(seed)
                if second_draw and next(stream) & 255 < 40:
                    continue
                if next(stream) & 255 == byte:
                    break
            else:
                raise AssertionError((move, byte))
            yield row((move, 'REFLECT', 'PURSUIT', 'DESTINY_BOND'), hp, 100, target, 'clear', 'clear', 0, seed)


def cases(draws):
    battle = authenticated_sources()
    asm = battle['engine/battle/ai/scoring.asm']['text']
    effects = set(re.findall(r'^\s*dbw EFFECT_(\w+),\s+AI_Smart_(?:Heal|Roost|HealingLight|LightScreen|Reflect|Safeguard|Thunder|RainDance|SunnyDay|Sandstorm|Hail|Toxic|LeechSeed|SpeedControl|SpeedDownHit|TrickRoom|Paralyze|Substitute|DestinyBond|BellyDrum|PainSplit|Explosion|HyperBeam|Pursuit)$', asm, re.M))
    smart_table = dict(re.findall(r'^\s*dbw EFFECT_(\w+),\s+AI_Smart_(\w+)$', asm, re.M))
    handlers = STATUS_HANDLERS | tactics_cases.HANDLERS | matchup_cases.HANDLERS | reactive_cases.HANDLERS
    status_moves = {handler: set() for handler in handlers}
    files = source.sources()
    basic_cases.check_source(battle['engine/battle/ai/redundant.asm']['text'],
                             battle['data/battle/ai/status_only_effects.asm']['text'],
                             source.default_lines(files['data/moves/moves.asm']))
    mapped = source.move_targets(files)
    def source_list(name):
        return {mapped[m] for m in re.findall(r'^\s*db (\w+)\s*$', battle['data/battle/ai/' + name + '_moves.asm']['text'], re.M)}
    categories = {}
    source_moves = categories, source_list('useful'), source_list('encore')
    moves = set()
    routed = set()
    for line in source.default_lines(files['data/moves/moves.asm']):
        record = re.match(r'move (\w+),\s*EFFECT_(\w+),', line)
        if record:
            parts = [field.strip() for field in line[5:].split(',')]
            categories[mapped[record[1]]] = parts[-1] if int(parts[2]) else None
            if record[2] in smart_table:
                routed.add(record[1])
        if record and smart_table.get(record[2]) in handlers:
            status_moves[smart_table[record[2]]].add(record[1])
        if record and record[2] in effects:
            moves.add(record[1])
    assert len(routed) == 97 and routed == moves | set.union(*status_moves.values())
    assert status_moves == handlers
    assert moves == (set(SETTERS) | RECOVERY | SPEED_CONTROL | PARALYZE | HP_MOVES |
                     {'REFLECT', 'LIGHT_SCREEN', 'SAFEGUARD', 'THUNDER', 'TOXIC', 'LEECH_SEED',
                      'TRICK_ROOM', 'ICY_WIND', 'BUBBLE_BEAM', 'BULLDOZE'})

    def row(slots, hp, maximum, target, weather, effective, mask, seed, speeds=(0, 0), room=False, first=False,
            target_max=100, attack_stage=0, last_against_reserve=False, state=StatusState(), tactics=None):
        tactics = tactics or {}
        usable = {move for i, move in enumerate(slots) if not mask & (1 << i)}
        stream = draws(seed)
        switch_cache = [tactics.get('cached', 0)]
        deltas = []
        basic = [0 if mask & (1 << i) else basic_cases.penalty(m, hp, maximum, weather, tactics, state.status, speeds, room, stream)
                 for i, m in enumerate(slots)]
        discouraged = sum(1 << i for i, penalty in enumerate(basic) if penalty)
        for slot, move in enumerate(slots):
            delta = 0
            if mask & (1 << slot):
                pass
            elif move in RECOVERY:
                third = max(1, maximum // 3)
                delta = 2 if hp <= third else 1 if hp < maximum // 2 else 0 if hp < 2 * third else -2
                if move == 'HEALINGLIGHT' and effective != 'clear':
                    delta += 1 if effective == 'sun' else -1
            elif move in SETTERS:
                if SETTERS[move] == weather:
                    delta = -10
                else:
                    delta = 1 + int(weather != 'clear') - 2 * int(2 * hp <= maximum)
            elif move == 'THUNDER' and weather == 'sun':
                delta = -int(next(stream) & 255 >= 25)
            elif move in ('LIGHT_SCREEN', 'REFLECT') and hp < maximum:
                delta = -int(next(stream) & 255 >= 20)
            elif move == 'SAFEGUARD' and 2 * target <= target_max:
                delta = -int(next(stream) & 255 >= 50)
            elif move in ('TOXIC', 'LEECH_SEED') and 2 * target <= target_max:
                delta = -1
            elif move in SPEED_CONTROL | PARALYZE | {'ICY_WIND', 'TRICK_ROOM'}:
                low_user = 4 * hp <= maximum
                low_target = 4 * target <= target_max
                compares = not ((move == 'ICY_WIND' and (low_user or not first)) or
                                (move in PARALYZE and low_target))
                if compares and speeds[0] == speeds[1]:
                    next(stream)
                faster = speeds[1] > speeds[0] if room else speeds[0] > speeds[1]
                if move in SPEED_CONTROL:
                    delta = -10 if faster else 0
                elif move == 'TRICK_ROOM':
                    delta = -10 if faster else 0 if room else 3
                elif move == 'ICY_WIND':
                    if compares and not faster:
                        delta = 2 * int(next(stream) & 255 >= 30)
                elif low_target:
                    delta = -int(next(stream) & 255 >= 128)
                elif not faster and not low_user:
                    delta = 2 * int(next(stream) & 255 >= 50)
            elif move in HP_MOVES:
                delta = hp_score(move, hp, maximum, target, target_max, attack_stage, last_against_reserve, stream)
            elif move in STATUS_MOVES:
                delta = status_score(move, hp, maximum, target, target_max, first, state, stream)
            elif move in tactics_cases.MOVES:
                delta = tactics_cases.score(move, tactics, usable, hp, maximum, first, speeds, room, state, stream)
            elif move in matchup_cases.MOVES:
                delta = matchup_cases.score(move, tactics, usable, hp, maximum, target, target_max, weather, speeds, room, stream)
            elif move in reactive_cases.MOVES:
                delta = reactive_cases.score(move, tactics, hp, maximum, target, speeds, room, stream, source_moves, switch_cache)
            deltas.append(str(delta + basic[slot]))
        inputs = ', '.join(f'.{key} = {value}' for key, value in tactics.items()) or '0'
        return ('{{' + ', '.join(mapped[m] for m in slots) + '}, '
                + f'{hp}, {maximum}, {target}, {seed}, {next(stream)}, {WEATHER[weather]}, {WEATHER[effective]}, {mask}, {discouraged}, '
                + '{' + ', '.join(deltas) + '}, ' + f'{speeds[0]}, {speeds[1]}, {int(room)}, {int(first)}, '
                + f'{target_max}, DEFAULT_STAT_STAGE + ({attack_stage}), {int(last_against_reserve)}, '
                + f'{state.accuracy}, {state.evasion}, {state.sp_defense}, {int(state.minimized)}, {int(state.early_bird)}, {state.status}, ' + '{' + inputs + '}},')

    for maximum in (1, 95, 100, 251, 714):
        third = max(1, maximum // 3)
        for hp in sorted({min(maximum, max(1, n + d)) for n in (third, maximum // 2, 2 * third, maximum) for d in (-1, 0, 1)}):
            for weather in WEATHER:
                yield row(('RECOVER', 'REST', 'ROOST', 'FRESH_SNACK'), hp, maximum, 50, weather, weather, 0, 1)
                for effective in ((weather,) if weather == 'clear' else (weather, 'clear')):
                    yield row(('HEALINGLIGHT', 'TOXIC', 'LEECH_SEED', 'TACKLE'), hp, maximum, 50, weather, effective, 0, 1)
    for weather in WEATHER:
        for hp in (49, 50, 51):
            yield row(tuple(SETTERS), hp, 100, 100, weather, 'clear', 0, 1)
    # Exercise both sides of each random-byte threshold and the next draw with holes.
    seeds = {byte: next(seed for seed in range(65536) if next(draws(seed)) & 255 == byte)
             for byte in (19, 20, 24, 25, 49, 50)}
    for seed in seeds.values():
        for hp in (99, 100):
            for target in (49, 50, 51):
                for mask in (0, 1, 3, 7, 15):
                    yield row(('THUNDER', 'REFLECT', 'LIGHT_SCREEN', 'SAFEGUARD'), hp, 100, target, 'sun', 'clear', mask, seed)
                yield row(('TOXIC', 'LEECH_SEED', 'THUNDER', 'SAFEGUARD'), hp, 100, target, 'clear', 'clear', 0, seed)

    # Mixed field and speed handlers must consume draws in usable slot order.
    groups = (('AGILITY', 'SCARY_FACE', 'STRING_SHOT', 'TRICK_ROOM'),
              ('THUNDER_WAVE', 'REFLECT', 'ICY_WIND', 'GLARE'),
              ('STUN_SPORE', 'ICY_WIND', 'BUBBLE_BEAM', 'BULLDOZE'))
    speeds_to_test = ((80, 120), (120, 80), (100, 100))
    for slots, speeds, room, first, hp, target, mask in product(
            groups, speeds_to_test, (False, True), (False, True), (25, 26), (25, 26), (0, 2, 5, 15)):
        yield row(slots, hp, 101, target, 'clear', 'clear', mask, 7, speeds, room, first)
    # Put the chance-bearing move first and force the byte either side of each cutoff.
    for slots, target, cutoff in ((('ICY_WIND', 'STUN_SPORE', 'TRICK_ROOM', 'AGILITY'), 100, 30),
                                  (('GLARE', 'THUNDER_WAVE', 'ICY_WIND', 'REFLECT'), 26, 50),
                                  (('THUNDER_WAVE', 'TRICK_ROOM', 'REFLECT', 'GLARE'), 25, 128)):
        for speeds in ((80, 120), (100, 100)):
            skip = int(speeds[0] == speeds[1] and target > 25)
            for byte in (cutoff - 1, cutoff):
                seed = next(n for n in range(65536) if next(islice(draws(n), skip, None)) & 255 == byte)
                yield row(slots, 26, 100, target, 'clear', 'clear', 0, seed, speeds, False, True)

    yield from basic_cases.cases(row, StatusState)
    yield from hp_cases(row, draws)
    yield from status_cases(row, draws)
    yield from tactics_cases.cases(row, draws, StatusState)
    yield from matchup_cases.cases(row, draws)
    yield from reactive_cases.cases(row, draws, source_moves)


def replay(driver, directory, output, draws, *, pivot_group=None):
    rows = list(cases(draws))
    code = (ROOT/'tools/polished_port/tests/smart_field_ai_fixture.c').read_text()
    code = code.replace('/* CALLED MOVES */', ', '.join('MOVE_' + move for move in CALLED_MOVES))
    transform_sets = transforms.move_sets()
    code = code.replace('/* TRANSFORM SETS */', transforms.fixture(transform_sets))
    pivot_pairs = pivots.move_pairs()
    code = code.replace('/* SKILL SWAP PACK CASES */', skill_swap.fixture() + '\n' + called_swap.fixture())
    code = code.replace('/* TRACE PACK CASES */', pivots.trace_pack_fixture())
    code = code.replace('/* PIVOT SETS */', pivots.fixture(pivot_pairs))
    reserve_rows = pivots.reserve_cases()
    code = code.replace('/* PIVOT CHOICES */', pivots.reserve_fixture(reserve_rows))
    teleport_rows = pivots.teleport_cases()
    code = code.replace('/* PAIRED PIVOT CHOICES */', pivots.reserve_fixture(teleport_rows[::2]))
    replacement_rows = list(replacements.cases())
    code = code.replace('/* REPLACEMENT CASES */', replacements.fixture(replacement_rows))
    wrap = ()
    if pivot_group in ('entry', 'hazards', 'traces', 'swaps', 'late_swaps', 'called_swaps', 'delayed_traces'):
        code += (ROOT / 'tools/polished_port/tests/trainer_entry_pack_checkpoint.c').read_text()
        wrap = ('PolishedEntryPackReserveBase',)
    if pivot_group == 'called_swaps':
        checkpoint = (ROOT / 'tools/polished_port/tests/called_skill_swap_pack_checkpoint.c').read_text()
        move_id = next(r['source_id'] for r in pivots.release_move_records() if r['source_move'] == 'SKILL_SWAP')
        seed = next(n for n in range(65536) if next(draws(n)) >> 8 == move_id)
        code += checkpoint.replace('/* METRONOME SEED */', str(seed))
    elf = compile_probe(ROOT, directory, code.replace('/* SOURCE CASES */', '\n'.join(rows)), wrap=wrap)
    if pivot_group:
        contexts = {'items': pivots.ITEM_PIVOTS, 'hits': pivots.HIT_PIVOTS, 'entry': pivots.ENTRY_PACK_KEYS,
                    'swaps': [f'{name}_{scene}' for name in skill_swap.CASES for scene in ('off', 'on')],
                    'called_swaps': [f'{name}_{scene}' for name in called_swap.CASES for scene in ('off', 'on')],
                    'late_swaps': [f'{name}_{scene}' for name in skill_swap.LATE_CASES for scene in ('off', 'on')],
                    'traces': [f'{name}_{scene}' for name in pivots.TRACE_PACKS for scene in ('off', 'on')],
                    'delayed_traces': [f'{name}_{scene}' for name in delayed_trace.HOLDERS for scene in ('off', 'on')],
                    'hazards': [f'{kind}_{scenes}' for kind in hazard_packs.HAZARD_PACKS for scenes in ('off', 'on')]}[pivot_group]
        hit_rows = pivots.hit_pivot_cases() if pivot_group == 'hits' else None
        workers_count = min(8, len(contexts)) if pivot_group == 'called_swaps' else len(contexts)
        with ThreadPoolExecutor(max_workers=workers_count) as workers:
            jobs = {}
            for context in contexts:
                state = directory / context
                state.mkdir()
                if pivot_group == 'called_swaps':
                    jobs[context] = workers.submit(called_swap.replay, driver, elf, state, output, context)
                elif pivot_group in ('swaps', 'late_swaps'):
                    jobs[context] = workers.submit(skill_swap.replay, driver, elf, state, output, context)
                elif pivot_group == 'hazards':
                    jobs[context] = workers.submit(hazard_packs.replay, driver, elf, state, output, context)
                elif pivot_group == 'delayed_traces':
                    jobs[context] = workers.submit(delayed_trace.replay, driver, elf, state, output, context)
                elif pivot_group in ('entry', 'traces'):
                    jobs[context] = workers.submit(pivots.replay_entry_packs, driver, elf, state, output, context, trace=pivot_group == 'traces')
                elif pivot_group == 'items':
                    jobs[context] = workers.submit(pivots.replay_item_reserves, driver, elf, state, output, context)
                else:
                    jobs[context] = workers.submit(pivots.replay_reserves, driver, elf, state, output, hit_rows, hit_pivot=context)
            return {context: job.result() for context, job in jobs.items()}
    result = {}
    status_keys = L_BUTTON | SELECT
    ground_keys = L_BUTTON | SELECT | START
    type_keys = R_BUTTON | SELECT | START
    reactive_keys = L_BUTTON | R_BUTTON | START
    knockout_keys = reactive_keys | SELECT
    for name, key in (('low', A), ('full', B), ('low_control', UP), ('full_control', DOWN),
                      ('sun', LEFT), ('sun_umbrella', RIGHT), ('faster', START | A), ('player_scarf', START | B),
                      ('player_reserve', SELECT | A), ('fainted_reserve', SELECT | B),
                      ('egg_reserve', SELECT | LEFT), ('both_reserves', SELECT | RIGHT),
                      ('asleep', R_BUTTON | A), ('early_bird', R_BUTTON | B), ('gas', R_BUTTON | RIGHT),
                      ('frozen', R_BUTTON | LEFT), ('thawed', R_BUTTON | START | LEFT),
                      ('awake_target', L_BUTTON | A), ('sleeping_target', L_BUTTON | B), ('no_dream_pp', L_BUTTON | START | A),
                      ('awake_basic', L_BUTTON | UP), ('sleeping_basic', L_BUTTON | DOWN),
                      ('poisoned_reserve', L_BUTTON | RIGHT), ('fainted_poisoned_reserve', L_BUTTON | LEFT),
                      ('unseen_protect', L_BUTTON | R_BUTTON | A), ('shown_protect', L_BUTTON | R_BUTTON | B),
                      ('shown_endure', L_BUTTON | R_BUTTON | LEFT), ('herb_protect', L_BUTTON | R_BUTTON | RIGHT),
                      ('drain_water', L_BUTTON | R_BUTTON | SELECT | A), ('drain_sipper', L_BUTTON | R_BUTTON | SELECT | B),
                      ('player_fly', L_BUTTON | R_BUTTON | SELECT | LEFT), ('player_dig', L_BUTTON | R_BUTTON | SELECT | RIGHT),
                      ('priority_below', reactive_keys | A), ('priority_equal', reactive_keys | B),
                      ('priority_faster', reactive_keys | A | B), ('perish_first', reactive_keys | LEFT),
                      ('roar_first', reactive_keys | RIGHT), ('perish_alone', reactive_keys | DOWN),
                      ('encore_history', reactive_keys | UP), ('physical_history', reactive_keys | SELECT | A),
                      ('special_history', reactive_keys | SELECT | B),
                      ('fire_reserve', reactive_keys | SELECT | LEFT), ('grass_reserve', reactive_keys | SELECT | RIGHT),
                      ('bond_damage', reactive_keys | SELECT | UP), ('single_damage', reactive_keys | SELECT | DOWN),
                      ('basic_screens', R_BUTTON | SELECT | UP), ('basic_confusion', R_BUTTON | SELECT | DOWN),
                      ('basic_weather', R_BUTTON | SELECT | LEFT), ('basic_seed_focus', R_BUTTON | SELECT | RIGHT),
                      ('basic_egg_hp', R_BUTTON | SELECT | A), ('basic_no_reserves', R_BUTTON | SELECT | B),
                      ('types_dragon', type_keys | A), ('types_psychic', type_keys | B),
                      ('types_foresight', type_keys | UP),
                      ('types_umbreon', type_keys | DOWN), ('types_umbreon_ring', type_keys | DOWN | B),
                      ('types_wyrdeer', type_keys | LEFT), ('types_wyrdeer_ring', type_keys | LEFT | B),
                      ('types_powder', type_keys | RIGHT), ('types_goggles', type_keys | RIGHT | B),
                      ('types_bug_dark', type_keys | LEFT | A), ('types_cut_fairy', type_keys | UP | A),
                      ('types_hidden_power', type_keys | RIGHT | A), ('types_rock', type_keys | UP | B),
                      ('types_damp', type_keys | UP | LEFT), ('types_no_damp', type_keys | UP | LEFT | A),
                      ('types_damp_breaker', type_keys | UP | LEFT | B), ('types_fairy_rage', type_keys | UP | RIGHT),
                      ('types_fairy_rage_ring', type_keys | UP | RIGHT | A), ('types_spore_sipper', type_keys | DOWN | LEFT),
                      ('types_spore_goggles', type_keys | DOWN | LEFT | A), ('types_pixilate', type_keys | DOWN | RIGHT),
                      ('types_flying', ground_keys | A), ('types_iron_ball', ground_keys | B),
                      ('types_ground_ring', ground_keys | LEFT), ('types_levitate', ground_keys | UP),
                      ('types_levitate_breaker', ground_keys | UP | A), ('types_air_balloon_breaker', ground_keys | UP | B),
                      ('types_focus_ghost', ground_keys | RIGHT), ('types_rain_absorb', ground_keys | DOWN),
                      ('types_rain_balloon', ground_keys | DOWN | A), ('types_water_absorb', status_keys | UP),
                      ('types_water_damp', status_keys | DOWN), ('status_insomnia', status_keys | LEFT),
                      ('status_insomnia_two_badges', status_keys | LEFT | B), ('status_own_tempo', status_keys | RIGHT),
                      ('status_sleep_dark', status_keys | A), ('status_class_two_badges', status_keys | LEFT | A | B),
                      ('risky_below', knockout_keys | UP | A), ('risky_equal', knockout_keys | UP | B),
                      ('risky_seven_badges', knockout_keys | UP | LEFT | A), ('risky_class', knockout_keys | UP | RIGHT | A),
                      ('status_limber', knockout_keys | DOWN | A), ('status_fire', knockout_keys | DOWN | B),
                      ('status_steel', knockout_keys | LEFT | A), ('status_steel_ring', knockout_keys | LEFT | B),
                      ('risky_sheer_force', knockout_keys | DOWN | RIGHT | A),
                      ('risky_torrent', knockout_keys | DOWN | RIGHT | B),
                      ('risky_sheer_force_equal', knockout_keys | RIGHT | A),
                      ('risky_drain', knockout_keys | DOWN | LEFT | A),
                      ('risky_drain_ooze', knockout_keys | DOWN | LEFT | B),
                      ('aggressive_knock_off_item', reactive_keys | A | B | UP | LEFT),
                      ('aggressive_knock_off_empty', reactive_keys | A | B | DOWN | LEFT),
                      ('aggressive_fang_tie', reactive_keys | A | B | UP),
                      ('aggressive_fang_below', reactive_keys | A | B | DOWN),
                      ('aggressive_fixed_tie', reactive_keys | A | B | LEFT),
                      ('aggressive_fixed_immunity', reactive_keys | A | B | RIGHT),
                      ('aggressive_normal', knockout_keys | RIGHT | B),
                      ('aggressive_ghost', knockout_keys | UP | LEFT | B),
                      ('risky_double_kick', knockout_keys | UP | LEFT),
                      ('risky_double_kick_equal', knockout_keys | UP | RIGHT),
                      ('risky_magnitude_bond', knockout_keys | DOWN | LEFT),
                      ('risky_magnitude_equal', knockout_keys | DOWN | RIGHT)):
        game = Game(driver, elf, elf, output, directory)
        try:
            game.frames(160)
            audit = struct.unpack('<3I', game.read(game.sym['gSmartAudit'], 12))
            assert audit == (len(rows), 0, 0), audit
            (offset, counter, recover, rain, light, room, splash, explosion, split, sleep_talk, sacred_fire,
             spore, dream, bell, bond, solar, giga, gust, quake, choice_offset,
             quick, roar, perish, encore, counter_move, coat, reflect, screen, confuse_ray, swagger, sunny_day,
             ice_beam, crunch, focus, seed, baton, foresight, brick_break, psychic, shadow_ball,
             powder, dark_pulse, bug_buzz, cut, hidden_power, aerial_ace, rock_slide, dragon_rage, dragon_claw, hyper_voice, moonblast, spikes,
             surf, hypnosis, thunder_wave, will_o_wisp, toxic, water_pulse, double_kick, bonemerang, magnitude,
             seismic_toss, night_shade, super_fang, knock_off) = struct.unpack('<65I', game.read(game.sym['gSmartLayout'], 260))
            names = {recover: 'Recover', rain: 'Rain Dance', light: 'HealingLight', room: 'Trick Room', splash: 'Splash',
                     explosion: 'Explosion', split: 'Pain Split', sleep_talk: 'Sleep Talk', sacred_fire: 'Sacred Fire',
                     spore: 'Spore', dream: 'Dream Eater', bell: 'Heal Bell', bond: 'Destiny Bond', solar: 'Solar Beam', giga: 'Giga Drain', gust: 'Gust', quake: 'Earthquake',
                     quick: 'Quick Attack', roar: 'Roar', perish: 'Perish Song', encore: 'Encore',
                     counter_move: 'Counter', coat: 'Mirror Coat', reflect: 'Reflect', screen: 'Light Screen',
                     confuse_ray: 'Confuse Ray', swagger: 'Swagger', sunny_day: 'Sunny Day', ice_beam: 'Ice Beam',
                     crunch: 'Crunch', focus: 'Focus Energy', seed: 'Leech Seed', baton: 'Baton Pass',
                     foresight: 'Foresight', brick_break: 'Brick Break', psychic: 'Psychic', shadow_ball: 'Shadow Ball',
                     powder: 'PoisonPowder', dark_pulse: 'Dark Pulse', bug_buzz: 'Bug Buzz', cut: 'Cut',
                     hidden_power: 'Hidden Power', aerial_ace: 'Aerial Ace', rock_slide: 'Rock Slide',
                     dragon_rage: 'Dragon Rage', dragon_claw: 'Dragon Claw', hyper_voice: 'Hyper Voice', moonblast: 'Moonblast', spikes: 'Spikes',
                     surf: 'Surf', hypnosis: 'Hypnosis', thunder_wave: 'Thunder Wave', will_o_wisp: 'Will-O-Wisp', toxic: 'Toxic',
                     water_pulse: 'Water Pulse', double_kick: 'Double Kick', bonemerang: 'Bonemerang', magnitude: 'Magnitude',
                     seismic_toss: 'Seismic Toss', night_shade: 'Night Shade', super_fang: 'Super Fang', knock_off: 'Knock Off'}
            # Capture the announced move before self-KO or Sleep Talk's called move.
            history = game.sym['gLastPrintedMoves' if key & (SELECT | R_BUTTON | L_BUTTON) else 'gLastMoves']
            game.press(key)
            turns = (name, 'room_active') if name == 'player_scarf' else (name,)
            matchup_replay = name in matchup_cases.PROTECTION_BATTLES
            locked_replay = name in matchup_cases.LOCKED_BATTLES
            history_replay = name in reactive_cases.HISTORY_BATTLES
            repeat = matchup_replay or locked_replay or history_replay or name in basic_cases.SCENARIOS
            if repeat:
                turns = (name, name + '_next')
            for index, turn in enumerate(turns):
                menus = () if locked_replay and index else ('HandleInputChooseAction', 'HandleInputChooseMove')
                for symbol in menus:
                    for _ in range(500):
                        if controller(game, symbol):
                            break
                        game.press(A, 6)
                    else:
                        raise AssertionError((turn, symbol))
                    assert game.read(game.sym['gBattleResults'] + counter, 1)[0] == index, turn
                    is_action = symbol.endswith('Action')
                    second_slot = (matchup_replay and (index == 1 or name == 'unseen_protect')
                                   or name == 'types_water_absorb' and index == 1)
                    slot = int(not is_action and second_slot)
                    choose_cell(game, 'gActionSelectionCursor' if is_action else 'gMoveSelectionCursor', slot)
                for _ in range(500):
                    move = int.from_bytes(game.read(history + 2, 2), 'little')
                    finished = game.read(game.sym['gBattleResults'] + counter, 1)[0] > index
                    if repeat and index and finished:
                        # Solar Beam can spend this turn charging before its attack text.
                        move = int.from_bytes(game.read(game.u32(game.sym['gBattleStruct']) + choice_offset, 2), 'little')
                        break
                    if move in names and (index == 0 or (not repeat and (names[move] != result[name]['move'] or finished))):
                        break
                    game.press(A, 6)
                else:
                    raise AssertionError((turn, 'trainer failed to execute a move', move))
                num_slots = 3 if name in ('types_powder', 'types_goggles', 'types_spore_sipper', 'types_spore_goggles') else 2
                if name in basic_cases.GROUND_BATTLES:
                    num_slots = len(basic_cases.GROUND_BATTLES[name][0])
                scores = struct.unpack(f'<{num_slots}i', game.read(game.u32(game.sym['gAiBattleData']) + offset, 4 * num_slots))
                assert move in names, (turn, move, scores)
                result[turn] = dict(move=names[move], scores=scores)
        finally:
            game.close()
    for name, delta in (('low', (2, -1)), ('full', (-2, 1))):
        control = result[name + '_control']['scores']
        assert tuple(a - b for a, b in zip(result[name]['scores'], control)) == delta, result
    assert result['low']['move'] == 'Recover' and result['full']['move'] == 'Rain Dance', result
    assert result['sun'] == dict(move='HealingLight', scores=(103, 100)), result
    assert result['sun_umbrella'] == dict(move='HealingLight', scores=(102, 100)), result
    assert result['faster'] == dict(move='Splash', scores=(80, 100)), result
    assert result['player_scarf'] == dict(move='Trick Room', scores=(103, 100)), result
    assert result['room_active'] == dict(move='Splash', scores=(80, 100)), result
    assert result['player_reserve'] == dict(move='Pain Split', scores=(97, 99)), result
    for name in ('fainted_reserve', 'egg_reserve', 'both_reserves'):
        assert result[name] == dict(move='Explosion', scores=(100, 99)), result
    for name in ('asleep', 'gas'):
        assert result[name] == dict(move='Sleep Talk', scores=(110, 100)), result
    assert result['early_bird'] == dict(move='Splash', scores=(90, 100)), result
    assert result['frozen'] == dict(move='Sacred Fire', scores=(105, 102)), result
    assert result['thawed'] == dict(move='Recover', scores=(100, 102)), result
    basic_cases.check_battles(result)
    tactics_cases.check_battles(result)
    matchup_cases.check_battles(result)
    reactive_cases.check_battles(result)
    # Teleport uses a separate emulator and save states so both catalogs fit in the same CI step.
    teleport_dir = directory / 'teleport'
    teleport_dir.mkdir()
    with ThreadPoolExecutor(max_workers=1) as worker:
        teleport = worker.submit(pivots.replay_reserves, driver, elf, teleport_dir, output, teleport_rows, teleport=True)
        return dict(cases=len(rows), battles=result, sleep_talk_reveals=replay_history(driver, elf, directory, output),
                    replacements=replacements.replay(driver, elf, directory, output, replacement_rows),
                    transform_reveals=transforms.replay(driver, elf, directory, output, transform_sets),
                    baton_pass_reserves=pivots.replay_reserves(driver, elf, directory, output, reserve_rows),
                    **pivots.replay(driver, elf, directory, output, pivot_pairs), teleport_reserves=teleport.result())
