"""Replay trainer move history and reserve choices for the release's switching moves."""
import hashlib
import json
import struct
from typing import NamedTuple

from build_pokemon_learnsets import MOVE_IDENTITIES, PIN, ROOT
from test_johto_demo_emulator import A, B, DOWN, LEFT, RIGHT, START, UP, Game
from test_new_bark_battle_emulator import choose_cell, controller, task_active
from test_new_bark_intro_emulator import party
from trainer_replacement_cases import Case, cases as replacement_cases
from trainer_transform_cases import (TransformLayout, battle_message, check_conversion_choice, check_metronome_call,
                                     finish_announced_turn, select_next_move, wait_for_reveal)

SELECT, R_BUTTON, L_BUTTON = 4, 256, 512
RESERVE_REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/trainer_baton_pass_reserves.json'
TELEPORT_REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/trainer_teleport_reserves.json'
HIT_PIVOT_REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/trainer_hit_pivot_reserves.json'
HIT_PIVOTS = {'U_TURN': ('U-turn', LEFT), 'VOLT_SWITCH': ('Volt Switch', RIGHT)}


ITEM_PIVOT_REFERENCE = RESERVE_REFERENCE.with_name('trainer_item_pivot_reserves.json')
ENTRY_PACK_REFERENCE = RESERVE_REFERENCE.with_name('trainer_entry_pack_reserves.json')
ENTRY_PACK_KEYS = {'opening_off': DOWN | A, 'opening_on': DOWN | A | RIGHT,
                   'switch_off': DOWN | B, 'switch_on': DOWN | B | RIGHT}


TRACE_PACK_REFERENCE = RESERVE_REFERENCE.with_name('trainer_trace_pack_reserves.json')


class TracePack(NamedTuple):
    species: str
    ability_slot: int
    timing: str
    backup_move: str


# Both source families exercise both opening orders and a manual switch.
TRACE_PACKS = {
    'abra_first': TracePack('ABRA', 2, 'first', 'BITE'),
    'kadabra_second': TracePack('KADABRA', 2, 'second', 'BITE'),
    'alakazam_switch': TracePack('ALAKAZAM', 2, 'switch', 'BITE'),
    'porygon_first': TracePack('PORYGON', 0, 'first', 'LOW_KICK'),
    'porygon2_second': TracePack('PORYGON2', 0, 'second', 'LOW_KICK'),
    'porygon_switch': TracePack('PORYGON', 0, 'switch', 'LOW_KICK'),
}


def trace_pack_fixture():
    return '\n'.join(f'    {{SPECIES_{c.species}, {c.ability_slot}, {str(c.timing == "switch").upper()}, '
                     f'{1 if c.timing == "first" else 240}, MOVE_{c.backup_move}}},' for c in TRACE_PACKS.values())


class ItemPivot(NamedTuple):
    key: int
    item: str
    moves: tuple[str, str, str, str]
    trigger: str


ITEM_PIVOTS = {
    'button': ItemPivot(UP, 'EJECT_BUTTON', ('HIDDEN_POWER', 'GROWL', 'DEFENSE_CURL', 'SPLASH'), 'Hidden Power'),
    'target_pack': ItemPivot(DOWN, 'EJECT_PACK', ('LEER', 'GROWL', 'DEFENSE_CURL', 'SPLASH'), 'Leer'),
    'user_pack': ItemPivot(UP | A, 'EJECT_PACK', ('SPLASH', 'GROWL', 'DEFENSE_CURL', 'SHELL_SMASH'), 'Shell Smash'),
}


