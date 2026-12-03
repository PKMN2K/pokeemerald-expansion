#!/usr/bin/env python3
"""Record Eject Pack reserve choices at the pinned release's live entry checkpoint."""
import argparse
from contextlib import contextmanager
import hashlib
import io
import json
from pathlib import Path
import re

from pyboy import PyBoy

from build_pokemon_learnsets import PIN
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from record_trainer_replacements import source_tables
from trainer_pivot_cases import ENTRY_PACK_REFERENCE, choices_digest, release_move_records


def record(rom_path, sym_path):
    rom, symbols = rom_path.read_bytes(), sym_path.read_bytes()
    if hashlib.sha256(rom).hexdigest() != ROM_DIGEST or hashlib.sha256(symbols).hexdigest() != SYM_DIGEST:
        raise ValueError('Expected the Polished Crystal v3.2.3 ROM and symbols.')
    labels = {name: (int(bank, 16), int(addr, 16)) for bank, addr, name in
              re.findall(r'^([\da-f]+):([\da-f]+) (\S+)$', symbols.decode(), re.M | re.I)}
    moves, species, types, abilities, items = source_tables()
    identities = release_move_records()
    emu = PyBoy(io.BytesIO(rom), window='null', sound_emulated=False)
    emu.set_emulation_speed(0)
    mem = emu.memory

    def put(label, *values):
        addr = labels[label][1]
        mem[addr:addr + len(values)] = list(values)

    def read(label, size=1):
        addr = labels[label][1]
        return list(mem[addr:addr + size])

    def mon(prefix, name, hp, move='SPLASH', item=0):
        number = species[name]['source_table_index']
        put(prefix + 'Species', number & 255)
        put(prefix + 'Form', 1 | (0x20 if number > 255 else 0))
        put(prefix + 'Ability', 0x20)  # First source ability slot.
        put(prefix + 'Item', item)
        put(prefix + 'Moves', moves[move], 0, 0, 0)
        put(prefix + 'PP', 10, 0, 0, 0)
        put(prefix + 'Level', 50)
        put(prefix + 'HP', 0, hp)
        put(prefix + 'MaxHP', 0, 150)
        for stat in ('Attack', 'Defense', 'Speed', 'SpAtk', 'SpDef'):
            put(prefix + stat, 0, 120 if name == 'GYARADOS' else 80)
        put(prefix + 'Nickname', 0x80, 0x50)  # A@

    @contextmanager
    def breakpoint(label):
        # Park the CPU before this instruction. Retain the real stack, bank and
        # interrupts, and restore the instruction before resuming the cartridge.
        bank, addr = labels[label]
        original = list(mem[bank, addr:addr + 2])
        mem[bank, addr:addr + 2] = [0x18, 0xfe]  # jr -2
        try:
            yield
        finally:
            mem[bank, addr:addr + 2] = original

    def run_to(label, limit, *, advance_text=False):
        bank, addr = labels[label]
        for frame in range(limit):
            if advance_text and frame % 8 == 0:
                emu.button('a', delay=2)
            emu.tick(1, False)
            if emu.register_file.PC == addr and read('hROMBank') == [bank]:
                return
        raise RuntimeError(f'Cartridge did not reach {label} in {limit} frames')

    def start(routine):
        bank, addr = labels[routine]
        mem[0x2000] = bank
        put('hROMBank', bank)
        emu.register_file.PC = addr

    def entry(manual, scenes, inverse, control):
        # Capture one real battle per situation. No graphics or gameplay routine
        # is skipped: an enabled stat animation redraws both HUDs and reloads
        # the enemy's base data before the trainer scores its reserves.
        boot.seek(0)
        emu.load_state(boot)
        mem[0xff70] = 1
        mem[0xd000:0xe000] = bytes(0x1000)
        put('wInitialOptions', 0x82)
        put('wOptions1', (0x80 if scenes else 0) | 3)
        put('wBattleMode', 2)
        put('wBattleType', 10 if inverse else 0)
        put('wOtherTrainerClass', 0x7a if inverse else 0x20)  # Inver / Youngster Joey
        put('wOtherTrainerID', 1)
        put('wPlayerName', 0x80, 0x50)
        put('wPartyCount', 2 if manual else 1)
        put('wOTPartyCount', 4)
        if manual:
            mon('wPartyMon1', 'PSYDUCK', 150)
        mon('wPartyMon2' if manual else 'wPartyMon1', 'GYARADOS', 150)
        lead = 'ZUBAT' if control and not manual else 'GEODUDE'
        mon('wOTPartyMon1', lead, 150, item=items['EJECT_PACK'])
        mon('wOTPartyMon2', 'RATTATA', 0)
        reserve_hp = 0 if manual and control else 150
        mon('wOTPartyMon3', 'RATTATA', reserve_hp, 'TACKLE')
        mon('wOTPartyMon4', 'POLIWAG', reserve_hp, 'THUNDERBOLT')
        # DoBattle and DeferredSwitch are in the same bank as BattleTurn.
        # Return there after an ordinary switch when no trainer Pack fires.
        sp = labels['wStackTop'][1] - 2
        turn = labels['BattleTurn'][1]
        mem[sp:sp + 2] = [turn & 255, turn >> 8]
        emu.register_file.SP = sp
        start('DoBattle')
        if manual:
            with breakpoint('BattleTurn'):
                run_to('BattleTurn', 2000, advance_text=True)
            assert read('wEnemyMonItem') == [items['EJECT_PACK']]
            put('wPlayerUsedMoves', moves['SPLASH'], 0, 0, 0)
            put('hBattleTurn', 0)
            put('wPlayerSwitchTarget', 2)  # The player selected the second party slot.
            put('wDeferredSwitch', 0x13)  # DEFERRED | EXPLICIT | PURSUIT
            start('DeferredSwitch')
        stop = 'BattleTurn' if control else 'GetSwitchScores'
        with breakpoint(stop):
            run_to(stop, 2200, advance_text=True)
        assert read('wCurBattleMon') == [int(manual)] and read('wCurOTMon') == [0]
        assert read('wBattleMonSpecies') == [species['GYARADOS']['source_table_index']]
        assert read('wPlayerAbility') == [abilities.index('INTIMIDATE')]
        assert read('wPlayerUsedMoves', 4) == [0] * 4
        stage = read('wEnemyStatLevels')[0]
        held = read('wOTPartyMon1Item')
        if control:
            assert held == read('wEnemyMonItem') == [items['EJECT_PACK']]
            assert stage == (6 if manual else 7)
            return 'retained_without_reserve' if manual else 'retained_with_inner_focus'
        assert read('wDeferredSwitch') == [0x45] and read('hBattleTurn') == [1]
        assert held == read('wEnemyMonItem') == [0] and stage == 6
        base = lead if scenes else 'GYARADOS'
        assert read('wBaseType', 2) == [types[t.removeprefix('TYPE_')] for t in species[base]['types']]
        checkpoint = io.BytesIO()
        emu.save_state(checkpoint)
        choices = {}
        # The selector neither reads move PP nor redraws either HUD. Fork its
        # exact entry state for each reserve move on this battle’s type chart.
        with breakpoint('SendInUserPkmn'):
            for row in identities:
                checkpoint.seek(0)
                emu.load_state(checkpoint)
                put('wOTPartyMon3Moves', row['source_id'])
                run_to('SendInUserPkmn', 60)
                slot = read('wEnemySwitchTarget')[0] - 1
                assert slot in (2, 3), (row['source_move'], slot)
                choices[('inverse_' if inverse else '') + row['source_move']] = [slot, read('wEnemyAISwitchScore')[0]]
        return base, choices

    boot = io.BytesIO()
    tables, contexts = {}, {}
    try:
        emu.tick(220, False)  # Initialize LCD, interrupt handlers and joypad before entering battle.
        emu.save_state(boot)
        for manual in (False, True):
            for scenes in (False, True):
                name = ('switch' if manual else 'opening') + ('_on' if scenes else '_off')
                base, choices = entry(manual, scenes, False, False)
                inverse_base, inverse_choices = entry(manual, scenes, True, False)
                assert inverse_base == base
                choices.update(inverse_choices)
                if base in tables and choices != tables[base]:
                    raise ValueError(f'Opening and manual switch differ with scenes {scenes}')
                tables[base] = choices
                contexts[name] = dict(base_species=base, choices_sha256=choices_digest(choices),
                                      control=entry(manual, scenes, False, True))
    finally:
        emu.stop(save=False)
    return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST,
                routine='GetSwitchScores', deferred_switch=0x45, contexts=contexts, choices=tables)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rom', type=Path)
    parser.add_argument('symbols', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    observed = record(args.rom, args.symbols)
    if args.write:
        formatted = re.sub(r'\[\s+(\d+),\s+(\d+)\s+\]', r'[\1, \2]', json.dumps(observed, indent=2))
        ENTRY_PACK_REFERENCE.write_text(formatted + '\n')
    elif observed != json.loads(ENTRY_PACK_REFERENCE.read_text()):
        raise ValueError('Release entry observations differ from the recorded fixture.')
    print('Verified 2040 reserve choices and four Eject Pack controls in Polished Crystal v3.2.3.')
