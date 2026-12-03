#!/usr/bin/env python3
"""Record knockout and move-induced trainer reserve choices in the v3.2.3 ROM."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re

from pyboy import PyBoy

from build_battle_suite import authenticated_sources
from build_pokemon_base_data import MANIFEST as BASE_DATA
from build_pokemon_learnsets import MOVE_IDENTITIES, PIN, ROOT
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from trainer_pivot_cases import (HIT_PIVOTS, HIT_PIVOT_REFERENCE, ITEM_PIVOTS, ITEM_PIVOT_REFERENCE,
                                 RESERVE_REFERENCE, TELEPORT_REFERENCE,
                                 choices_digest, hit_pivot_cases, reserve_cases, teleport_cases)
from trainer_replacement_cases import cases

FIXTURE = ROOT / 'tools/polished_port/fixtures/battle_logic/trainer_replacements.json'


def source_tables():
    battle = authenticated_sources()
    abilities = re.findall(r'^\s*const (\w+)\b', battle['constants/ability_constants.asm']['text'], re.M)

    def hex_ids(path):
        return {name: int(number, 16) for name, number in
                re.findall(r'^\s*const (\w+)\s+; ([0-9a-f]+)\b', battle[path]['text'], re.M | re.I)}

    types = hex_ids('constants/type_constants.asm')
    items = hex_ids('constants/item_constants.asm')
    items['NONE'] = items['NO_ITEM']
    items['SAFETY_GOGGLES'] = items['SAFE_GOGGLES']
    moves = {row['target_move'].removeprefix('MOVE_'): row['source_id']
             for row in json.loads(MOVE_IDENTITIES.read_text())['records']}
    species = {row['source_species']: row for row in json.loads(BASE_DATA.read_text())['records']
               if row['source_form'] == 'PLAIN_FORM'}
    return moves, species, types, abilities, items


# The trainer holds the item in all three cases. The release distinguishes an
# opponent's Pack activation from a Pack activated by its holder's own move.
ITEM_SWITCH_ROUTINES = {
    'button': ('EndMoveDamageChecks.EndMoveOpponentItems', 0x45),
    'target_pack': ('CheckWhiteHerbEjectPack', 0x45),
    'user_pack': ('CheckWhiteHerbEjectPack', 0x21),
}


def record(rom_path, sym_path, *, baton_pass=False, teleport=False, hit_pivot=None, item_pivot=None):
    rom, symbols = rom_path.read_bytes(), sym_path.read_bytes()
    if hashlib.sha256(rom).hexdigest() != ROM_DIGEST or hashlib.sha256(symbols).hexdigest() != SYM_DIGEST:
        raise ValueError('The ROM and symbols must match the pinned v3.2.3 release.')
    if sum((baton_pass, teleport, hit_pivot is not None, item_pivot is not None)) > 1:
        raise ValueError('Select one pivot per recording.')
    if item_pivot:
        item = ITEM_PIVOTS[item_pivot]
        trials = ((case, item.moves) for case, _ in teleport_cases())
        pivot, routine = item_pivot, 'GetUserSwitchTarget'
    elif hit_pivot:
        assert hit_pivot in HIT_PIVOTS
        pivot, routine, trials = hit_pivot, 'GetUserSwitchTarget', hit_pivot_cases()
    elif teleport:
        pivot, routine, trials = 'TELEPORT', 'GetUserSwitchTarget', teleport_cases()
    elif baton_pass:
        pivot, routine, trials = 'BATON_PASS', 'GetEnemySwitchTarget', reserve_cases()
    else:
        pivot, routine, trials = None, 'GetSwitchScores', ((row, ()) for row in cases())
    labels = {name: (int(bank, 16), int(address, 16)) for bank, address, name in
              re.findall(r'^([0-9a-f]+):([0-9a-f]+) (\S+)$', symbols.decode(), re.M | re.I)}
    moves, species, types, abilities, items = source_tables()
    emu = PyBoy(io.BytesIO(rom), window='null', sound_emulated=False)
    memory = emu.memory

    def put(label, *values):
        address = labels[label][1]
        memory[address:address + len(values)] = list(values)

    def mon_types(name):
        return [types[t.removeprefix('TYPE_')] for t in species[name]['types']]

    def call(routine, case_name):
        bank, entry = labels[routine]
        memory[0x2000] = bank  # Select MBC3 ROM bank.
        put('hROMBank', bank)
        # Return to a two-byte loop in WRAM, without changing cartridge code.
        memory[0xc080:0xc082] = [0x18, 0xfe]
        memory[0xc0f0:0xc0f2] = [0x80, 0xc0]
        emu.register_file.SP = 0xc0f0
        emu.register_file.PC = entry
        for _ in range(60):
            emu.tick(1, False)
            if emu.register_file.PC == 0xc080:
                return
        raise RuntimeError(f'{routine} did not return for {case_name}')

    def activate_trainer_item(context, case_name):
        trigger, flags = ITEM_SWITCH_ROUTINES[context]
        put('wBattleMonHP', 0, 150)
        put('wEnemyMonHP', 0, 150)
        put('wBattleMonSpeed', 0, 120)
        put('wEnemyMonSpeed', 0, 80)
        put('wEnemyMonItem', items[item.item])
        put('wOTPartyMon1Item', items[item.item])
        user = int(context == 'user_pack')
        put('hBattleTurn', user)
        if context != 'button':
            # The stat-item pass receives the original move user in B.
            put('wPlayerStatLevels', *([7] * 7))
            put('wEnemyStatLevels', 7, 6, 7, 7, 7, 7, 7)
            emu.register_file.B = user
        call(trigger, case_name)
        assert memory[labels['wDeferredSwitch'][1]] == flags, (context, case_name, 'reservation')

        # ForceDeferredSwitch consumes the trainer's item and then selects for its side.
        put('hBattleTurn', 1)
        call('ConsumeUserItem', case_name)
        assert memory[labels['wEnemyMonItem'][1]] == memory[labels['wOTPartyMon1Item'][1]] == 0
        put('wCurEnemyMove', 0)

    def pivot_choice(name, base):
        put('wBaseType', *mon_types(base))
        # GetUserSwitchTarget reuses a prior choice unless the pending slot is empty.
        put('wEnemySwitchTarget', 0)
        put('wEnemyAISwitchScore', 0)
        call(routine, name)
        return [memory[labels['wEnemySwitchTarget'][1]] - 1, memory[labels['wEnemyAISwitchScore'][1]]]

    results = {}
    struggle_only = {}
    try:
        memory[0xff50] = 1  # Unmap the boot ROM.
        initial = io.BytesIO()
        emu.save_state(initial)
        for case, copied in trials:
            initial.seek(0)
            emu.load_state(initial)
            memory[0xffff] = 0  # Disable interrupts during the call.
            memory[0xff70] = 1  # The party and base data are in WRAM bank 1.
            memory[0xc000:0xe000] = bytes(0x2000)
            put('wInitialOptions', 0x82)  # Abilities and the physical/special split.
            put('wBattleType', 10 if case.inverse else 0)  # BATTLETYPE_INVERSE / NORMAL
            put('wOTPartyCount', 4)
            put('wCurOTMon', 0)
            player = species[case.player_species]
            put('wBattleMonSpecies', player['source_table_index'] & 255)
            put('wBattleMonForm', 1 | (0x20 if player['source_table_index'] > 255 else 0))
            put('wPlayerAbility', abilities.index(player['abilities'][case.player_ability_slot].removeprefix('ABILITY_')))
            put('wBattleMonItem', items[case.player_item])
            put('wBattleMonType', *mon_types(case.player_species))
            lead = case.player_species if pivot else 'MAGIKARP'
            lead_ability_slot = case.player_ability_slot if pivot else 0
            if hit_pivot:
                lead, lead_ability_slot = 'SMEARGLE', 0
            lead_id = species[lead]['source_table_index']
            put('wEnemyMonSpecies', lead_id & 255)
            put('wEnemyMonForm', 1 | (0x20 if lead_id > 255 else 0))
            put('wEnemyMonType', *mon_types(lead))
            if hit_pivot:
                lead_moves = (hit_pivot,)
                put('hBattleTurn', 1)
                put('wBattleMode', 2)
                put('wEnemyMonMoves', moves[hit_pivot])
                put('wBattleMonMoves', *(moves[m] for m in copied))
                for move in copied:
                    emu.register_file.A = moves[move]
                    call('UpdateUsedMoves', case.name)
                history = labels['wPlayerUsedMoves'][1]
                assert list(memory[history:history + 4]) == [moves[m] for m in copied]
                put('wCurPlayerMove', moves[copied[-1]])
                put('wCurEnemyMove', moves[hit_pivot])
            elif pivot:
                # Transform copies all four slots into the AI's reveal list, including status moves.
                lead_moves = copied
                put('wPlayerUsedMoves', *(moves[move] for move in lead_moves))
                put('wCurPlayerMove', moves[copied[0]] if item_pivot else moves['SPLASH'])
                put('wCurEnemyMove', moves[copied[-1] if item_pivot else pivot])
                put('hBattleTurn', 1)
                if teleport or item_pivot:
                    put('wBattleMode', 2)  # Trainer battle.
                    if teleport:
                        put('wDeferredSwitch', 1)  # Teleport sets only SWITCH_DEFERRED.
                    put('wEnemyMonMoves', *(moves[m] for m in copied))
                    put('wBattleMonMoves', *(moves[m] for m in copied))
            else:
                lead_moves = ('SPLASH',)
                # EXP leaves the final recipient's base types. An EV-only award
                # leaves the defeated Magikarp's types instead.
                reward_species = {50: 'TANGELA', 100: 'MAGIKARP'}.get(case.share_level, case.player_species)
                put('wBaseType', *mon_types(reward_species))
                player_moves = (case.player_move, case.hidden_move, *case.player_extra_moves)
                for slot in (*case.lead_in_slots, 0):
                    emu.register_file.A = moves[player_moves[slot]]
                    call('UpdateUsedMoves', case.name)
                put('wCurPlayerMove', moves[case.player_move])
                put('wCurEnemyMove', moves['SPLASH'])
            party = [(lead, 150 if pivot else 0, lead_moves, lead_ability_slot), ('RATTATA', 0, ('VINE_WHIP',), 0),
                     ('RATTATA', 150, (case.first, *case.first_extra_moves), 0),
                     (case.second_species, 150, (case.second,), case.second_ability_slot)]
            for slot, (name, hp, attacks, ability_slot) in enumerate(party, 1):
                label = f'wOTPartyMon{slot}'
                number = species[name]['source_table_index']
                put(label + 'Species', number & 255)
                put(label + 'Form', 1 | (0x20 if number > 255 else 0))
                put(label + 'HP', 0, hp)  # Big endian.
                # Source personality bits 5–6 store first, second and hidden as 1, 2 and 3.
                put(label + 'Ability', (ability_slot + 1) << 5)
                put(label + 'Moves', *(moves[m] for m in attacks))
                pp = [0 if move == 'NONE' else 10 for move in attacks]
                if pivot and slot == 1:
                    pp[:-1] = [0] * (len(pp) - 1)  # Only the pivot is usable on the lead.
                if slot == 3 and attacks[3] != 'NONE':
                    pp[3] = case.fourth_pp  # The controlled fourth slot belongs to the first living reserve.
                put(label + 'PP', *pp)

            if pivot:
                if item_pivot:
                    activate_trainer_item(item_pivot, case.name)
                elif hit_pivot:
                    call('BattleCommand_switchout', case.name)
                    assert memory[labels['wDeferredSwitch'][1]] == 0x11, (case.name, 'deferred switch with Pursuit')
                    # ForceDeferredSwitch clears the outgoing move before requesting a reserve.
                    put('wCurEnemyMove', 0)
                bases = ('PSYDUCK', 'TANGELA', 'GENGAR')
                for base in bases:
                    pair = pivot_choice(case.name, base)
                    if case.name in results and results[case.name] != pair:
                        raise ValueError((case.name, base, pair, results[case.name]))
                    results[case.name] = pair
                if case.name == 'struggle_plain':
                    # Remove Hidden Power from the reveal to measure the Grass-buffer boundary.
                    put('wPlayerUsedMoves', *(moves[m] for m in ('SPLASH', 'STRUGGLE', 'LEER', 'BATON_PASS')))
                    struggle_only = {base: pivot_choice(case.name, base) for base in bases}
            else:
                call('GetSwitchScores', case.name)
                results[case.name] = [memory[labels[name][1]] for name in ('wEnemySwitchMonParam', 'wEnemyAISwitchScore')]
    finally:
        emu.stop(save=False)
    observed = dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST,
                    routine=routine, choices=results)
    if baton_pass:
        observed['struggle_only_by_base'] = struggle_only
    if teleport:
        observed['pivot_move'] = pivot
    return observed


def record_hit_pivots(rom, symbols):
    choices = {move: record(rom, symbols, hit_pivot=move)['choices'] for move in HIT_PIVOTS}
    return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST,
                switch_command='BattleCommand_switchout', deferred_switch=0x11, routine='GetUserSwitchTarget', choices=choices)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rom', type=Path)
    parser.add_argument('symbols', type=Path)
    parser.add_argument('--write', action='store_true', help='Update the checked-in release observations.')
    pivots = parser.add_mutually_exclusive_group()
    pivots.add_argument('--baton-pass', dest='pivot', action='store_const', const='BATON_PASS',
                        help='Record living Baton Pass choices after Imposter.')
    pivots.add_argument('--teleport', dest='pivot', action='store_const', const='TELEPORT',
                        help='Record trainer Teleport choices through the deferred switch selector.')
    pivots.add_argument('--item-pivots', dest='pivot', action='store_const', const='ITEM',
                        help='Record trainer Eject Button and Eject Pack replacements in all three move contexts.')
    pivots.add_argument('--hit-pivots', dest='pivot', action='store_const', const='HIT',
                        help='Record U-turn and Volt Switch through the release switch command and selector.')
    args = parser.parse_args()
    if args.pivot == 'ITEM':
        fixture = ITEM_PIVOT_REFERENCE
        contexts = {}
        count = 0
        for context, (trigger, flags) in ITEM_SWITCH_ROUTINES.items():
            rows = record(args.rom, args.symbols, item_pivot=context)['choices']
            contexts[context] = dict(trigger=trigger, deferred_switch=flags, choices_sha256=choices_digest(rows))
            count += len(rows)
        observed = dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST,
                        routine='GetUserSwitchTarget', contexts=contexts)
    elif args.pivot == 'HIT':
        fixture = HIT_PIVOT_REFERENCE
        observed = record_hit_pivots(args.rom, args.symbols)
        count = sum(len(rows) for rows in observed['choices'].values())
    else:
        fixture = {None: FIXTURE, 'BATON_PASS': RESERVE_REFERENCE, 'TELEPORT': TELEPORT_REFERENCE}[args.pivot]
        observed = record(args.rom, args.symbols, baton_pass=args.pivot == 'BATON_PASS', teleport=args.pivot == 'TELEPORT')
        count = len(observed['choices'])
    if args.write:
        # One [party slot, score] pair per line keeps successive recordings easy to review.
        formatted = re.sub(r'\[\s+(\d+),\s+(\d+)\s+\]', r'[\1, \2]', json.dumps(observed, indent=2))
        fixture.write_text(formatted + '\n')
    elif observed != json.loads(fixture.read_text()):
        raise ValueError('Release results differ from the recorded fixture.')
    print(f'Verified {count} replacement cases against Polished Crystal v3.2.3.')