def choices_digest(choices):
    table = json.dumps(choices, sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(table).hexdigest()


def release_move_records():
    records = json.loads(MOVE_IDENTITIES.read_text())['records'][1:]
    assert [r['source_id'] for r in records] == list(range(1, 256))
    return records


def move_pairs():
    records = release_move_records()
    return [records[i:i + 2] for i in range(0, len(records), 2)]


def fixture(pairs):
    return '\n'.join('    {MOVE_SPLASH, ' + ', '.join(r['target_move'] for r in pair) + ', MOVE_BATON_PASS},'
                     for pair in pairs)


def finish_trainer_pass(game, history, copied, names):
    saw_pass = False
    for _ in range(800):
        assert game.read(history, 8) == copied, (names, 'trainer pivot lost player history')
        saw_pass |= 'used Baton Pass!' in battle_message(game)
        if controller(game, 'HandleInputChooseAction'):
            assert saw_pass, (names, 'trainer did not announce Baton Pass')
            assert struct.unpack('<2H', game.read(game.sym['gBattlerPartyIndexes'], 4)) == (0, 1), (names, 'trainer pivot')
            return
        game.press(A, 6)
    raise AssertionError((names, 'no action after trainer pivot'))


def choose_player_reserve(game, history, slot_offset, names, *, before, after, incoming, pp_check=None):
    chose_reserve = False
    for _ in range(1000):
        if task_active(game, 'Task_HandleChooseMonInput'):
            assert game.read(history, 8) == before, (names, 'move history at party choice', incoming)
            if pp_check:
                address, expected = pp_check
                assert game.read(address, 4) == expected, (names, 'Baton Pass PP at party choice', expected)
            if game.read(game.sym['gPartyMenu'] + slot_offset, 1)[0] == 1:
                game.press(A, 12)
                chose_reserve = True
            else:
                game.press(RIGHT, 12)
        elif controller(game, 'HandleInputChooseAction'):
            assert chose_reserve, (names, 'player reserve was never selected')
            active = struct.unpack('<2H', game.read(game.sym['gBattlerPartyIndexes'], 4))
            assert active == (incoming, 1), (names, 'player pivot', incoming, active)
            assert game.read(history, 8) == after, (names, 'move history after player pivot', incoming)
            return
        else:
            game.press(A, 6)
    raise AssertionError((names, 'no action after player pivot'))


def check_duplicate_pass(game, history, slot_offset, names, copied, pp):
    game.snapshot('before-duplicate-pass')
    for slot in (2, 3):
        if slot == 3:
            game.restore('before-duplicate-pass')
        assert game.read(pp, 4) == bytes([4, 5, 5, 5]), (names, 'PP before Baton Pass')
        select_next_move(game, slot)
        expected = bytearray([4, 5, 5, 5])
        expected[slot] -= 1
        choose_player_reserve(game, history, slot_offset, names, before=copied, after=bytes(8), incoming=1,
                              pp_check=(pp, expected))


def check_rain(game, duration_offset, rain, turns):
    weather = int.from_bytes(game.read(game.sym['gBattleWeather'], 2), 'little')
    remaining = game.read(game.u32(game.sym['gBattleStruct']) + duration_offset, 1)[0]
    assert (weather, remaining) == (rain if turns else 0, turns), ('Rain Dance after switch or turn', turns, weather, remaining)


def check_copied_struggle(game, history, copied, transform, hp_offset, max_hp_offset):
    player = game.sym['gBattleMons']
    target = player + transform.mon_size
    def hp(address):
        return int.from_bytes(game.read(address, 2), 'little')

    before = hp(player + hp_offset)
    target_before = hp(target + hp_offset)
    recoil = max(1, hp(player + max_hp_offset) // 4)
    known = struct.unpack('<4H', copied)
    assert known[1] == transform.struggle and known[3] == 0, ('last move set', known)
    select_next_move(game, 1)
    finish_announced_turn(game, history, known)
    assert hp(target + hp_offset) < target_before, 'copied Struggle did not damage Magikarp'
    assert hp(player + hp_offset) == before - recoil, 'copied Struggle recoil'
    assert game.read(player + transform.pp_offset, 4) == bytes([4, 5, 5, 0]), 'copied Struggle consumed PP'


def replay(driver, elf, directory, output, pairs):
    game = Game(driver, elf, elf, output, directory)
    try:
        game.frames(160)
        game.press(START | SELECT)
        game.snapshot('pivot-selection')
        history = game.sym['gPolishedPlayerUsedMoves']
        indexes = game.sym['gBattlerPartyIndexes']
        transform = TransformLayout(*struct.unpack('<7I', game.read(game.sym['gTransformLayout'], 28)))
        layout = struct.unpack('<10I', game.read(game.sym['gPivotLayout'], 40))
        slot_offset, growl, baton_pass, splash, atk_stage_offset, water, duration_offset, rain, hp_offset, max_hp_offset = layout
        player = game.sym['gBattleMons']
        player_types = player + transform.types_offset
        atk_def = player + atk_stage_offset
        psyduck_moves = struct.pack('<4H', growl, baton_pass, 0, 0)
        magikarp_moves = struct.pack('<4H', splash, 0, 0, 0)
        observed, followups = [], []
        for index, pair in enumerate(pairs):
            names = [r['source_move'] for r in pair]
            game.restore('pivot-selection')
            case = index + 1
            game.press((case & ~START) | (L_BUTTON if case & START else 0), 1)
            copied = game.read(game.sym['gPivotSets'] + index * 8, 8)
            for _ in range(600):
                if controller(game, 'HandleInputChooseAction'):
                    break
                game.press(A, 6)
            else:
                raise AssertionError((names, 'opening action menu'))
            assert game.read(indexes, 4) == bytes(4) and game.read(history, 8) == copied, (names, 'Imposter reveal')
            expected_pp = bytes([5, *(1 if name == 'SKETCH' else 5 for name in names), 5]).ljust(4, b'\0')
            actual_pp = game.read(player + transform.pp_offset, 4)
            assert actual_pp == expected_pp, (names, 'Imposter PP', actual_pp, expected_pp)
            uses_rain = 'RAIN_DANCE' in names
            select_next_move(game, 1 + names.index('RAIN_DANCE') if uses_rain else 0)
            finish_trainer_pass(game, history, copied, names)
            if uses_rain:
                check_rain(game, duration_offset, rain, 4)
            before_pass = copied
            if 'METRONOME' in names:
                select_next_move(game, 1 + names.index('METRONOME'))
                moves = struct.unpack('<4H', copied)
                known = check_metronome_call(game, history, moves, moves)
                finish_announced_turn(game, history, known)
                before_pass = struct.pack('<4H', *known)
                followups.append('METRONOME')
            if 'TRANSFORM' in names:
                # Copy Magikarp, then replay the same decision to exercise Baton Pass as well.
                game.snapshot('before-second-transform')
                select_next_move(game, 1 + names.index('TRANSFORM'))
                known = (splash, 0, 0, 0)
                wait_for_reveal(game, history, struct.unpack('<4H', copied), known)
                finish_announced_turn(game, history, known)
                assert game.read(player + transform.moves_offset, 8) == magikarp_moves, (names, 'second Transform')
                game.restore('before-second-transform')
                followups.append('TRANSFORM')
            if 'SPLASH' in names:
                # Slot one was spent before the trainer passed. Now spend the second copy.
                pp = player + transform.pp_offset
                assert game.read(pp, 4) == bytes([4, 5, 5, 5]), (names, 'first Splash PP')
                select_next_move(game, 1 + names.index('SPLASH'))
                finish_announced_turn(game, history, struct.unpack('<4H', copied))
                assert game.read(pp, 4) == bytes([4, 5, 4, 5]), (names, 'second Splash PP')
                followups.append('SPLASH')
            if 'CONVERSION' in names:
                known = struct.unpack('<4H', copied)
                bulk_up_slot = 1 + names.index('BULK_UP')
                stages = game.read(atk_def, 2)
                select_next_move(game, 1 + names.index('CONVERSION'))
                check_conversion_choice(game, history, known, bulk_up_slot, player_types, transform.fighting)
                assert game.read(atk_def, 2) == stages, (names, 'selecting a type raised stats')
                select_next_move(game, bulk_up_slot)
                finish_announced_turn(game, history, known)
                boosted = bytes(stage + 1 for stage in stages)
                assert game.read(atk_def, 2) == boosted, (names, 'Bulk Up boosts')
            if 'STRUGGLE' in names:
                check_copied_struggle(game, history, copied, transform, hp_offset, max_hp_offset)
                followups.append('STRUGGLE')
            if 'BATON_PASS' in names:
                check_duplicate_pass(game, history, slot_offset, names, copied, player + transform.pp_offset)
                followups.append('BATON_PASS')
            else:
                select_next_move(game, len(pair) + 1)
                choose_player_reserve(game, history, slot_offset, names, before=before_pass, after=bytes(8), incoming=1)
            if uses_rain:
                check_rain(game, duration_offset, rain, 3)
            if 'CONVERSION' in names:
                assert game.read(atk_def, 2) == boosted, (names, 'Psyduck lost Bulk Up boosts')
                assert game.read(player_types, 2) == bytes([water, water]), (names, 'incoming Psyduck types')
                followups.append('CONVERSION')
            select_next_move(game, 0)
            wait_for_reveal(game, history, (0, 0, 0, 0), (growl, 0, 0, 0))
            finish_announced_turn(game, history, (growl, 0, 0, 0))
            if uses_rain:
                check_rain(game, duration_offset, rain, 2)
            select_next_move(game, 1)  # Psyduck passes back to Ditto, which copies Magikarp.
            choose_player_reserve(game, history, slot_offset, names,
                                  before=psyduck_moves, after=magikarp_moves, incoming=0)
            assert game.read(player + transform.moves_offset, 8) == magikarp_moves, (names, 'returning Ditto moves')
            if uses_rain:
                check_rain(game, duration_offset, rain, 1)
                select_next_move(game, 0)
                finish_announced_turn(game, history, (splash, 0, 0, 0))
                check_rain(game, duration_offset, rain, 0)
                followups.append('RAIN_DANCE')
            observed.extend(names)
        return dict(baton_pass_knowledge=observed, baton_pass_followups=followups)
    finally:
        game.close()


COPIED_SETS = (
    ('SPLASH', 'GROWL', 'LEER', 'BATON_PASS'),
    ('SPLASH', 'HIDDEN_POWER', 'LEER', 'BATON_PASS'),
    ('SPLASH', 'STRUGGLE', 'HIDDEN_POWER', 'BATON_PASS'),
    ('SPLASH', 'HIDDEN_POWER', 'STRUGGLE', 'BATON_PASS'),
)


def reserve_move_catalog():
    catalog = json.loads((ROOT / 'tools/polished_port/manifests/attack_suite.json').read_text())
    assert catalog['source_commit'] == PIN
    attacks, statuses = {}, {}
    for row in catalog['moves']:
        category = row['source_category']
        assert category in ('PHYSICAL', 'SPECIAL', 'STATUS')
        group = statuses if category == 'STATUS' else attacks
        group[row['source_move']] = row['target_move'].removeprefix('MOVE_')
    names = list(attacks)
    assert len(names) == 176 and [names[i] for i in (0, 95, 96, 143, 144, -1)] == [
        'ACROBATICS', 'DREAM_EATER', 'POISON_JAB', 'STEEL_WING', 'RETURN', 'STRUGGLE']
    assert len(statuses) == 79 and attacks.keys().isdisjoint(statuses)
    return attacks, statuses


def revealed_status_moves(move, pivot):
    default = ('SPLASH', 'GROWL', 'LEER', pivot)
    # The usable pivot must have a single slot even when it is the tested move.
    return default if move in default else ('SPLASH', move, 'LEER', pivot)


def reserve_cases():
    matchups = {case.name: case for case in replacement_cases()}
    attacks, statuses = reserve_move_catalog()
    rows = []
    for index, (name, target_move) in enumerate(attacks.items()):
        case = matchups[name]
        assert target_move in (case.first, case.second), (name, case.first, case.second)
        copied = COPIED_SETS[0 if index < 48 else 1 + (index - 48) % 3]
        inverse = 48 <= index < 96 and (index // 2) % 2 == 1
        case = case._replace(second_species='TANGELA', inverse=inverse)
        rows.append((case, copied))
        # Replay Poison Jab through Struggle with the same reserves on both type charts.
        if index >= 96:
            rows.append((case._replace(name='inverse_' + name, inverse=True), copied))
            # Tackle against Gengar and Dragon Pulse against Azumarill both score
            # immune. A later attack losing to that benchmark is tied for first.
            if case.second == target_move and case.expected_slot == 2:
                rows.append((case._replace(name='reverse_' + name, first=case.second, second=case.first), copied))
    # The two typeless attacks tie unless the release blocks Struggle as a listed move.
    for name, species, ability, item, slot in (
            ('plain', 'PSYDUCK', 0, 'NONE', 2),
            ('grass', 'TANGELA', 0, 'NONE', 3),
            ('goggles', 'PSYDUCK', 0, 'SAFETY_GOGGLES', 3),
            ('overcoat', 'SHELLDER', 2, 'NONE', 3),
            ('soundproof', 'VOLTORB', 0, 'NONE', 3),
            ('bulletproof', 'URSALUNA', 1, 'NONE', 3)):
        case = Case('struggle_' + name, 'STRUGGLE', 'HIDDEN_POWER', slot, 10, second_species='TANGELA',
                    player_species=species, player_ability_slot=ability, player_item=item)
        rows.append((case, COPIED_SETS[1]))
    # Facing Water, a status-only reserve scores neutral. Water Gun on the
    # other reserve is resisted in an ordinary battle and super effective for Inver.
    extra_moves = (
        ('WATER_GUN', 'NONE', 'NONE'),
        ('GROWL', 'WATER_GUN', 'NONE'),
        ('GROWL', 'LEER', 'WATER_GUN'),
    )
    for index, (name, move) in enumerate(statuses.items()):
        case = matchups[name]._replace(second_species='TANGELA', fourth_pp=0,
                                       first_extra_moves=extra_moves[index % len(extra_moves)])
        assert case.first == case.second == move
        copied = revealed_status_moves(move, 'BATON_PASS')
        rows.append((case, copied))
        rows.append((case._replace(name='inverse_' + name, inverse=True, expected_slot=2, score=11), copied))
    return rows


def teleport_cases():
    attacks, statuses = reserve_move_catalog()
    primary = {case.name: (case, copied) for case, copied in reserve_cases()}
    rows = []
    for record in release_move_records():
        name = record['source_move']
        case, copied = primary[name]
        if name in statuses:
            copied = revealed_status_moves(statuses[name], 'TELEPORT')
        else:
            move = attacks[name]
            assert move in (case.first, case.second)
            # Put the tested attack first so it can also be sent in on a tie.
            if case.second == move:
                case = case._replace(first=move, second=case.first)
            copied = (*copied[:3], 'TELEPORT')
        rows.append((case._replace(inverse=False), copied))
        rows.append((case._replace(name='inverse_' + name, inverse=True), copied))
    return rows


def hit_pivot_cases():
    rows = []
    for index, (case, _) in enumerate(teleport_cases()):
        fourth = 'HIDDEN_POWER' if (index // 2) % 2 else 'GROWL'
        rows.append((case, ('SPLASH', 'LEER', 'DEFENSE_CURL', fourth)))
    return rows


def reserve_fixture(rows):
    def move_slots(moves):
        return '{' + ', '.join('MOVE_' + move for move in moves) + '}'

    return '\n'.join(
        f'    {{{move_slots((case.first, *case.first_extra_moves))}, MOVE_{case.second}, {move_slots(copied)}, '
        f'{int(case.inverse)}, SPECIES_{case.player_species}, {case.player_ability_slot}, ITEM_{case.player_item}, '
        f'{case.fourth_pp}}},' for case, copied in rows)


def reveal_before_hit(game, indexes, history, moves):
    for slot in range(3):
        select_next_move(game, slot)
        for _ in range(500):
            if controller(game, 'HandleInputChooseAction'):
                break
            game.press(A, 12)
        else:
            raise AssertionError(('no action menu after revealed slot', slot))
        assert game.read(indexes, 4) == bytes(4), ('early switch', slot)
        assert game.read(history, 8) == moves[:2 * (slot + 1)].ljust(8, b'\0'), ('move history', slot)


def reserve_move_ids(game):
    # These ROM rows contain the target move IDs in pinned source order.
    pairs = move_pairs()
    packed = game.read(game.sym['gPivotSets'], 8 * len(pairs))
    move_ids = {record['target_move'].removeprefix('MOVE_'): slots[i + 1]
                for pair, slots in zip(pairs, struct.iter_unpack('<4H', packed), strict=True)
                for i, record in enumerate(pair)}
    move_ids['NONE'] = 0
    return move_ids


def replay_entry_pack_chart(game, context, inverse, rows, move_ids, expected, *, holder_slot, backup, known, after_send=None):
    # Resume the same live controller request for each reserve move. The
    # fixture changes only slot three's move before the production selector runs.
    ready = game.sym['gEntryPackReady']
    indexes, history = game.sym['gBattlerPartyIndexes'], game.sym['gPolishedPlayerUsedMoves']
    assert game.u32(ready)
    choices, sent = {}, set()
    original_move = party(game, enemy=True, details=True)[2]['moves'][0]
    game.snapshot('selector')
    for row in rows:
        key = ('inverse_' if inverse else '') + row['source_move']
        move = move_ids[row['target_move'].removeprefix('MOVE_')]
        game.restore('selector')
        # Let the move already configured at battle start run untouched.
        game.frames(1, R_BUTTON if move == original_move else R_BUTTON | row['source_id'])
        for _ in range(160):
            slot = int.from_bytes(game.read(indexes + 2, 2), 'little')
            if slot != holder_slot:
                break
            game.press(A, 7)
        assert slot in (2, 3) and not game.u32(ready), (context, key, 'reserve', slot)
        bench = party(game, enemy=True, details=True)
        assert bench[2]['moves'][0] == move and bench[3]['moves'][0] == backup and bench[holder_slot]['item'] == 0
        assert game.read(history, 8) == known
        if after_send is not None:
            after_send(key)
        choices[key] = [slot, game.read(game.sym['gPolishedAiSwitchScore'], 1)[0]]
        assert choices[key] == expected[key], (context, key, choices[key], expected[key])
        if bench[slot]['moves'][0] == move:
            sent.add(row['source_move'])
    return choices, sent


def open_reserve_trial(game, index, row, move_ids, indexes, history, expected_history):
    game.press((index & ~START) | (L_BUTTON if index & START else 0), 1)
    for _ in range(600):
        if controller(game, 'HandleInputChooseAction'):
            break
        game.press(A, 6)
    else:
        raise AssertionError((row.name, 'opening action menu'))
    assert game.read(indexes, 4) == bytes(4), row.name
    assert game.read(history, 8) == expected_history, row.name
    trainer = party(game, enemy=True, details=True)
    assert [mon['hp'] > 0 for mon in trainer] == [True, False, True, True], row.name
    reserve_moves = ((row.first, *row.first_extra_moves), (row.second, 'NONE', 'NONE', 'NONE'))
    for mon, slots in zip(trainer[2:], reserve_moves, strict=True):
        assert not mon['is_egg'] and mon['moves'] == [move_ids[m] for m in slots], (row.name, slots, mon)
    if row.first_extra_moves[-1] != 'NONE':
        assert trainer[2]['pp'][3] == row.fourth_pp, (row.name, 'fourth move PP')
    return trainer


def replay_reserves(driver, elf, directory, output, rows, *, teleport=False, hit_pivot=None):
    results = {}
    if hit_pivot:
        pivot, key = HIT_PIVOTS[hit_pivot]
        expected = json.loads(HIT_PIVOT_REFERENCE.read_text())['choices'][hit_pivot]
        rows = [*rows, (rows[0][0]._replace(name='protect'), ('SPLASH', 'LEER', 'DEFENSE_CURL', 'PROTECT'))]
    else:
        expected = json.loads((TELEPORT_REFERENCE if teleport else RESERVE_REFERENCE).read_text())['choices']
        pivot, key = ('Teleport', B) if teleport else ('Baton Pass', A)
    attacks, statuses = reserve_move_catalog()
    required_on_entry = attacks | statuses if teleport or hit_pivot else dict(list(attacks.items())[96:])
    sent_in = set()
    protected = False
    game = Game(driver, elf, elf, output, directory)
    try:
        game.frames(160)
        game.press(START | SELECT | key)
        game.snapshot('pivot-reserve-selection')
        history = game.sym['gPolishedPlayerUsedMoves']
        indexes = game.sym['gBattlerPartyIndexes']
        player_hp = game.sym['gBattleMons'] + game.u32(game.sym['gPivotLayout'] + 8 * 4)
        move_ids = reserve_move_ids(game)
        for index, (row, moves) in enumerate(rows, 1):
            game.restore('pivot-reserve-selection')
            copied = struct.pack('<4H', *(move_ids[move] for move in moves))
            trainer = open_reserve_trial(game, index, row, move_ids, indexes, history, bytes(8) if hit_pivot else copied)
            if hit_pivot:
                assert trainer[0]['moves'] == [move_ids[hit_pivot], 0, 0, 0], row.name
                reveal_before_hit(game, indexes, history, copied)
            hp_before = int.from_bytes(game.read(player_hp, 2), 'little') if hit_pivot else 0
            select_next_move(game, 3 if hit_pivot else 0)
            saw_pivot = saw_block = False
            block_text = None
            for _ in range(600):
                message = battle_message(game)
                saw_pivot |= f'used {pivot}!' in message
                if row.name == 'protect':
                    # Protect announces its user first. The blocked attack then names that same defender.
                    if not saw_pivot and message.endswith(' protected itself!'):
                        defender = message.removesuffix(' protected itself!')
                        block_text = f'{defender} is protecting itself!'
                    elif saw_pivot and message == block_text:
                        saw_block = True
                player, incoming = struct.unpack('<2H', game.read(indexes, 4))
                if incoming:
                    assert saw_pivot and player == 0 and game.read(history, 8) == copied, (pivot, row.name)
                    if hit_pivot:
                        assert row.name != 'protect' and 0 < int.from_bytes(game.read(player_hp, 2), 'little') < hp_before, row.name
                    score = game.read(game.sym['gPolishedAiSwitchScore'], 1)[0]
                    results[row.name] = [incoming, score]
                    assert results[row.name] == expected[row.name], (row.name, results[row.name], expected[row.name])
                    name = row.name.removeprefix('inverse_').removeprefix('reverse_')
                    if name in required_on_entry and trainer[incoming]['moves'][0] == move_ids[required_on_entry[name]]:
                        sent_in.add(name)
                    break
                if hit_pivot and row.name == 'protect' and controller(game, 'HandleInputChooseAction'):
                    assert saw_block, (pivot, 'Protect messages', saw_pivot, block_text)
                    assert player == 0 and game.read(history, 8) == copied, (pivot, 'protected party slots or history')
                    assert int.from_bytes(game.read(player_hp, 2), 'little') == hp_before, row.name
                    protected = True
                    break
                game.press(A, 6)
            else:
                raise AssertionError((row.name, f'no trainer {pivot} replacement'))
        assert sent_in == required_on_entry.keys(), ('moves missing from selected reserves', required_on_entry.keys() - sent_in)
        if hit_pivot:
            assert protected
            return dict(choices=results, protected=protected)
    finally:
        game.close()
    return results


def replay_item_reserves(driver, elf, directory, output, context):
    pivot = ITEM_PIVOTS[context]
    # All three independently recorded item tables match the release's Teleport table.
    # Read the full table for per-move diagnostics and authenticate it against this item run.
    expected = json.loads(TELEPORT_REFERENCE.read_text())['choices']
    release = json.loads(ITEM_PIVOT_REFERENCE.read_text())['contexts'][context]
    assert choices_digest(expected) == release['choices_sha256'], context
    rows = [case for case, _ in teleport_cases()]
    rows.append(rows[0]._replace(name='control'))
    attacks, statuses = reserve_move_catalog()
    required = attacks | statuses
    sent_in, choices = set(), {}
    control_result = None
    game = Game(driver, elf, elf, output, directory)
    try:
        game.frames(160)
        game.press(START | SELECT | pivot.key)
        game.snapshot('item-reserve-selection')
        move_ids = reserve_move_ids(game)
        indexes = game.sym['gBattlerPartyIndexes']
        history = game.sym['gPolishedPlayerUsedMoves']
        item_id = game.u32(game.sym['gPivotLayout'] + 4 * (10 if pivot.item == 'EJECT_BUTTON' else 11))
        item_text = pivot.item.replace('_', ' ').title()
        for index, row in enumerate(rows, 1):
            control = row.name == 'control'
            no_drop = control and context == 'user_pack'
            moves = (*pivot.moves[:3], 'AGILITY') if no_drop else pivot.moves
            copied = struct.pack('<4H', *(move_ids[m] for m in moves))
            game.restore('item-reserve-selection')
            trainer = open_reserve_trial(game, index, row, move_ids, indexes, history, copied)
            assert trainer[0]['item'] == item_id and trainer[0]['moves'] == list(struct.unpack('<4H', copied)), row.name
            assert trainer[0]['pp'][:3] == [0, 0, 0] and trainer[0]['pp'][3] > 0, row.name
            select_next_move(game, 3 if no_drop else 0)
            saw_move = saw_item = saw_anchor = False
            for _ in range(600):
                message = battle_message(game)
                saw_move |= ('used Agility!' if no_drop else f'used {pivot.trigger}!') in message
                saw_anchor |= 'suction cups!' in message.lower()
                saw_item |= f'{item_text}!' in message
                player, incoming = struct.unpack('<2H', game.read(indexes, 4))
                if incoming:
                    assert not control and saw_move and saw_item and player == 0, (context, row.name, message)
                    assert game.read(history, 8) == copied, (context, row.name, 'move history')
                    lead = party(game, enemy=True, details=True)[0]
                    assert lead['item'] == 0 and lead['hp'] > 0, (context, row.name, lead)
                    assert (lead['hp'] < trainer[0]['hp']) == (context == 'button'), (context, row.name, 'damage')
                    score = game.read(game.sym['gPolishedAiSwitchScore'], 1)[0]
                    choices[row.name] = [incoming, score]
                    assert choices[row.name] == expected[row.name], (context, row.name, choices[row.name], expected[row.name])
                    name = row.name.removeprefix('inverse_')
                    if trainer[incoming]['moves'][0] == move_ids[required[name]]:
                        sent_in.add(name)
                    break
                if controller(game, 'HandleInputChooseAction'):
                    assert control and saw_move and player == 0 and game.read(history, 8) == copied, (context, row.name, 'no switch')
                    held = party(game, enemy=True)[0]['item']
                    if no_drop:
                        assert held == item_id and not saw_item and not saw_anchor, context
                        control_result = 'retained_without_drop'
                    else:
                        assert held == 0 and saw_item and saw_anchor, (context, 'Suction Cups')
                        control_result = 'consumed_and_blocked'
                    break
                game.press(A, 6)
            else:
                raise AssertionError((context, row.name, 'item turn did not finish'))
        assert sent_in == required.keys(), (context, 'moves missing from selected reserves', required.keys() - sent_in)
        assert control_result is not None
        return dict(choices=choices, control=control_result)
    finally:
        game.close()


def wait_for_action_menu(game, label):
    for _ in range(600):
        if controller(game, 'HandleInputChooseAction'):
            return
        game.press(A, 12)
    raise AssertionError((label, 'action menu'))


def switch_to_second_mon(game, history, party_cursor, previous, label):
    choose_cell(game, 'gActionSelectionCursor', 2)
    for _ in range(250):
        if task_active(game, 'Task_HandleChooseMonInput'):
            assert struct.unpack('<4H', game.read(history, 8)) == previous, label
            if game.read(party_cursor, 1)[0] == 1:
                game.press(A, 16)
                return
            game.press(RIGHT, 12)
        else:
            game.frames(8)
    raise AssertionError((label, 'player party selection'))


def replay_entry_packs(driver, elf, directory, output, context, *, trace=False):
    reference = json.loads((TRACE_PACK_REFERENCE if trace else ENTRY_PACK_REFERENCE).read_text())
    release = reference['contexts'][context]
    expected = reference['choices'][release['choices_sha256'] if trace else release['base_species']]
    assert choices_digest(expected) == release['choices_sha256'], context
    profile_name, scene = context.rsplit('_', 1)
    profile = TRACE_PACKS[profile_name] if trace else None
    manual = profile.timing == 'switch' if trace else profile_name == 'switch'
    identities = release_move_records()
    choices, sent_in = {}, set()
    observation = {}
    outcome = None
    game = Game(driver, elf, elf, output, directory)
    try:
        game.frames(160)
        if trace:
            game.press(START | SELECT | UP | LEFT)
            game.press((list(TRACE_PACKS).index(profile_name) + 1) | (RIGHT if scene == 'on' else 0))
        else:
            game.press(START | SELECT | ENTRY_PACK_KEYS[context])
        game.snapshot('entry-pack-selection')
        ids = reserve_move_ids(game)
        indexes, history = game.sym['gBattlerPartyIndexes'], game.sym['gPolishedPlayerUsedMoves']
        ready = game.sym['gEntryPackReady']
        pack = game.u32(game.sym['gPivotLayout'] + 11 * 4)
        party_cursor = game.sym['gPartyMenu'] + game.u32(game.sym['gPivotLayout'])
        if trace:
            mon = game.sym['gBattleMons']
            attack = mon + game.u32(game.sym['gPivotLayout'] + 4 * 4)
            ability_offset, trace_id, intimidate_id, neutral, speed_offset = struct.unpack('<5I', game.read(game.sym['gPivotLayout'] + 12 * 4, 20))
        backup = ids[profile.backup_move if trace else 'THUNDERBOLT']

        def check_player_after_send(key):
            assert int.from_bytes(game.read(indexes, 2), 'little') == int(manual), (context, key, 'player slot')
            if trace:
                assert int.from_bytes(game.read(mon + ability_offset, 2), 'little') == intimidate_id, (context, key, 'Trace')
                assert game.read(attack, 1)[0] - neutral == release['player_attack_delta'], (context, key, 'Attack')
                assert int.from_bytes(game.read(mon + speed_offset, 2), 'little') == release['player_speed'], (context, key, 'Speed')

        for index, name in ((1, 'ordinary'), (2, 'inverse'), (2 * len(identities) + 1, 'control')):
            control = index > 2 * len(identities)
            move = ids['TACKLE' if control else identities[0]['target_move'].removeprefix('MOVE_')]
            game.restore('entry-pack-selection')
            game.press((index & ~START) | (L_BUTTON if index & START else 0), 1)
            if manual:
                wait_for_action_menu(game, (context, name))
                assert game.read(indexes, 4) == bytes(4) and game.read(history, 8) == bytes(8), name
                assert party(game, enemy=True)[0]['item'] == pack, name
                select_next_move(game, 0)
                previous = (ids['SPLASH'], 0, 0, 0)
                wait_for_reveal(game, history, (0, 0, 0, 0), previous)
                finish_announced_turn(game, history, previous)
                switch_to_second_mon(game, history, party_cursor, previous, (context, name))
            saw_drop = saw_pack = saw_trace = False
            for _ in range(1000):
                msg = battle_message(game)
                lower = msg.lower()
                if trace:
                    saw_trace |= 'traced' in lower and 'intimidate' in lower
                if not trace or saw_trace:
                    saw_drop |= 'attack fell' in lower or ('cuts' in lower and 'attack' in lower)
                saw_pack |= 'Eject Pack!' in msg
                player, incoming = struct.unpack('<2H', game.read(indexes, 4))
                if game.u32(ready) or controller(game, 'HandleInputChooseAction'):
                    assert player == int(manual) and incoming == 0 and game.read(history, 8) == bytes(8), (context, name, player, msg)
                    mons = party(game, enemy=True, details=True)
                    assert mons[0]['hp'] > 0 and mons[1]['hp'] == 0, name
                    assert mons[2]['moves'][0] == move and mons[3]['moves'][0] == backup, name
                    if trace:
                        copied = not control or manual
                        active = int.from_bytes(game.read(mon + ability_offset, 2), 'little')
                        assert saw_trace == copied and active == (intimidate_id if copied else trace_id), (context, name, 'Trace', active, msg)
                        speed = int.from_bytes(game.read(mon + speed_offset, 2), 'little')
                        assert speed == release['player_speed'], (context, name, 'speed', speed)
                        delta = game.read(attack, 1)[0] - neutral
                        assert delta == (release['player_attack_delta'] if copied else 0), (context, name, 'ability order', delta)
                    if control:
                        assert not game.u32(ready) and not saw_pack and mons[0]['item'] == pack, (context, msg)
                        assert saw_drop == manual and bool(mons[2]['hp']) != manual, (context, 'control', saw_drop)
                        if manual:
                            outcome = 'retained_without_reserve'
                        else:
                            outcome = 'retained_against_trace' if trace else 'retained_with_inner_focus'
                    else:
                        assert game.u32(ready) and saw_drop and saw_pack and mons[0]['item'] == 0, (context, name, saw_drop, saw_pack)
                        if trace:
                            observation = dict(player_attack_delta=delta, player_speed=speed)
                        chart, sent = replay_entry_pack_chart(game, context, index == 2, identities, ids, expected,
                                                              holder_slot=0, backup=backup, known=bytes(8),
                                                              after_send=check_player_after_send)
                        choices.update(chart)
                        sent_in.update(sent)
                    break
                game.press(A, 7)
            else:
                raise AssertionError((context, name, 'no Eject Pack decision', battle_message(game)))
        assert sent_in == {row['source_move'] for row in identities}, (context, 'moves missing from sent reserves')
        assert outcome == release['control'], context
        print(f'Passed {context} with {len(choices)} reserve choices and the Pack control.', flush=True)
        return dict(choices=choices, control=outcome, **observation)
    finally:
        game.close()
