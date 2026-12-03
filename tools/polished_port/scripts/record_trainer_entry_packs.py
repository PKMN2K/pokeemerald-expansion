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
from trainer_pivot_cases import ENTRY_PACK_REFERENCE, TRACE_PACK_REFERENCE, TRACE_PACKS, choices_digest, release_move_records
from trainer_hazard_pack_cases import HAZARD_PACKS, HAZARD_CONTROLS, HAZARD_PACK_REFERENCE
import trainer_skill_swap_pack_cases as skill_swap


def record(rom_path, sym_path, *, hazards=False, traces=False, swaps=False):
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

    def lay_hazards(hazard):
        # Both commands return in the same bank. Run their animations and text,
        # and verify the actual field counters after every successful use.
        put('hBattleTurn', 1)
        for move, count, increment in [('SPIKES', hazard.spikes, 0x10), ('TOXIC_SPIKES', hazard.toxic, 0x40)]:
            for _ in range(count):
                routine = 'BattleCommand_' + move.lower().replace('_', '')
                bank, sentinel = labels['FailSpikes']
                assert labels[routine][0] == bank
                sp = emu.register_file.SP - 2
                mem[sp:sp + 2] = [sentinel & 255, sentinel >> 8]
                emu.register_file.SP = sp
                put('wCurEnemyMove', moves[move])
                put('wEnemyMoveStruct', moves[move])
                before = read('wPlayerHazards')[0]
                with breakpoint('FailSpikes'):
                    start(routine)
                    run_to('FailSpikes', 1800, advance_text=True)
                assert read('wPlayerHazards') == [before + increment] and emu.register_file.SP == sp + 2

    def reset_battle(scenes, inverse):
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

    def begin_battle():
        # DoBattle and DeferredSwitch are in the same bank as BattleTurn.
        # Return there after an ordinary switch when no trainer Pack fires.
        sp = labels['wStackTop'][1] - 2
        turn = labels['BattleTurn'][1]
        mem[sp:sp + 2] = [turn & 255, turn >> 8]
        emu.register_file.SP = sp
        start('DoBattle')

    def read_choices(inverse, rows):
        checkpoint = io.BytesIO()
        emu.save_state(checkpoint)
        choices = {}
        # The selector neither reads move PP nor redraws either HUD. Fork its
        # exact entry state for each reserve move on this battle’s type chart.
        with breakpoint('SendInUserPkmn'):
            for row in rows:
                checkpoint.seek(0)
                emu.load_state(checkpoint)
                put('wOTPartyMon3Moves', row['source_id'])
                run_to('SendInUserPkmn', 60)
                slot = read('wEnemySwitchTarget')[0] - 1
                assert slot in (2, 3), (row['source_move'], slot)
                choices[('inverse_' if inverse else '') + row['source_move']] = [slot, read('wEnemyAISwitchScore')[0]]
        return choices

    def entry(manual, scenes, inverse, control, hazard=None, trace=None):
        # Capture one real battle per situation. No graphics or gameplay routine
        # is skipped: an enabled stat animation redraws both HUDs and reloads
        # the enemy's base data before the trainer scores its reserves.
        reset_battle(scenes, inverse)
        put('wPartyCount', 2 if manual else 1)
        put('wOTPartyCount', 4)
        if manual:
            mon('wPartyMon1', 'DUGTRIO' if hazard or trace else 'PSYDUCK', 150)
            if hazard or trace:
                put('wPartyMon1Ability', 0x40)  # Arena Trap until the manual switch.
        player = trace.species if trace else hazard.species if hazard else 'GYARADOS'
        mon('wPartyMon2' if manual else 'wPartyMon1', player, 150, item=items[hazard.item] if hazard else 0)
        if player == 'QWILFISH':
            put('wPartyMon2Ability', 0x60)  # Intimidate is its hidden ability.
        lead = 'ZUBAT' if control and not manual else 'GEODUDE'
        if trace:
            assert species[player]['abilities'][trace.ability_slot] == 'ABILITY_TRACE'
            put(('wPartyMon2' if manual else 'wPartyMon1') + 'Ability', 0x20 * (trace.ability_slot + 1))
            lead = 'PORYGON' if control and not manual else 'ARBOK'
        mon('wOTPartyMon1', lead, 150, item=items['EJECT_PACK'])
        if trace:
            put('wOTPartyMon1Speed', 0, 1 if trace.timing == 'first' else 240)
        mon('wOTPartyMon2', 'RATTATA', 0)
        reserve_hp = 0 if manual and control else 150
        mon('wOTPartyMon3', 'RATTATA', reserve_hp, 'TACKLE')
        mon('wOTPartyMon4', 'POLIWAG', reserve_hp, trace.backup_move if trace else 'THUNDERBOLT')
        begin_battle()
        if manual:
            with breakpoint('BattleTurn'):
                run_to('BattleTurn', 2000, advance_text=True)
            assert read('wEnemyMonItem') == [items['EJECT_PACK']]
            if hazard:
                lay_hazards(hazard)
                # DoBattle has recalculated party stats. Match the controlled
                # 150 max HP of the GBA entrant before either engine sends it in.
                put('wPartyMon2MaxHP', 0, 150)
                put('wPartyMon2HP', 0, 1 if hazard.entrant == 'faints' else 150)
                put('wPartyMon2Status', 8 if hazard.entrant == 'poisoned' else 0)
            put('wPlayerUsedMoves', moves['SPLASH'], 0, 0, 0)
            put('hBattleTurn', 0)
            put('wPlayerSwitchTarget', 2)  # The player selected the second party slot.
            put('wDeferredSwitch', 0x13)  # DEFERRED | EXPLICIT | PURSUIT
            start('DeferredSwitch')
        copy_blocked = trace and control and not manual
        if trace:
            with breakpoint('TraceAbility'):
                run_to('TraceAbility', 2200, advance_text=True)
            assert read('wPlayerAbility') == [abilities.index('TRACE')]
            assert read('wEnemyAbility') == [abilities.index('TRACE' if copy_blocked else 'INTIMIDATE')]
            assert copy_blocked or read('hBattleTurn') == [0]
        faint = hazard and hazard.entrant == 'faints'
        stop = 'BattleTurn' if control or faint else 'GetSwitchScores'
        with breakpoint(stop):
            run_to(stop, 2200, advance_text=True)
        assert read('wCurBattleMon') == [int(manual)] and read('wCurOTMon') == [0]
        assert read('wBattleMonSpecies') == [species[player]['source_table_index']]
        active_ability = 'TRACE' if copy_blocked else 'INTIMIDATE'
        assert read('wPlayerAbility') == [abilities.index(active_ability)]
        if trace:
            # The faster trainer has already lowered the player's Attack when
            # Trace runs. On a manual switch that drop belonged to the old lead.
            delta = -int(trace.timing == 'second' and not copy_blocked)
            assert read('wPlayerStatLevels') == [7 + delta], (trace, scenes, control, delta, read('wPlayerStatLevels'))
        assert read('wPlayerUsedMoves', 4) == [0] * 4
        stage = read('wEnemyStatLevels')[0]
        held = read('wOTPartyMon1Item')
        if hazard:
            field = read('wPlayerHazards')[0]
            state = dict(hp=int.from_bytes(bytes(read('wBattleMonHP', 2)), 'big'),
                         status={0: 'healthy', 8: 'poison', 136: 'toxic'}.get(read('wBattleMonStatus')[0]),
                         spikes=(field >> 4) & 3, toxic_spikes=(field >> 6) & 3)
            assert state['status'] is not None, (hazard, read('wBattleMonStatus'))
            if faint:
                assert state['hp'] == 0 and stage == 7 and held == [items['EJECT_PACK']]
                # The second layer can still poison at zero HP. Observe the
                # cartridge again after ResolveFaints, at the forced party menu.
                state['status_before_faint_cleanup'] = state['status']
                assert read('wWhichMonFaintedFirst') == [1]
                with breakpoint('ForcePickSwitchMonInBattle'):
                    start('HandleBetweenTurnEffects')
                    run_to('ForcePickSwitchMonInBattle', 2200, advance_text=True)
                assert read('wBattleMonStatus') == read('wPartyMon2Status') == [0]
                assert read('wOTPartyMon1Item') == held and read('wCurOTMon') == [0]
                return {**state, 'status': 'healthy', 'pack': 'retained', 'choice': None}, {}
        if control:
            assert held == read('wEnemyMonItem') == [items['EJECT_PACK']]
            assert stage == (6 if manual else 7)
            if trace and not manual:
                return 'retained_against_trace'
            return 'retained_without_reserve' if manual else 'retained_with_inner_focus'
        assert read('wDeferredSwitch') == [0x45] and read('hBattleTurn') == [1]
        assert held == read('wEnemyMonItem') == [0] and stage == 6
        base, = [name for name in (lead, player) if read('wBaseType', 2) ==
                 [types[t.removeprefix('TYPE_')] for t in species[name]['types']]]
        if not hazard:
            assert base == (lead if scenes else player)
        rows = identities if not hazard or hazard in HAZARD_PACKS.values() else [r for r in identities if r['source_move'] == 'THUNDERPUNCH']
        choices = read_choices(inverse, rows)
        if hazard:
            return dict(**state, pack='consumed', base_species=base), choices
        if trace:
            return dict(base_species=base, player_attack_delta=read('wPlayerStatLevels')[0] - 7,
                        player_speed=int.from_bytes(bytes(read('wBattleMonSpeed', 2)), 'big')), choices
        return base, choices

    def swap_battle(context, scenes, inverse=False, control=None):
        trainer_uses = context.startswith('trainer_')
        player_first = context in ('player_first', 'trainer_second')
        resisted = control == 'inner_focus'
        passive = 'INNER_FOCUS' if resisted else 'INSOMNIA'
        reset_battle(scenes, inverse)
        put('wPartyCount', 1)
        put('wOTPartyCount', 4)
        mon('wPartyMon1', 'HYPNO', 150, 'SEISMIC_TOSS' if trainer_uses else 'SKILL_SWAP')
        put('wPartyMon1Ability', 0x60 if resisted else 0x20)
        mon('wOTPartyMon1', 'STANTLER', 150, 'SKILL_SWAP' if trainer_uses else 'TACKLE', items['EJECT_PACK'])
        put('wOTPartyMon1Speed', 0, 1 if player_first else 240)
        mon('wOTPartyMon2', 'RATTATA', 0)
        hp = 0 if control == 'no_reserve' else 150
        mon('wOTPartyMon3', 'RATTATA', hp, 'TACKLE')
        mon('wOTPartyMon4', 'POLIWAG', hp, 'BITE')
        begin_battle()

        def stop_at(label):
            with breakpoint(label):
                run_to(label, 3400, advance_text=True)

        # Press A through the real opening, Fight menu and first move. The
        # original AI chooses its move before the player selects theirs.
        stop_at('BattleCommand_skillswap')
        assert read('hBattleTurn') == [int(trainer_uses)] and read('wTotalBattleTurns') == [1]
        assert read('wPlayerAbility') == [abilities.index(passive)] and read('wEnemyAbility') == [abilities.index('INTIMIDATE')]
        assert read('wEnemyMonItem') == [items['EJECT_PACK']] and read('wEnemyStatLevels') == [7]
        history = [moves[m] for m in skill_swap.known_moves(context)]
        assert read('wPlayerUsedMoves', 4) == history + [0] * (4 - len(history))
        assert read('wEnemyGoesFirst') == [int(not player_first)]
        stop_at('IntimidateAbility')
        assert read('hBattleTurn') == [0] and read('wPlayerAbility') == [abilities.index('INTIMIDATE')]
        assert read('wEnemyAbility') == [abilities.index(passive)] and read('wPlayerStatLevels') == [7 if resisted else 6]
        stop_at('BattleTurn' if control else 'GetSwitchScores')
        assert read('wCurBattleMon') == read('wCurOTMon') == [0]
        assert read('wEnemyStatLevels') == [7 if resisted else 6]
        if control:
            assert read('wEnemyAbility') == [abilities.index(passive)]
            assert read('wEnemyMonItem') == read('wOTPartyMon1Item') == [items['EJECT_PACK']]
            assert any(read('wOTPartyMon3HP', 2)) == any(read('wOTPartyMon4HP', 2)) == resisted
            assert read('wTotalBattleTurns') == [1]
            return dict(pack='retained', trainer_attack_delta=0 if resisted else -1)
        assert read('wDeferredSwitch') == [0x45] and read('hBattleTurn') == [1]
        assert read('wEnemyMonItem') == read('wOTPartyMon1Item') == [0]
        assert read('wPlayerUsedMoves', 4) == history + [0] * (4 - len(history))
        assert read('wBaseType', 2) == [types[t.removeprefix('TYPE_')] for t in species['STANTLER']['types']]
        return read_choices(inverse, identities)

    boot = io.BytesIO()
    tables, contexts = {}, {}
    try:
        emu.tick(220, False)  # Initialize LCD, interrupt handlers and joypad before entering battle.
        emu.save_state(boot)
        if swaps:
            for context in skill_swap.CASES:
                for scenes in (False, True):
                    choices = swap_battle(context, scenes) | swap_battle(context, scenes, inverse=True)
                    digest = choices_digest(choices)
                    tables[digest] = choices
                    contexts[context + ('_on' if scenes else '_off')] = dict(
                        base_species='STANTLER', known_moves=skill_swap.known_moves(context), choices_sha256=digest,
                        controls={c: swap_battle(context, scenes, control=c) for c in skill_swap.CONTROLS})
            return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST,
                        trigger='BattleCommand_skillswap', routine='GetSwitchScores', deferred_switch=0x45,
                        contexts=contexts, choices=tables)
        if traces:
            for name, trace in TRACE_PACKS.items():
                manual = trace.timing == 'switch'
                for scenes in (False, True):
                    state, choices = entry(manual, scenes, False, False, trace=trace)
                    inverse_state, inverse_choices = entry(manual, scenes, True, False, trace=trace)
                    assert state == inverse_state
                    choices.update(inverse_choices)
                    digest = choices_digest(choices)
                    tables[digest] = choices
                    contexts[name + ('_on' if scenes else '_off')] = dict(
                        **state, choices_sha256=digest, control=entry(manual, scenes, False, True, trace=trace))
            return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST,
                        routine='GetSwitchScores', deferred_switch=0x45, contexts=contexts, choices=tables)
        if hazards:
            reference = json.loads(ENTRY_PACK_REFERENCE.read_text())['choices']['GEODUDE']
            controls = {}
            for name, hazard in (HAZARD_PACKS | HAZARD_CONTROLS).items():
                for scenes in (False, True):
                    key = name + ('_on' if scenes else '_off')
                    state, choices = entry(True, scenes, False, False, hazard)
                    if name in HAZARD_CONTROLS:
                        controls[key] = {**state, 'choice': choices.get('THUNDERPUNCH')}
                        continue
                    inverse_state, inverse_choices = entry(True, scenes, True, False, hazard)
                    assert state == inverse_state, key
                    choices.update(inverse_choices)
                    assert choices == reference, key
                    contexts[key] = {**state, 'choices_sha256': choices_digest(choices)}
            return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST,
                        routine='GetSwitchScores', deferred_switch=0x45, contexts=contexts,
                        choice_table='trainer_entry_pack_reserves.json#choices.GEODUDE', controls=controls)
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
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--traces', action='store_true', help='Record Trace copying Intimidate on entry.')
    modes.add_argument('--hazards', action='store_true', help='Record the manual switch after Spikes and Toxic Spikes.')
    modes.add_argument('--skill-swap', action='store_true', help='Record Eject Pack switches during Skill Swap.')
    args = parser.parse_args()
    reference = skill_swap.REFERENCE if args.skill_swap else TRACE_PACK_REFERENCE if args.traces else HAZARD_PACK_REFERENCE if args.hazards else ENTRY_PACK_REFERENCE
    observed = record(args.rom, args.symbols, hazards=args.hazards, traces=args.traces, swaps=args.skill_swap)
    if args.write:
        formatted = re.sub(r'\[\s+(\d+),\s+(\d+)\s+\]', r'[\1, \2]', json.dumps(observed, indent=2))
        reference.write_text(formatted + '\n')
    elif observed != json.loads(reference.read_text()):
        raise ValueError('Release entry observations differ from the recorded fixture.')
    if args.skill_swap:
        print(f"Verified {len(observed['contexts']) * 2 * len(release_move_records())} Skill Swap reserve choices and {sum(len(c['controls']) for c in observed['contexts'].values())} controls in Polished Crystal v3.2.3.")
    elif args.traces:
        print(f"Verified {len(observed['contexts']) * 2 * len(release_move_records())} Trace reserve choices and {len(observed['contexts'])} controls in Polished Crystal v3.2.3.")
    elif args.hazards:
        print(f"Verified {len(observed['contexts']) * 2 * len(release_move_records())} hazard reserve choices and {len(observed['controls'])} controls in Polished Crystal v3.2.3.")
    else:
        print('Verified 2040 reserve choices and four Eject Pack controls in Polished Crystal v3.2.3.')
