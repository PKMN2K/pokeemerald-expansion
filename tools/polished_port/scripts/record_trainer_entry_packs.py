#!/usr/bin/env python3
"""Record Eject Pack reserve choices at the pinned release's live entry checkpoint."""
import argparse
from contextlib import ExitStack, contextmanager
import hashlib
import io
import json
from pathlib import Path
import random
import re

from pyboy import PyBoy

from build_pokemon_learnsets import PIN
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from record_trainer_replacements import source_tables
from trainer_pivot_cases import ENTRY_PACK_REFERENCE, TRACE_PACK_REFERENCE, TRACE_PACKS, choices_digest, release_move_records
from trainer_hazard_pack_cases import HAZARD_PACKS, HAZARD_CONTROLS, HAZARD_PACK_REFERENCE
import trainer_skill_swap_pack_cases as skill_swap
import trainer_called_skill_swap_pack_cases as called_swap
import test_short_sleep_talk_emulator as short_lists
import three_move_sleep_talk as triples
import four_move_sleep_talk as full_talk
import action_interrupt_cases as interrupts
import attraction_paralysis
import flinch_recharge_turns
import rampage_turns
import confusion_duration as inflicted_confusion
import secondary_chance
import hit_abilities
import post_hit_flinch
import multihit_counts
import accuracy_rolls
import protect_rolls
import survival_rolls
import critical_rolls
import damage_rolls
import electric_absorption
import elemental_absorption
import water_absorption
import fire_grass_absorption
import bulletproof_turns
import soundproof_turns
import direct_attack_turns
import substitute_attacks
import screen_attacks
import ground_accuracy
import ground_matchups
import magnitude_rolls
import binding_rolls
import recovery_rolls
import stat_rolls
import forewarn_rolls
import anticipation_entries
import sleep_duration_cases as durations
import sleep_turn_presentation as sleep_turns
import confusion_damage as damage_turns
import confusion_turns
import freeze_turns


def record(rom_path, sym_path, *, hazards=False, traces=False, swaps=False, late_swaps=False, called_swaps=False,
           delayed_traces=False, short_talk=False, three_talk=False, four_talk=False, action_interrupts=False,
           sleep_rolls=False, sleep_presentation=False, frozen_turns=False, confused_turns=False, confusion_damage=False,
           late_checks=False, early_checks=False, rampage=False, confusion_duration=False, effect_rolls=False, hit_rolls=False,
           flinch_rolls=False, multihit=False, critical_hits=False, damage_variation=False, hit_checks=False,
           protection=False, survival=False, magnitude=False, binding=False, recovery=False, stat_selection=False, forewarn=False, anticipation=False, ground=False, ground_checks=False, electric=False, water=False, fire_grass=False, bulletproof=False, soundproof=False, direct=False, substitutes=False, screens=False):
    absorption = electric or water or fire_grass or bulletproof or soundproof
    attack_catalog = direct or substitutes or screens
    ground_checks = ground_checks or absorption or attack_catalog
    ground = ground or ground_checks
    damage_variation = damage_variation or magnitude or binding or ground
    record_accuracy = hit_checks or magnitude or binding or ground_checks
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
    def breakpoint(label, offset=0):
        # Park the CPU before this instruction. Retain the real stack, bank and
        # interrupts, and restore the instruction before resuming the cartridge.
        bank, addr = labels[label]
        addr += offset
        original = list(mem[bank, addr:addr + 2])
        mem[bank, addr:addr + 2] = [0x18, 0xfe]  # jr -2
        try:
            yield
        finally:
            mem[bank, addr:addr + 2] = original

    def run_to(label, limit, *, advance_text=False, offset=0):
        bank, addr = labels[label]
        addr += offset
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

    def reset_battle(scenes, inverse, delay=0):
        boot.seek(0)
        emu.load_state(boot)
        if delay:
            emu.tick(delay, False)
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

    def delayed_trace(player, scenes, inverse=False, control=None):
        def stop_at(label):
            with breakpoint(label):
                run_to(label, 3400, advance_text=True)

        reset_battle(scenes, inverse)
        put('wPartyCount', 1)
        put('wOTPartyCount', 4)
        mon('wPartyMon1', player, 150, 'SEISMIC_TOSS')
        slot = species[player]['abilities'].index('ABILITY_TRACE')
        put('wPartyMon1Ability', (slot + 1) * 0x20)
        mon('wOTPartyMon1', 'PORYGON', 40)
        put('wOTPartyMon1MaxHP', 0, 40)
        # Give the first reserve a super-effective attack on either chart.
        # The original selector chooses it ahead of either tied later slot.
        entrant = 'PORYGON' if control == 'uncopyable' else 'ARBOK'
        mon('wOTPartyMon2', entrant, 150, 'BITE', items['EJECT_PACK'])
        put('wOTPartyMon2Moves', *(moves[m] for m in ('BITE', 'PSYCHIC', 'LOW_KICK', 'SHADOW_BALL')))
        put('wOTPartyMon2PP', 10, 10, 10, 10)
        put('wOTPartyMon2Speed', 0, 1 if player == 'ABRA' else 240)
        hp = 0 if control == 'no_reserve' else 150
        mon('wOTPartyMon3', 'RATTATA', hp, 'TACKLE')
        mon('wOTPartyMon4', 'POLIWAG', hp, 'BITE' if player == 'ABRA' else 'LOW_KICK')
        begin_battle()
        stop_at('BattleTurn')
        assert read('wPlayerAbility') == read('wEnemyAbility') == [abilities.index('TRACE')]
        assert read('wCurOTMon') == [0] and read('wPlayerUsedMoves', 4) == [0] * 4
        stop_at('SendInUserPkmn')
        assert read('wOTPartyMon1HP', 2) == [0, 0] and read('wEnemySwitchTarget') == [2]
        assert read('wPlayerUsedMoves', 4) == [moves['SEISMIC_TOSS'], 0, 0, 0]
        if control == 'uncopyable':
            stop_at('BattleTurn')
            assert read('wPlayerAbility') == read('wEnemyAbility') == [abilities.index('TRACE')]
            assert read('wPlayerStatLevels') == read('wEnemyStatLevels') == [7]
        else:
            stop_at('IntimidateAbility')
            assert read('wCurOTMon') == [1] and read('hBattleTurn') == [1]
            stop_at('TraceAbility')
            assert read('hBattleTurn') == [0] and read('wPlayerStatLevels') == [6]
            speeds = [int.from_bytes(bytes(read(label, 2)), 'big') for label in ('wBattleMonSpeed', 'wEnemyMonSpeed')]
            assert (speeds[0] > speeds[1]) == (player == 'ABRA') and speeds[0] != speeds[1]
            assert read('wPlayerAbility') == [abilities.index('TRACE')] and read('wEnemyAbility') == [abilities.index('INTIMIDATE')]
            stop_at('IntimidateAbility')
            assert read('hBattleTurn') == [0] and read('wPlayerAbility') == [abilities.index('INTIMIDATE')]
            stop_at('BattleTurn' if control else 'GetSwitchScores')
            assert read('wPlayerStatLevels') == read('wEnemyStatLevels') == [6]
        assert read('wCurOTMon') == [1] and read('wPlayerUsedMoves', 4) == [moves['SEISMIC_TOSS'], 0, 0, 0]
        held = read('wOTPartyMon2Item')
        assert held == read('wEnemyMonItem') == [items['EJECT_PACK'] if control else 0]
        if control:
            return dict(pack='retained', attack_delta=read('wPlayerStatLevels')[0] - 7)
        assert read('wDeferredSwitch') == [0x45] and read('hBattleTurn') == [1]
        assert read('wBaseType', 2) == [types[t.removeprefix('TYPE_')] for t in species[entrant]['types']]
        return read_choices(inverse, identities)

    def swap_battle(context, scenes, inverse=False, control=None):
        trainer_uses = context.startswith('trainer_')
        player_first = context.endswith('_first') != trainer_uses
        late = context in skill_swap.LATE_CASES
        recovered = 'recovered' in context
        species_name = 'SLOWBRO' if late else 'HYPNO'
        resisted = control in ('inner_focus', 'own_tempo')
        if late:
            passive, slot = ('OWN_TEMPO', 1) if resisted else ('REGENERATOR', 2)
        else:
            passive, slot = ('INNER_FOCUS', 2) if resisted else ('INSOMNIA', 0)
        assert species[species_name]['abilities'][slot] == 'ABILITY_' + passive
        turn = 3 if recovered else 2 if late else 1

        def stop_at(label):
            with breakpoint(label):
                run_to(label, 3400, advance_text=True)

        for delay in range(32):
            reset_battle(scenes, inverse, delay)
            put('wPartyCount', 1)
            put('wOTPartyCount', 4)
            mon('wPartyMon1', species_name, 150, 'SEISMIC_TOSS' if trainer_uses or recovered else 'SKILL_SWAP')
            put('wPartyMon1Ability', (slot + 1) * 0x20)
            if recovered:
                put('wPartyMon1Moves', moves['SEISMIC_TOSS'], moves['SKILL_SWAP'], 0, 0)
                put('wPartyMon1PP', 10, 10, 0, 0)
            mon('wOTPartyMon1', 'STANTLER', 150, 'SKILL_SWAP' if trainer_uses else 'TACKLE', items['EJECT_PACK'])
            put('wOTPartyMon1Speed', 0, 1 if player_first else 240)
            mon('wOTPartyMon2', 'RATTATA', 0)
            hp = 0 if control == 'no_reserve' else 150
            mon('wOTPartyMon3', 'RATTATA', hp, 'TACKLE')
            mon('wOTPartyMon4', 'POLIWAG', hp, 'BITE')
            if late:
                put('wEnemyTrainerItem1', items['FULL_RESTORE'] if inverse else 0)
                put('wOTPartyMon4Level', 51)  # Inver keeps his medicine for his highest-level party member.
                put(('wOTPartyMon1' if trainer_uses else 'wPartyMon1') + 'Status', 2)
            begin_battle()
            if not late:
                break

            # Both trainers can voluntarily leave before the move. Select a
            # reproducible battle in which their actual AI stays for Skill Swap.
            status = 'wEnemyMonStatus' if trainer_uses else 'wBattleMonStatus'
            for number in range(1, turn + 1):
                stop_at('MoveSelectionScreen.menu_loop')
                if any(read('wEnemySwitchTarget')):
                    break
                assert read('wTotalBattleTurns') == [number] and read('wCurOTMon') == [0]
                assert read(status) == [max(3 - number, 0)]
                if number == 3:
                    put('wMenuCursorY', 2)  # Select Skill Swap from the real Fight menu.
                if number <= 2:
                    stop_at('BattleCommand_checkturn.' + ('fast_asleep' if number == 1 else 'woke_up'))
                    assert read('hBattleTurn') == [int(trainer_uses)] and read(status) == [2 - number]
            else:
                break
        else:
            raise AssertionError((context, scenes, inverse, control, 'trainer switched before Skill Swap'))
        stop_at('BattleCommand_skillswap')
        assert read('hBattleTurn') == [int(trainer_uses)] and read('wTotalBattleTurns') == [turn]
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
            assert read('wTotalBattleTurns') == [turn]
            return dict(pack='retained', trainer_attack_delta=0 if resisted else -1)
        assert read('wDeferredSwitch') == [0x45] and read('hBattleTurn') == [1]
        assert read('wEnemyMonItem') == read('wOTPartyMon1Item') == [0]
        assert read('wPlayerUsedMoves', 4) == history + [0] * (4 - len(history))
        base, = [name for name in ('STANTLER', species_name) if read('wBaseType', 2) ==
                 [types[t.removeprefix('TYPE_')] for t in species[name]['types']]]
        choices = read_choices(inverse, identities)
        if late:
            return dict(base_species=base, wake_turn=2, swap_turn=turn), choices
        assert base == 'STANTLER'
        return choices

    def called_swap_battle(role, scenes, inverse=False, control=None):
        trainer = role.startswith('trainer_')
        player_first = role.endswith('_first') != trainer
        caller = called_swap.caller_move(role)
        talk = caller == 'SLEEP_TALK'
        player, lead = ('SLOWBRO', 'STANTLER') if talk else ('JYNX', 'SNUBBULL')
        immunity = 'OWN_TEMPO' if talk else 'OBLIVIOUS'
        passive = immunity if control == 'immune' else 'REGENERATOR' if talk else 'DRY_SKIN'
        slot = species[player]['abilities'].index('ABILITY_' + passive)
        party_user = 'wOTPartyMon1' if trainer else 'wPartyMon1'
        active = 'wEnemyMon' if trainer else 'wBattleMon'
        current = 'wCurEnemyMove' if trainer else 'wCurPlayerMove'
        remaining = 2 if talk else 0

        def stop(label):
            with breakpoint(label):
                run_to(label, 3400, advance_text=True)

        for delay in range(32):
            reset_battle(scenes, inverse, delay)
            put('wPartyCount', 1)
            put('wOTPartyCount', 4)
            mon('wPartyMon1', player, 150, 'SEISMIC_TOSS' if trainer else caller)
            put('wPartyMon1Ability', 0x20 * (slot + 1))
            mon('wOTPartyMon1', lead, 150, caller if trainer else 'TACKLE', items['EJECT_PACK'])
            put('wOTPartyMon1Speed', 0, 1 if player_first else 240)
            if talk:
                put(party_user + 'Moves', moves[caller], moves['SKILL_SWAP'],
                    moves['SOLAR_BEAM' if trainer else 'DIG'], moves['TACKLE'])
            put(party_user + 'PP', 10, 0, 0, 0)
            put(party_user + 'Status', 3 if talk else int('wake_metronome' in role))
            put('wEnemyTrainerItem1', items['FULL_RESTORE'] if inverse else 0)
            mon('wOTPartyMon2', 'RATTATA', 0)
            hp = 0 if control == 'no_reserve' else 150
            mon('wOTPartyMon3', 'RATTATA', hp, 'TACKLE')
            mon('wOTPartyMon4', 'POLIWAG', hp, 'BITE')
            put('wOTPartyMon4Level', 51)
            begin_battle()
            stop('MoveSelectionScreen.menu_loop')
            if not any(read('wEnemySwitchTarget')):
                break
        else:
            raise AssertionError((role, scenes, inverse, 'optional switch before caller'))

        stop('BattleCommand_sleeptalk' if talk else 'BattleCommand_metronome.GetMove')
        assert read('hBattleTurn') == [int(trainer)] and read('wTotalBattleTurns') == [1]
        assert read('wEnemyGoesFirst') == [int(not player_first)] and read(current) == [moves[caller]]
        assert read(active + 'PP', 4) == [9, 0, 0, 0] and read(active + 'Status') == [remaining]
        known = called_swap.known_moves(role)
        before = known if trainer else [caller]
        assert read('wPlayerUsedMoves', 4) == [moves[m] for m in before] + [0] * (4 - len(before))

        # Vary only the RNG state at the actual caller. Its own selector must
        # reach ResetTurn with Skill Swap. No move byte or return value is injected.
        state = io.BytesIO()
        emu.save_state(state)
        seeds = random.Random(385)
        with breakpoint('ResetTurn'):
            for _ in range(4096):
                state.seek(0)
                emu.load_state(state)
                put('wRNGState', *seeds.randbytes(4))
                run_to('ResetTurn', 400, advance_text=True)
                if read(current) == [moves['SKILL_SWAP']]:
                    break
            else:
                raise AssertionError((role, 'caller did not roll Skill Swap'))

        stop('BattleCommand_skillswap')
        history = [moves[m] for m in known] + [0] * (4 - len(known))
        assert read('wPlayerUsedMoves', 4) == history and read('hBattleTurn') == [int(trainer)]
        assert read(active + 'PP', 4) == [9, 0, 0, 0] and read(active + 'Status') == [remaining]
        assert read('wPlayerAbility') == [abilities.index(passive)] and read('wEnemyAbility') == [abilities.index('INTIMIDATE')]
        stop('IntimidateAbility')
        assert read('hBattleTurn') == [0] and read('wPlayerAbility') == [abilities.index('INTIMIDATE')]
        assert read('wEnemyAbility') == [abilities.index(passive)] and read('wEnemyMonItem') == [items['EJECT_PACK']]
        stop('BattleTurn' if control else 'GetSwitchScores')
        assert read('wCurOTMon') == [0] and read('wEnemyStatLevels') == [7 if control == 'immune' else 6]
        if control:
            assert read('wOTPartyMon1Item') == read('wEnemyMonItem') == [items['EJECT_PACK']]
            assert any(read('wOTPartyMon3HP', 2)) == any(read('wOTPartyMon4HP', 2)) == (control == 'immune')
            return dict(pack='retained', trainer_attack_delta=read('wEnemyStatLevels')[0] - 7)
        assert read('wDeferredSwitch') == [0x45] and read('hBattleTurn') == [1] and read('wPlayerUsedMoves', 4) == history
        assert read('wOTPartyMon1Item') == read('wEnemyMonItem') == [0]
        base, = [n for n in (player, lead) if read('wBaseType', 2) == [types[t[5:]] for t in species[n]['types']]]
        observed = dict(base_species=base, caller=caller, known_moves=known, caller_pp=9, sleep_turns=remaining)
        return observed, read_choices(inverse, identities)

    def stop(label):
        with breakpoint(label):
            run_to(label, 3400, advance_text=True)

    def prepare_talk(name, trainer, slot, caller_first, player, passive, known, disabled_slot=0, *, menu_only=False, initial_status=3, scenes=False):
        enemy_first = trainer == caller_first
        actor = 'wOTPartyMon1' if trainer else 'wPartyMon1'
        active = 'wEnemyMon' if trainer else 'wBattleMon'
        pp = [10 if i == slot else 0 for i in range(4)]
        for delay in range(32):
            reset_battle(scenes, False, delay)
            put('wPartyCount', 1)
            put('wOTPartyCount', 4)
            mon('wPartyMon1', player, 150)
            put('wPartyMon1Ability', 0x20 * (species[player]['abilities'].index('ABILITY_' + passive) + 1))
            mon('wOTPartyMon1', 'STANTLER', 150, item=items['EJECT_PACK'])
            put('wOTPartyMon1Speed', 0, 240 if enemy_first else 1)
            if moves['STRUGGLE'] in known:
                put(actor + 'Attack', 0, 1)
                put(('wPartyMon1' if trainer else 'wOTPartyMon1') + 'Defense', 0, 240)
            put(actor + 'Moves', *known)
            put(actor + 'PP', *pp)
            put(actor + 'Status', initial_status)
            mon('wOTPartyMon2', 'RATTATA', 0)
            mon('wOTPartyMon3', 'RATTATA', 150, 'TACKLE')
            mon('wOTPartyMon4', 'POLIWAG', 150, 'BITE')
            begin_battle()
            stop('MoveSelectionScreen.menu_loop')
            if not any(read('wEnemySwitchTarget')):
                break
        else:
            raise AssertionError((name, 'trainer chose an early switch'))
        if disabled_slot:
            put('wEnemyDisableCount' if trainer else 'wPlayerDisableCount', (disabled_slot << 4) | 4)
        put('wMenuCursorY', 1 if trainer else slot + 1)
        if menu_only:
            return
        stop('BattleCommand_sleeptalk')
        assert read('hBattleTurn') == [int(trainer)] and read(active + 'Moves', 4) == known
        assert read('wEnemyGoesFirst') == [int(enemy_first)] and read(active + 'PP', 4)[slot] == 9
        return active, 'wBattleMon' if trainer else 'wEnemyMon'

    def short_talk_battle(trainer, slot, kind, caller_first, *, record_slots=False):
        name = short_lists.case_name(trainer, slot, kind, caller_first)
        player = 'MACHOP' if kind == 'no_guard' else 'SLOWBRO'
        passive = 'NO_GUARD' if kind == 'no_guard' else 'REGENERATOR'
        partner = 'DIG' if kind == 'excluded' else 'SKILL_SWAP'
        known = [0, 0, 0, 0]
        known[slot] = moves['SLEEP_TALK']
        known[1 - slot] = 0 if kind == 'solo' else moves[partner]
        active, target = prepare_talk(name, trainer, slot, caller_first, player, passive, known)
        # MoveNames uses the release's compressed character pairs and @ ($53) terminator.
        bank, address = labels['MoveNames']
        offset = bank * 0x4000 + address % 0x4000
        names = rom[offset:(bank + 1) * 0x4000].split(bytes([0x53]))
        caller_name = list(names[moves['SLEEP_TALK'] - 1]) + [0x53]
        assert read('wStringBuffer2', len(caller_name)) == caller_name, name
        snapshot = io.BytesIO()
        emu.save_state(snapshot)
        matrix = {}
        if record_slots:
            # The authenticated instruction after ADD HL,BC reads the physical move slot.
            bank, loop = labels['BattleCommand_sleeptalk.get_move_loop']
            assert list(mem[bank, loop+8:loop+10]) == [0x09, 0x5e]
            fail = labels['BattleCommand_sleeptalk.fail'][1]
            with breakpoint('BattleCommand_sleeptalk.get_move_loop', 9), breakpoint('BattleCommand_sleeptalk.fail'):
                for position in (0, 1):
                    slots = []
                    for candidate in range(1, 256):
                        for disabled in (False, True):
                            snapshot.seek(0)
                            emu.load_state(snapshot)
                            pair = [moves['SLEEP_TALK'], candidate]
                            put(active + 'Moves', *(pair[::-1] if position else pair), 0, 0)
                            put('wPlayerDisableCount', (((2-position) << 4) | 2) if disabled else 0)
                            for _ in range(20):
                                emu.tick(1, False)
                                pc = emu.register_file.PC
                                if pc in (fail, loop + 9) and read('hROMBank') == [bank]:
                                    break
                            else:
                                raise AssertionError((position, candidate, disabled, 'no selector result'))
                            picked = 0 if pc == fail else emu.register_file.HL - labels[active+'Moves'][1] + 1
                            if disabled:
                                assert picked == 0, (position, candidate, picked)
                            else:
                                slots.append(picked)
                    matrix[str(position + 1)] = slots
            snapshot.seek(0)
            emu.load_state(snapshot)

        blocked = kind in ('solo', 'excluded')
        stop('BattleCommand_sleeptalk.fail' if blocked else 'ResetTurn')
        if not blocked:
            assert read('wCurEnemyMove' if trainer else 'wCurPlayerMove') == [0]
        hp = int.from_bytes(bytes(read(target + 'HP', 2)), 'big')
        messages, called_names = [], []

        def textbox(_):
            if read('hBattleTurn') == [int(trainer)]:
                messages.append(emu.register_file.HL)
                if messages[-1] == labels['UsedMoveText'][1]:
                    called_names.append(read('wStringBuffer2', len(caller_name)))

        emu.hook_register(*labels['StdBattleTextbox'], textbox, None)
        try:
            stop('BattleTurn')
        finally:
            emu.hook_deregister(*labels['StdBattleTextbox'])
        lost = hp - int.from_bytes(bytes(read(target + 'HP', 2)), 'big')
        assert read('wEnemyMonItem') == read('wOTPartyMon1Item') == [items['EJECT_PACK']]
        assert read('wCurOTMon') == [0] and read('wEnemyStatLevels')[0] == 7
        assert read('wPlayerAbility') == [abilities.index(passive)] and read('wEnemyAbility') == [abilities.index('INTIMIDATE')]
        history = [identities[n-1]['source_move'] for n in read('wPlayerUsedMoves', 4) if n]
        assert history == ['SPLASH' if trainer else 'SLEEP_TALK']
        missed = labels['AttackMissedText'][1] in messages
        assert missed == (kind == 'skill_swap') and lost == int(kind == 'no_guard'), (name, messages, lost)
        assert (labels['ButItFailedText'][1] in messages) == blocked, (name, messages)
        assert called_names == ([] if blocked else [caller_name]), (name, called_names)
        return dict(outcome='no_candidate' if blocked else 'miss' if missed else 'hit', target_hp_lost=lost,
                    caller_pp=read(active+'PP', 4)[slot], partner_pp=read(active+'PP', 4)[1-slot],
                    sleep_turns=read(active+'Status')[0], pack='retained', known_moves=history), matrix

    @contextmanager
    def observe(label, offset, callback):
        bank, addr = labels[label]
        emu.hook_register(bank, addr + offset, callback, None)
        try:
            yield
        finally:
            emu.hook_deregister(bank, addr + offset)

    def action_menus(move='SLEEP_TALK', initial_status=3, scenes=False):
        # Each snapshot is at the first Fight menu of a real trainer battle.
        # Set the actor's move and status before confirmation. The original
        # checks the turn, handles the interruption and returns to BattleTurn.
        menus = {}
        for trainer in (False, True):
            for first in (False, True):
                prepare_talk('action interruptions', trainer, 0, first, 'SLOWBRO', 'REGENERATOR',
                             [moves[move], 0, 0, 0], menu_only=True, initial_status=initial_status, scenes=scenes)
                menu = io.BytesIO()
                emu.save_state(menu)
                menus[trainer, first] = menu

        return menus

    def after_call(label, address, suffix):
        bank, start = labels[label]
        code = bytes(mem[bank, start:start + 116])
        opcodes = bytes([0xcd, address & 255, address >> 8, *suffix])
        return code.index(opcodes) + 3

    def survival_record():
        menus = action_menus('SEISMIC_TOSS', initial_status=0)
        command = 'BattleCommand_applydamage'
        affection = command + '.not_enduring'
        parent = labels[affection][1] + after_call(affection, labels['BattleRandomRange'][1], [0xb8])
        origin = labels['BattleRandom'][1]

        def draw(_):
            sp = emu.register_file.SP
            if int.from_bytes(bytes(mem[sp + 2:sp + 4]), 'little') == parent:
                assert emu.register_file.B == 20 and emu.register_file.C == 240 and not band
                emu.register_file.A = next(stream) & 255
                retries.append(emu.register_file.A)

        def band_draw(_):
            assert emu.register_file.C == 30 and not band
            emu.register_file.A = next(stream) & 255
            band.append(emu.register_file.A)

        def capped(_):
            assert read('hBattleTurn') == [int(trial.trainer)]
            strikes.append([retries.copy(), band[0] if band else None, survival_rolls.EFFECTS[emu.register_file.B]])
            retries.clear()
            band.clear()

        def selected(_):
            order.append(read('hBattleTurn')[0])
            if order[-1] != int(trial.trainer):
                return
            assert read('wCurEnemyMove' if trial.trainer else 'wCurPlayerMove') == [moves[trial.move]]
            put(target + 'Type1', *([types['GHOST' if trial.setup == 'immune' else 'WATER']] * 2))
            put(side + 'AccLevel', 13)
            put(active + 'Attack', 0, 200)
            put(target + 'Defense', 0, 10)
            if trial.setup == 'protect':
                put(other + 'SubStatus1', read(other + 'SubStatus1')[0] | 4)
            if trial.setup == 'flinch':
                put(side + 'SubStatus4', read(side + 'SubStatus4')[0] | 0x20)
            if trial.sub:
                put(other + 'SubStatus4', read(other + 'SubStatus4')[0] | 0x10)
                put(other + 'SubstituteHP', 0, trial.sub)

        def word(label):
            return int.from_bytes(bytes(read(label, 2)), 'big')

        result = {}
        with ExitStack() as hooks:
            hooks.enter_context(observe('BattleRandomRange.loop2', after_call('BattleRandomRange.loop2', origin, [0xb9]), draw))
            hooks.enter_context(observe(command + '.focus_band', after_call(command + '.focus_band', origin, [0xb9]), band_draw))
            hooks.enter_context(observe(command + '.okay', 0, capped))
            hooks.enter_context(observe('CheckTurn', 0, selected))
            for name, trials in survival_rolls.groups():
                rows = []
                for key, trial in trials:
                    snap = menus[trial.trainer, True]
                    snap.seek(0)
                    emu.load_state(snap)
                    side, other = ('wEnemy', 'wPlayer') if trial.trainer else ('wPlayer', 'wEnemy')
                    active, target = ('wEnemyMon', 'wBattleMon') if trial.trainer else ('wBattleMon', 'wEnemyMon')
                    party, foe = ('wOTPartyMon1', 'wPartyMon1') if trial.trainer else ('wPartyMon1', 'wOTPartyMon1')
                    reply = moves['ENDURE' if trial.setup == 'endure' else 'SPLASH']
                    put('wOTPartyCount', 1)
                    for prefix in (active, party, target, foe):
                        actor = prefix in (active, party)
                        put(prefix + 'Moves', moves[trial.move] if actor else reply, 0, 0, 0)
                        put(prefix + 'PP', 10, 0, 0, 0)
                        put(prefix + 'Item', 0 if actor else items[trial.item])
                        if not actor:
                            put(prefix + 'HP', 0, trial.hp)
                            put(prefix + 'MaxHP', 0, trial.max_hp)
                    put('wCurEnemyMove', moves[trial.move] if trial.trainer else reply)
                    put('wInitialOptions', 0x82 if trial.setup == 'disabled' else 0xa2)
                    put(party + 'Happiness', 0)
                    put(foe + 'Happiness', trial.friendship)
                    put(side + 'Ability', abilities.index(trial.actor_ability))
                    put(other + 'Ability', abilities.index(trial.target_ability))
                    order, strikes, retries, band = [], [], [], []
                    stream = survival_rolls.draws(trial.seed)
                    expected = survival_rolls.expected(trial)
                    if expected['hp'] == 0:
                        # Stop before a knockout replaces the target or ends the battle.
                        for i in range(len(expected['strikes'])):
                            if i:
                                emu.tick(1, False)
                            stop('BattleCommand_postfainteffects')
                    else:
                        stop('BattleTurn')
                    first = int(trial.trainer) ^ (trial.setup == 'endure')
                    assert order == ([first, 1-first] if expected['hp'] else [first]), (name, key, order)
                    assert not retries and not band
                    held = read(target + 'Item')[0]
                    assert held in (0, items[trial.item])
                    sub = word(other + 'SubstituteHP') if read(other + 'SubStatus4')[0] & 0x10 else 0
                    row = dict(strikes=strikes, hp=word(target + 'HP'), sub=sub, item=trial.item if held else 'NONE',
                               pp=[read(active + 'PP')[0], read(target + 'PP')[0]])
                    assert row == expected, (name, key, row, expected)
                    rows.append((key, row))
                result[name] = survival_rolls.pack(rows)
                print(f'Recorded {len(rows)} survival battles for {name}.', flush=True)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, groups=result)

    def prepare_endturn(menus, trial, held, status, hp=160, opposing_item='NONE'):
        snap = menus[trial.trainer, True]
        snap.seek(0)
        emu.load_state(snap)
        side, other = ('wEnemy', 'wPlayer') if trial.trainer else ('wPlayer', 'wEnemy')
        active, target = ('wEnemyMon', 'wBattleMon') if trial.trainer else ('wBattleMon', 'wEnemyMon')
        party, foe = ('wOTPartyMon1', 'wPartyMon1') if trial.trainer else ('wPartyMon1', 'wOTPartyMon1')
        put('wOTPartyCount', 1)
        for prefix in (active, party, target, foe):
            actor = prefix in (active, party)
            put(prefix + 'Moves', moves['SPLASH'], 0, 0, 0)
            put(prefix + 'PP', 10, 0, 0, 0)
            put(prefix + 'Item', items[held if actor else opposing_item])
            put(prefix + 'Status', status if actor else 0)
            put(prefix + 'HP', 0, hp if actor else 160)
            put(prefix + 'MaxHP', 0, 160)
        put('wCurEnemyMove', moves['SPLASH'])
        put(side + 'Ability', abilities.index(trial.ability))
        put(other + 'Ability', abilities.index(trial.other))
        return side, other, active, target, party, foe

    def entry_checkpoint(trainer, inverse, holder, routine):
        # Stop on the real switch-in stack before the ability reads an opposing move.
        reset_battle(False, inverse)
        put('wPartyCount', 1)
        put('wOTPartyCount', 1)
        party, foe = ('wOTPartyMon1', 'wPartyMon1') if trainer else ('wPartyMon1', 'wOTPartyMon1')
        mon(party, holder['source_species'], 150)
        mon(foe, 'PSYDUCK', 150)
        form = {'PLAIN_FORM': 1, 'GALARIAN_FORM': 3}[holder['source_form']]
        put(party + 'Form', (read(party + 'Form')[0] & 0x20) | form)
        ability = routine.removesuffix('Ability').upper()
        put(party + 'Ability', 0x20 * (1 + holder['abilities'].index('ABILITY_' + ability)))
        begin_battle()
        stop(routine)
        active = 'wEnemyMon' if trainer else 'wBattleMon'
        assert read('hBattleTurn') == [int(trainer)]
        assert read(active + 'Type1', 2) == [types[t[5:]] for t in holder['types']], holder['target_species']
        state = io.BytesIO()
        emu.save_state(state)
        return state

    def forewarn_record():
        label = 'ForewarnAbility.randomize'
        caller = labels[label][1] + after_call(label, labels['BattleRandomRange'][1], [0xa7])
        names = {number: name for name, number in moves.items()}
        entries = {(trainer, user): entry_checkpoint(trainer, False, species[user], 'ForewarnAbility')
                   for trainer in (False, True) for user in ('DROWZEE', 'HYPNO', 'VULPIX', 'NINETALES')}

        def draw(_):
            sp = emu.register_file.SP
            if int.from_bytes(bytes(mem[sp + 2:sp + 4]), 'little') != caller:
                return
            assert read('hBattleTurn') == [int(trial.trainer)]
            assert emu.register_file.C == forewarn_rolls.LIMITS[emu.register_file.B]
            emu.register_file.A = next(stream) & 255
            raw.append(emu.register_file.A)

        def message(_):
            if emu.register_file.HL == labels['ForewarnText'][1]:
                assert read('hBattleTurn') == [int(trial.trainer)]
                revealed.append(names[read('wNamedObjectIndex')[0]])

        result = {}
        loop = 'BattleRandomRange.loop2'
        with observe(loop, after_call(loop, labels['BattleRandom'][1], [0xb9]), draw), observe('StdBattleTextbox', 0, message):
            for name, trials in forewarn_rolls.groups():
                rows = []
                for key, trial in trials:
                    state = entries[trial.trainer, trial.user]
                    state.seek(0)
                    emu.load_state(state)
                    active, party = ('wBattleMon', 'wPartyMon1') if trial.trainer else ('wEnemyMon', 'wOTPartyMon1')
                    slots = [moves[m] for m in trial.slots]
                    for mon_name in (active, party):
                        put(mon_name + 'Moves', *slots)
                        put(mon_name + 'PP', *trial.pp)
                    stream, raw, revealed = forewarn_rolls.draws(trial.seed), [], []
                    stop('BattleTurn')
                    assert len(revealed) <= 1 and read('wPlayerUsedMoves', 4) == [0] * 4
                    assert read(active + 'Moves', 4) == slots and read(active + 'PP', 4) == trial.pp
                    row = dict(draws=raw, revealed=revealed[0] if revealed else None)
                    expected = forewarn_rolls.expected(trial)
                    assert row == expected, (name, key, trial, row, expected)
                    rows.append((key, row))
                result[name] = forewarn_rolls.pack(trials, rows)
                print(f'Recorded {len(rows)} Forewarn entries for {name}.', flush=True)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, groups=result)

    def anticipation_record():
        entries = {(trainer, inverse, user): entry_checkpoint(trainer, inverse, holder, 'AnticipationAbility')
                   for trainer in (False, True) for inverse in (False, True)
                   for user, holder in anticipation_entries.holders().items()}

        def done(_):
            nonlocal scanning
            scanning = False

        def draw(_):
            assert not scanning, (name, key, 'unexpected BattleRandom during Anticipation')

        def message(_):
            if emu.register_file.HL == labels['ShudderedText'][1]:
                # The text names TARGET while the type checks run on the opposing turn.
                assert read('hBattleTurn') == [int(not trial.trainer)]
                messages.append(True)

        result = {}
        with (observe('StdBattleTextbox', 0, message), observe('AnticipationAbility.done', 0, done),
              observe('BattleRandom', 0, draw)):
            for name, trials in anticipation_entries.groups():
                results = []
                for key, trial in trials:
                    state = entries[trial.trainer, trial.inverse, trial.user]
                    state.seek(0)
                    emu.load_state(state)
                    user, foe = ('wEnemyMon', 'wBattleMon') if trial.trainer else ('wBattleMon', 'wEnemyMon')
                    party, other = ('wOTPartyMon1', 'wPartyMon1') if trial.trainer else ('wPartyMon1', 'wOTPartyMon1')
                    slots = [moves[m] for m in trial.slots]
                    for prefix in (foe, other):
                        put(prefix + 'Moves', *slots)
                        put(prefix + 'PP', *trial.pp)
                    for prefix in (user, party):
                        put(prefix + 'Item', items[trial.item])
                    messages, scanning = [], True
                    stop('BattleTurn')
                    assert not scanning and len(messages) <= 1 and read('wPlayerUsedMoves', 4) == [0] * 4
                    assert read(foe + 'Moves', 4) == slots and read(foe + 'PP', 4) == trial.pp
                    assert read(user + 'Item') == read(party + 'Item') == [items[trial.item]]
                    assert bool(messages) == anticipation_entries.expected(trial), (name, key, trial, messages)
                    results.append(bool(messages))
                result[name] = anticipation_entries.pack(trials, results)
                print(f'Recorded {len(results)} Anticipation entries for {name}.', flush=True)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, groups=result)

    def stat_record():
        menus = action_menus('SCRATCH', initial_status=0)
        label = 'SelectRandomStat'
        caller = labels[label][1] + after_call(label, labels['BattleRandomRange'][1], [0x11, 0, 1])
        names = {items[k]: k for k in stat_rolls.ITEMS}

        def phase(kind):
            def mark(_):
                nonlocal current
                current = kind
            return mark

        def draw(_):
            sp = emu.register_file.SP
            if int.from_bytes(bytes(mem[sp + 2:sp + 4]), 'little') != caller:
                return
            assert read('hBattleTurn') == [int(trial.trainer)]
            assert emu.register_file.B == 5 and emu.register_file.C == 255
            emu.register_file.A = next(stream) & 255
            raw.append(emu.register_file.A)

        def candidate(_):
            # H holds the original eligibility mask. The source shifts D
            # to the bit for the candidate in E, then retries on a miss.
            mask = emu.register_file.HL >> 8
            slot = emu.register_file.E
            assert raw and emu.register_file.D == 1 << slot and current in stat_rolls.KINDS
            if mask & emu.register_file.D:
                picks.append([current, mask, raw.copy(), stat_rolls.STATS[slot]])
                raw.clear()

        result = {}
        with ExitStack() as hooks:
            loop = 'BattleRandomRange.loop2'
            hooks.enter_context(observe(loop, after_call(loop, labels['BattleRandom'][1], [0xb9]), draw))
            hooks.enter_context(observe('SelectRandomStat.loop2_done', 0, candidate))
            for command, kind in (('MoodyAbility', 'raise'), ('SelectRandomLowerStat', 'lower'),
                                  ('_HeldStatBoostBerry.raise_stat', 'berry')):
                hooks.enter_context(observe(command, 0, phase(kind)))
            for name, trials in stat_rolls.groups():
                rows = []
                for key, trial in trials:
                    side, other, active, target, party, foe = prepare_endturn(
                        menus, trial, trial.item, 8 if trial.poisoned else 0, trial.hp,
                        'MIRROR_HERB' if trial.mirror else 'NONE')
                    put(side + 'StatLevels', *(7 + v for v in trial.stages + stat_rolls.AIM))
                    put(other + 'StatLevels', *([7 + trial.foe_stage] * 5), 7, 7)
                    stream, picks, raw, current = stat_rolls.draws(trial.seed), [], [], None
                    stop('BattleTurn')
                    assert not raw and read(party + 'HP', 2) == read(active + 'HP', 2)
                    assert read(party + 'Item') == read(active + 'Item') and read(foe + 'Item') == read(target + 'Item')
                    row = dict(picks=picks, stages=[v - 7 for v in read(side + 'StatLevels', 7)],
                               foe=[v - 7 for v in read(other + 'StatLevels', 7)],
                               hp=int.from_bytes(bytes(read(active + 'HP', 2)), 'big'),
                               items=[names[read(mon + 'Item')[0]] for mon in (active, target)],
                               pp=[read(active + 'PP')[0], read(target + 'PP')[0]])
                    expected = stat_rolls.expected(trial)
                    assert row == expected, (name, key, row, expected)
                    rows.append((key, row))
                result[name] = stat_rolls.pack(rows)
                print(f'Recorded {len(rows)} stat selection battles for {name}.', flush=True)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, groups=result)

    def recovery_record():
        menus = action_menus('SCRATCH', initial_status=0)
        origin = labels['BattleRandom'][1]
        affection = 'HandleAffectionSelfCure.do_it'
        caller = labels[affection][1] + after_call(affection, labels['BattleRandomRange'][1], [0xa7])
        names = {items[k]: k for k in recovery_rolls.ITEMS}
        statuses = {v: k for k, v in recovery_rolls.STATUS.items()}

        def affection_draw(_):
            sp = emu.register_file.SP
            if int.from_bytes(bytes(mem[sp + 2:sp + 4]), 'little') != caller:
                return
            assert read('hBattleTurn') == [int(trial.trainer)]
            assert emu.register_file.B == 5 and emu.register_file.C == 255
            if not checks:
                checks.append(['affection', []])
            else:
                assert checks[-1][0] == 'affection' and checks[-1][1][-1] == 255
            emu.register_file.A = next(stream) & 255
            checks[-1][1].append(emu.register_file.A)

        def raw_draw(check):
            def draw(_):
                assert read('hBattleTurn') == [int(trial.trainer)]
                emu.register_file.A = next(stream) >> 8
                checks.append([check, [emu.register_file.A]])
            return draw

        result = {}
        with ExitStack() as hooks:
            loop = 'BattleRandomRange.loop2'
            hooks.enter_context(observe(loop, after_call(loop, origin, [0xb9]), affection_draw))
            for label, suffix, check in (('ShedSkinAbility', [0xfe, 77], 'shed_skin'),
                                         ('HarvestAbility', [0x87, 0xd8], 'harvest')):
                hooks.enter_context(observe(label, after_call(label, origin, suffix), raw_draw(check)))
            for name, trials in recovery_rolls.groups():
                rows = []
                for key, trial in trials:
                    _, _, active, target, party, foe = prepare_endturn(
                        menus, trial, trial.held, recovery_rolls.STATUS[trial.status])
                    history = 'wOTPartyUsedItems' if trial.trainer else 'wPartyUsedItems'
                    put('wInitialOptions', 0x82 if trial.disabled else 0xa2)
                    put(party + 'Happiness', trial.friendship)
                    put(foe + 'Happiness', 0)
                    put('wBattleWeather', ('NONE', 'RAIN', 'SUN').index(trial.weather))
                    put('wWeatherCount', 5)
                    put(history, items[trial.used])
                    stream, checks = recovery_rolls.draws(trial.seed), []
                    stop('BattleTurn')
                    for field, size in (('HP', 2), ('Item', 1), ('Status', 1)):
                        assert read(party + field, size) == read(active + field, size), (name, key, field)
                    row = dict(checks=checks, status=statuses[read(active + 'Status')[0]],
                               hp=int.from_bytes(bytes(read(active + 'HP', 2)), 'big'),
                               held=names[read(active + 'Item')[0]], used=names[read(history)[0]],
                               pp=[read(active + 'PP')[0], read(target + 'PP')[0]])
                    expected = recovery_rolls.expected(trial)
                    assert row == expected, (name, key, row, expected)
                    rows.append((key, row))
                result[name] = recovery_rolls.pack(rows)
                print(f'Recorded {len(rows)} recovery battles for {name}.', flush=True)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, groups=result)

    def protect_record():
        menus = action_menus('SCRATCH', initial_status=0)
        loop = 'ProtectChance.loop'
        caller = labels[loop][1] + after_call(loop, labels['BattleRandomRange'][1], [0xa7])
        random_offset = after_call('BattleRandomRange.loop2', labels['BattleRandom'][1], [0xb9])

        def draw(_):
            sp = emu.register_file.SP
            if int.from_bytes(bytes(mem[sp + 2:sp + 4]), 'little') != caller:
                return
            assert read('hBattleTurn') == [int(trial.trainer)]
            assert emu.register_file.B == 3 and emu.register_file.C == 255
            emu.register_file.A = next(stream) & 255
            raw.append(emu.register_file.A)

        def selected(_):
            nonlocal effect
            order.append(read('hBattleTurn')[0])
            if order[-1] == int(trial.trainer):
                assert read('wCurEnemyMove' if trial.trainer else 'wCurPlayerMove') == [actor_move]
                if trial.setup == 'flinch':
                    put(side + 'SubStatus4', read(side + 'SubStatus4')[0] | 0x20)
            else:
                # Read the two protection flags before the opponent attacks.
                bits = read(side + 'SubStatus1')[0] & 0x24
                effect = {0: None, 4: 'PROTECT', 32: 'ENDURE'}[bits]

        result = {}
        with observe('BattleRandomRange.loop2', random_offset, draw), observe('CheckTurn', 0, selected):
            for name, trials in protect_rolls.groups():
                rows = []
                for key, trial in trials:
                    first = trial.setup != 'last'
                    snap = menus[trial.trainer, first]
                    snap.seek(0)
                    emu.load_state(snap)
                    side = 'wEnemy' if trial.trainer else 'wPlayer'
                    active, target = ('wEnemyMon', 'wBattleMon') if trial.trainer else ('wBattleMon', 'wEnemyMon')
                    party, foe = ('wOTPartyMon1', 'wPartyMon1') if trial.trainer else ('wPartyMon1', 'wOTPartyMon1')
                    actor_move, target_move = moves[trial.actor_move], moves[trial.opponent_move]
                    put('wOTPartyCount', 1)
                    for prefix in (active, party, target, foe):
                        actor = prefix in (active, party)
                        put(prefix + 'Moves', actor_move if actor else target_move, 0, 0, 0)
                        put(prefix + 'PP', 10, 0, 0, 0)
                        put(prefix + 'Item', 0)
                        if actor:
                            put(prefix + 'HP', 0, 20 if trial.setup == 'attack' else 150)
                            put(prefix + 'MaxHP', 0, 150)
                    put('wCurEnemyMove', actor_move if trial.trainer else target_move)
                    put('wEnemyAbility', abilities.index('NO_GUARD'))
                    put('wPlayerAbility', abilities.index('NO_GUARD'))
                    put(side + 'ProtectCount', trial.prior)
                    turns = []
                    for i, seed in enumerate(trial.seeds):
                        order, raw, effect = [], [], None
                        stream = protect_rolls.draws(seed)
                        if i:
                            emu.tick(1, False)
                        stop('BattleTurn')
                        leader = int(trial.trainer == first)
                        assert order == [leader, 1 - leader], (name, key, i, order)
                        turns.append(dict(draws=raw, counter=read(side + 'ProtectCount')[0], effect=effect,
                                          hp=int.from_bytes(bytes(read(active + 'HP', 2)), 'big'),
                                          pp=[read(active + 'PP')[0], read(target + 'PP')[0]]))
                    assert turns == protect_rolls.expected(trial), (name, key, turns, protect_rolls.expected(trial))
                    rows.append((key, turns))
                result[name] = protect_rolls.pack(rows)
                print(f'Recorded {len(rows)} protection battles for {name}.', flush=True)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, groups=result)

    def strike_record():
        cases = next(module for enabled, module in (
            (electric, electric_absorption), (water, water_absorption), (fire_grass, fire_grass_absorption), (bulletproof, bulletproof_turns),
            (soundproof, soundproof_turns), (direct, direct_attack_turns), (substitutes, substitute_attacks), (screens, screen_attacks),
            (ground_checks, ground_accuracy), (ground, ground_matchups), (binding, binding_rolls), (magnitude, magnitude_rolls), (hit_checks, accuracy_rolls),
            (damage_variation, damage_rolls), (True, critical_rolls)) if enabled)
        items['BLUNDER_POLICY'] = items['BLUNDRPOLICY']
        item_names = {items[item]: item for item in (*ground_matchups.ITEMS, 'POWER_HERB', 'BLUNDER_POLICY')} if ground else {}
        ground_text = {labels[label][1]: text for label, text in (
            ('MostlyIneffectiveText', 'mostly ineffective'), ('NotVeryEffectiveText', 'not very effective'),
            ('SuperEffectiveText', 'super effective'), ('ExtremelyEffectiveText', 'extremely effective'),
            ('DoesntAffectText', ground_matchups.IMMUNE_MESSAGE))} if ground else {}
        if ground_checks:
            ground_text.update({labels[label][1]: text for label, text in (
                ('AttackMissedText', ground_accuracy.MISS), ('ProtectingItselfText', ground_accuracy.PROTECTED),
                ('BattleText_ItemSharplyRaised', ground_accuracy.POLICY),
                ('PlayerAffectionEvasionText', ground_accuracy.PLAYER_EVADED),
                ('EnemyAffectionEvasionText', ground_accuracy.TRAINER_EVADED))})
        if screens:
            ground_text.update({labels['BrokeReflectText'][1]: screen_attacks.BROKE_REFLECT,
                                labels['BrokeLightScreenText'][1]: screen_attacks.BROKE_LIGHT})
        if absorption:
            ground_text.update({labels['RegainedHealthText'][1]: elemental_absorption.HEALED,
                                labels['HPIsFullText'][1]: elemental_absorption.HP_FULL})
        if water or fire_grass:
            ground_text[labels['ButItFailedText'][1]] = elemental_absorption.FAILED
        if fire_grass:
            ground_text[labels['FirePoweredUpText'][1]] = elemental_absorption.FIRE_POWERED
        if bulletproof or soundproof:
            label, listed = ('SoundMoves', soundproof_turns.SOUND_MOVES) if soundproof else ('BulletMoves', bulletproof_turns.MOVES)
            bank, addr = labels[label]
            assert list(mem[bank, addr:addr + len(listed) + 1]) == [
                *(critical_rolls.MOVES[name]['source_id'] for name in listed), 255]
        if magnitude or ground:
            bank, addr = labels['MagnitudePower']
            assert list(mem[bank, addr:addr + 21]) == [v for row in magnitude_rolls.TABLE for v in row]
        menus = action_menus('SCRATCH', initial_status=0)
        origin, ranged = labels['BattleRandom'][1], labels['BattleRandomRange'][1]
        command = 'BattleCommand_critical.no_affection_boost'
        compare = after_call(command, ranged, [0xb8])  # cp b
        caller = labels[command][1] + compare

        accuracy = 'BattleCommand_checkhit.brightpowder_done'
        accuracy_offset = after_call(accuracy, ranged, [0xb8])
        accuracy_caller = labels[accuracy][1] + accuracy_offset
        affection = 'BattleCommand_checkhit'
        affection_offset = after_call(affection, ranged, [0xa7])  # and a
        affection_caller = labels[affection][1] + affection_offset
        damage_command = 'BattleCommand_damagevariation.go'
        damage_caller = labels[damage_command][1] + after_call(damage_command, ranged, [0xc6, 85])

        def word(label):
            return int.from_bytes(bytes(read(label, 2)), 'big')

        def screen_turns(prefix):
            packed = read(prefix + 'Screens')[0]
            return [packed & 15, packed >> 4]

        def binding_byte(_):
            assert read('hBattleTurn') == [int(trial.trainer)]
            assert not pending and not hit_pending and not damage_pending
            emu.register_file.A = trial.byte
            bind_draws.append([len(damage), emu.register_file.A])

        def binding_state():
            count = read(other + 'WrapCount')[0]
            if not count:
                return [None, 0]
            move_id = read(other + 'TrappingMove')[0]
            return [next(m for m in binding_rolls.MOVES if moves[m] == move_id), count]

        def strength_byte(_):
            assert not pending and not hit_pending and not damage_pending
            assert read('hBattleTurn') == [int(trial.trainer)]
            emu.register_file.A = trial.magnitudes[len(strength)]
            strength.append([len(checks), len(draws), emu.register_file.A])

        def strength_power(_):
            assert len(strength[-1]) == 3
            strength[-1].append(emu.register_file.D)

        def varied(_):
            if magnitude:
                assert len(strength) == len(variation) + 1 and len(strength[-1]) == 5
            assert damage_pending and not pending
            variation.append([len(draws), original[0], damage_pending.copy(), word('wCurDamage')])
            damage_pending.clear()

        def applied(_):
            assert read('hBattleTurn') == [int(trial.trainer)]
            damage.append(word('wCurDamage'))

        def hit_result(size):
            # Record the compare operand and the reduced value actually returned
            # by BattleRandomRange. Both checks must precede the critical roll.
            assert hit_pending and not draws and emu.register_file.A == hit_pending[-1] % size
            threshold = 1 if size == 10 else emu.register_file.B
            checks.append([size, threshold, hit_pending.copy(), emu.register_file.A < threshold])
            hit_pending.clear()

        def force_miss(_):
            if trial.setup == 'accuracy' and read('hBattleTurn') == [int(trial.trainer)]:
                assert emu.register_file.B == 80
                emu.register_file.A = 99

        def draw(_):
            sp = emu.register_file.SP
            parent = int.from_bytes(bytes(mem[sp + 2:sp + 4]), 'little')
            if record_accuracy and parent in (accuracy_caller, affection_caller):
                assert read('hBattleTurn') == [int(trial.trainer)]
                size = 10 if parent == affection_caller else 100
                assert emu.register_file.B == size and emu.register_file.C == (250 if size == 10 else 200)
                emu.register_file.A = trial.sequence(size)[len(hit_pending)]
                hit_pending.append(emu.register_file.A)
                return
            if damage_variation and parent == damage_caller:
                assert emu.register_file.B == 16 and emu.register_file.C == 240
                if not damage_pending:
                    original[:] = [word('wCurDamage')]
                emu.register_file.A = cases.inputs(trial)[len(variation)][len(damage_pending)]
                damage_pending.append(emu.register_file.A)
                return
            if parent != caller:
                return
            assert emu.register_file.B == 24 and emu.register_file.C == 240
            emu.register_file.A = trial.inputs[len(draws)][len(pending)]
            pending.append(emu.register_file.A)

        def compared(_):
            assert pending and emu.register_file.A == pending[-1] % 24
            draws.append([emu.register_file.B, pending.copy(), emu.register_file.A < emu.register_file.B])
            pending.clear()

        def selected(_):
            order.append(read('hBattleTurn')[0])
            if order[-1] != int(trial.trainer):
                if binding:
                    before[:] = [*binding_state(), cases.target_hp(trial) - word(target + 'HP')]
                return
            assert read('wCurEnemyMove' if trial.trainer else 'wCurPlayerMove') == [move]
            if damage_variation:
                attack, defense, user_type, foe_type, hp = cases.parameters(trial)
                # Stantler can lower Attack on entry. Compare neutral stat stages on both sides.
                for prefix in (side, other):
                    put(prefix + 'StatLevels', *([7] * 7))
                put(active + 'Type1', types[user_type], types[user_type])
                put(target + 'Type1', types[foe_type], types[trial.defenses[1]] if ground else types[foe_type])
                for stat in ('Attack', 'SpAtk'):
                    put(active + stat, 0, attack)
                for stat in ('Defense', 'SpDef'):
                    put(target + stat, 0, defense)
                put(active + 'HP', 0, hp)
                put(active + 'MaxHP', 0, 150)
                target_hp = cases.target_hp(trial)
                initial_hp = cases.initial_hp(trial) if absorption else target_hp
                put(target + 'HP', initial_hp >> 8, initial_hp & 255)
                if absorption and trial.setup == 'capped':
                    put(other + 'SpeLevel', 13)
                    put(other + 'SAtkLevel', 13)
                if fire_grass:
                    put(other + 'AtkLevel', 7 + {'attack_plus_five': 5, 'attack_capped': 6}.get(trial.setup, 0))
                    if trial.setup == 'powered':
                        put(other + 'SubStatus1', read(other + 'SubStatus1')[0] | 0x40)
                put(target + 'MaxHP', target_hp >> 8, target_hp & 255)
            else:
                put(target + 'Type1', *([types['GHOST' if trial.setup == 'immune' else 'WATER']] * 2))
            if screens:
                put(target + 'SpDef', 0, screen_attacks.SPECIAL_DEFENSE)
                put(side + 'Screens', screen_attacks.OWN)
                put(other + 'Screens', trial.screens)
            if record_accuracy:
                put(side + 'AccLevel', 7 + trial.stage)
                put(other + 'EvaLevel', 7)
            else:
                put(side + 'AccLevel', 7 if trial.setup == 'accuracy' else 13)
            if trial.setup in ('flying', 'sub_flying', 'underground'):
                bit = 0x20 if trial.setup == 'underground' else 0x40
                put(other + 'SubStatus3', read(other + 'SubStatus3')[0] | bit)
            if trial.focus:
                put(side + 'SubStatus4', read(side + 'SubStatus4')[0] | 4)
            if trial.setup in ('protect', 'protect_immune', 'sub_protect'):
                put(other + 'SubStatus1', read(other + 'SubStatus1')[0] | 4)
            if trial.setup == 'flinch':
                put(side + 'SubStatus4', read(side + 'SubStatus4')[0] | 0x20)
            if binding and trial.prior:
                put(other + 'WrapCount', trial.prior)
                put(other + 'TrappingMove', moves[trial.prior_move])
            if substitutes or trial.setup == 'substitute' or (absorption and trial.setup.startswith('sub')) or (binding and trial.sub_hp):
                put(other + 'SubStatus4', read(other + 'SubStatus4')[0] | 0x10)
                put(other + 'SubstituteHP', 0, trial.sub_hp if binding or substitutes else 100)

        def strike(_):
            assert read('hBattleTurn') == [int(trial.trainer)]
            critical.append(bool(read('wMoveHitState')[0] & 1))

        def message(_):
            nonlocal policy_speed
            if substitutes:
                text = emu.register_file.HL
                if text == labels['SubTookDamageText'][1]:
                    assert read('hBattleTurn') == [int(trial.trainer)] and read(other + 'SubStatus4')[0] & 0x10
                    sub_events.append([len(damage), 'took damage', word(other + 'SubstituteHP')])
                elif text == labels['SubFadedText'][1]:
                    assert read('hBattleTurn') == [int(trial.trainer)] and not read(other + 'SubStatus4')[0] & 0x10
                    sub_events.append([len(damage), 'faded', 0])
                elif text == labels['HitNTimesText'][1]:
                    assert read('hBattleTurn') == [int(trial.trainer)]
                    sub_events.append([len(damage), 'hit count', read('wItemQuantityChangeBuffer')[0]])
            if screens and trial.move == 'BRICK_BREAK' and emu.register_file.HL == labels['CriticalHitText'][1]:
                ground_messages.append(screen_attacks.CRITICAL)
            if emu.register_file.HL in ground_text:
                label = ground_text[emu.register_file.HL]
                defender = label in (ground_accuracy.PLAYER_EVADED, ground_accuracy.TRAINER_EVADED,
                                     elemental_absorption.HEALED, elemental_absorption.HP_FULL, elemental_absorption.FIRE_POWERED)
                assert read('hBattleTurn') == [int(trial.trainer != defender)]
                ground_messages.append(label)
                if attack_catalog and label == ground_accuracy.POLICY:
                    policy_speed = read(side + 'SpeLevel')[0] - 7
            if (fire_grass and emu.register_file.HL == labels['StatRoseText'][1]
                    and read('hBattleTurn') == [int(not trial.trainer)] and trial.target_ability == 'SAP_SIPPER'):
                assert read('wChangedStat')[0] & 15 == 0  # Attack
                ground_messages.append(elemental_absorption.ATTACK_ROSE)
            if (magnitude or ground) and emu.register_file.HL == labels['MagnitudeText'][1]:
                assert len(strength[-1]) == 4
                strength[-1].append(read('wTypeMatchup')[0])
            if emu.register_file.HL in (labels['CriticalHitText'][1], labels['AffectionCriticalText'][1]):
                messages.append(emu.register_file.HL)

        def hidden_type(_):
            if trial.move == 'HIDDEN_POWER' and read('hBattleTurn') == [int(trial.trainer)]:
                kind = read(side + 'MoveStructType')[0]
                move_types.append(type_names[kind])

        def ability_overlay(_):
            if emu.register_file.B == abilities.index('LEVITATE'):
                assert read('hBattleTurn') == [int(not trial.trainer)]
                ground_messages.append('Levitate')
            elif (ground_checks and emu.register_file.B == abilities.index(trial.target_ability)
                  and (trial.target_ability in ground_accuracy.ABSORBERS
                       or (bulletproof and trial.target_ability == 'BULLETPROOF')
                       or (soundproof and trial.target_ability == 'SOUNDPROOF'))):
                assert read('hBattleTurn') == [int(not trial.trainer)]
                if absorption:
                    early_sound = soundproof and trial.actor_ability != 'PRANKSTER'
                    assert len(draws) == (0 if early_sound else 1) and not variation
                ground_messages.append(cases.GROUND_MESSAGES[9])

        result = {}
        type_names = {value: name for name, value in types.items()}
        with ExitStack() as hooks:
            hooks.enter_context(observe('BattleRandomRange.loop2', after_call('BattleRandomRange.loop2', origin, [0xb9]), draw))
            hooks.enter_context(observe(command, compare, compared))
            if magnitude or ground:
                cmd = 'BattleCommand_getmagnitude'
                hooks.enter_context(observe(cmd, after_call(cmd, origin, [0x47]), strength_byte))  # ld b, a
                hooks.enter_context(observe(cmd + '.ok', 1, strength_power))  # after ld d, [hl]
            if binding:
                cmd = 'BattleCommand_traptarget.got_trap'
                hooks.enter_context(observe(cmd, after_call(cmd, origin, [0xe6, 1]), binding_byte))
            if record_accuracy:
                hooks.enter_context(observe(accuracy, accuracy_offset, lambda _: hit_result(100)))
                hooks.enter_context(observe(affection, affection_offset, lambda _: hit_result(10)))
                if hit_checks:
                    hooks.enter_context(observe('BattleCommand_applydamage', 0, applied))
            else:
                hooks.enter_context(observe(accuracy, accuracy_offset, force_miss))
            # Sample after the move lookup. At the entrance PyBoy can observe
            # the same unexecuted instruction on both sides of a frame boundary.
            selected_offset = after_call('CheckTurn', labels['GetBattleVar'][1], [0xa7]) if attack_catalog else 0
            hooks.enter_context(observe('CheckTurn', selected_offset, selected))
            hooks.enter_context(observe('BattleCommand_criticaltext', 0, strike))
            hooks.enter_context(observe('StdBattleTextbox', 0, message))
            if ground_checks:
                hooks.enter_context(observe('BattleCommand_stab', 0, hidden_type))
            if ground:
                hooks.enter_context(observe('PerformAbilityGFX', 0, ability_overlay))
            if damage_variation:
                # Observe the RET immediately after the release stores both damage bytes.
                bank, end = labels['BattleCommand_checkhit']
                assert list(mem[bank, end-2:end]) == [0x77, 0xc9]
                hooks.enter_context(observe('BattleCommand_checkhit', -1, varied))
                hooks.enter_context(observe('BattleCommand_applydamage', 0, applied))
            for name, trials in cases.groups():
                rows = []
                for key, trial in trials:
                    snap = menus[trial.trainer, True]
                    snap.seek(0)
                    emu.load_state(snap)
                    side, other = ('wEnemy', 'wPlayer') if trial.trainer else ('wPlayer', 'wEnemy')
                    active, target = ('wEnemyMon', 'wBattleMon') if trial.trainer else ('wBattleMon', 'wEnemyMon')
                    party, foe = ('wOTPartyMon1', 'wPartyMon1') if trial.trainer else ('wPartyMon1', 'wOTPartyMon1')
                    move = critical_rolls.MOVES[trial.move]['source_id']
                    if ground:
                        put('wBattleType', 10 if trial.inverse else 0)
                    for prefix in (active, party):
                        put(prefix + 'Moves', move, 0, 0, 0)
                        put(prefix + 'PP', 10, 0, 0, 0)
                        put(prefix + 'Item', items[trial.item])
                        if ground and trial.move == 'HIDDEN_POWER':
                            # HP/Attack, Defense/Speed and Sp. Atk/Sp. Def occupy successive nibbles.
                            dvs = [(trial.dv_bits >> i) & 1 for i in range(6)]
                            put(prefix + 'DVs', *(high << 4 | low for high, low in zip(dvs[::2], dvs[1::2])))
                    for prefix in (target, foe):
                        put(prefix + 'Item', items[trial.target_item] if binding or ground else 0)
                        put(prefix + 'PP', 10, 0, 0, 0)
                    if trial.trainer:
                        put('wCurEnemyMove', move)
                    put('wInitialOptions', 0x82 | (0x20 if trial.affection else 0))
                    put(party + 'Happiness', 0 if hit_checks or ground_checks else {'below': 254, 'zero_power': 0}.get(trial.setup, 255))
                    put(foe + 'Happiness', trial.target_friendship if hit_checks or ground_checks else 0)
                    put(active + 'Attack', 0, 1)
                    put(active + 'SpAtk', 0, 1)
                    put(side + 'Ability', abilities.index(trial.actor_ability))
                    put(other + 'Ability', abilities.index(trial.target_ability))
                    hp = read(target + 'HP', 2)
                    order, draws, pending, critical, messages = [], [], [], [], []
                    damage, variation, damage_pending, original = [], [], [], []
                    checks, hit_pending, strength = [], [], []
                    policy_speed = 0
                    sub_events = []
                    bind_draws, before, ground_messages, move_types = [], [], [], []
                    stop('BattleTurn')
                    assert not pending and order == [int(trial.trainer), int(not trial.trainer)], (key, order, pending)
                    if ground:
                        assert not damage_pending
                        row = dict(hits=damage,
                                   messages=ground_messages, pp=[read(active + 'PP')[0], read(target + 'PP')[0]],
                                   user_item=item_names[read(active + 'Item')[0]],
                                   target_item=item_names[read(target + 'Item')[0]])
                        if absorption:
                            row.update(target_hp=word(target + 'HP'), target_stages=[
                                read(other + label)[0] - 7 for label in ('SpeLevel', 'SAtkLevel')])
                        else:
                            row['hp_lost'] = cases.target_hp(trial) - word(target + 'HP')
                        if fire_grass:
                            row.update(actor_hp=word(active + 'HP'), attack_stage=read(other + 'AtkLevel')[0] - 7,
                                       flash_fire=bool(read(other + 'SubStatus1')[0] & 0x40),
                                       rampage=bool(read(side + 'SubStatus3')[0] & 2))
                        if water or fire_grass or bulletproof or soundproof:
                            row['substitute_hp'] = word(other + 'SubstituteHP') if read(other + 'SubStatus4')[0] & 0x10 else 0
                            row['trapped'] = bool(read(other + 'WrapCount')[0])
                        if screens:
                            assert len(critical) == len(damage) and sum(critical) == len(messages)
                            row.update(landed_crits=[i for i, flag in enumerate(critical, 1) if flag],
                                       own_screens=screen_turns(side), target_screens=screen_turns(other))
                        if substitutes:
                            row.update(sub_events=sub_events, actor_hp=word(active + 'HP'),
                                       substitute_hp=word(other + 'SubstituteHP') if read(other + 'SubStatus4')[0] & 0x10 else 0)
                        if ground_checks:
                            assert not hit_pending
                            if trial.move == 'HIDDEN_POWER':
                                row['hidden_type'], = move_types
                            row.update(checks=checks, critical=draws, variation=variation)
                            if attack_catalog:
                                row['policy_speed'] = policy_speed
                            else:
                                row['speed'] = read(side + 'SpeLevel')[0] - 7
                            if not (absorption or attack_catalog):
                                row['magnitude'] = strength
                        assert row == cases.expected(trial), (name, key, row, cases.expected(trial))
                        rows.append((key, row))
                        continue
                    if hit_checks:
                        assert not hit_pending
                        row = dict(checks=checks, critical=len(draws), strikes=len(damage), hurt=read(target + 'HP', 2) < hp,
                                   pp=[read(active + 'PP')[0], read(target + 'PP')[0]])
                        if trial.item == 'BLUNDER_POLICY':
                            row.update(consumed=read(active + 'Item') == [0], speed=read(side + 'SpeLevel')[0] - 7)
                        assert row == cases.expected(trial), (key, trial, row, cases.expected(trial))
                        rows.append((key, row))
                        continue
                    if damage_variation:
                        assert not damage_pending
                        sub = 100 - word(other + 'SubstituteHP') if trial.setup == 'substitute' else 0
                        row = dict(critical=draws, messages=len(messages), counter=read('wCriticalCount')[0],
                                   variation=variation, damage=damage,
                                   target=cases.target_hp(trial) - word(target + 'HP'),
                                   substitute=sub, pp=[read(active + 'PP')[0], read(target + 'PP')[0]])
                        if binding:
                            assert not hit_pending
                            if trial.sub_hp:
                                remains = read(other + 'SubStatus4')[0] & 0x10
                                row['substitute'] = trial.sub_hp - (word(other + 'SubstituteHP') if remains else 0)
                            row.update(checks=checks, draws=bind_draws, before=before, after=binding_state())
                        if magnitude:
                            assert not hit_pending
                            row.update(checks=checks, magnitude=strength)
                        cases.check(trial, row)
                        rows.append((key, row))
                        continue
                    hit = 'target' if read(target + 'HP', 2) < hp else 'miss'
                    if trial.setup == 'substitute':
                        assert hit == 'miss' and read(other + 'SubstituteHP', 2) < [0, 100]
                        hit = 'sub'
                    row = dict(draws=draws, critical=critical, messages=len(messages), counter=read('wCriticalCount')[0],
                               hit=hit, actor_pp=read(active + 'PP')[0], target_pp=read(target + 'PP')[0])
                    assert row == critical_rolls.expected(trial), (key, trial, row, critical_rolls.expected(trial))
                    rows.append((key, row))
                result[name] = cases.pack(name, rows)
                print(f'Recorded {len(rows)} cartridge turns for {cases.__name__}/{name}.', flush=True)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, groups=result)

    def multihit_record():
        menus = action_menus('SCRATCH', initial_status=0)
        start = 'BattleCommand_startloop'
        origin, ranged = labels['BattleRandom'][1], labels['BattleRandomRange'][1]
        dice_offset = after_call(start, origin, [0xe6, 1])
        caller = labels[start][1] + after_call(start, ranged, [0xfe, 4])

        def draw(_):
            sp = emu.register_file.SP
            if int.from_bytes(bytes(mem[sp + 2:sp + 4]), 'little') != caller:
                return
            assert emu.register_file.B == 6 and emu.register_file.C == 252 and not trial.dice
            emu.register_file.A = trial.inputs[len(draws)]
            draws.append(emu.register_file.A)

        def dice(_):
            assert trial.dice and not draws
            emu.register_file.A = trial.byte
            draws.append(emu.register_file.A)

        def selected(_):
            order.append(read('hBattleTurn')[0])
            if order[-1] != int(trial.trainer):
                return
            assert read('wCurEnemyMove' if trial.trainer else 'wCurPlayerMove') == [move]
            put(target + 'Type1', types[trial.target_type], types[trial.target_type])
            put(side + 'AccLevel', 13)
            if trial.setup.startswith('protect'):
                put(other + 'SubStatus1', read(other + 'SubStatus1')[0] | 4)
            if trial.setup == 'flinch':
                put(side + 'SubStatus4', read(side + 'SubStatus4')[0] | 0x20)

        def planned(_):
            assert read('hBattleTurn') == [int(trial.trainer)] and not counts
            counts.append(emu.register_file.A)

        def strike(_):
            if read('hBattleTurn') == [int(trial.trainer)]:
                hp.append(read(target + 'HP', 2))

        def message(_):
            messages.append(read('wItemQuantityChangeBuffer')[0])

        result = {}
        with ExitStack() as hooks:
            hooks.enter_context(observe('BattleRandomRange.loop2', after_call('BattleRandomRange.loop2', origin, [0xb9]), draw))
            hooks.enter_context(observe(start, dice_offset, dice))
            hooks.enter_context(observe(start + '.got_count', 0, planned))
            hooks.enter_context(observe('BattleCommand_posthiteffects', 0, strike))
            hooks.enter_context(observe('BattleCommand_endloop.got_hit_n_times_text', 0, message))
            hooks.enter_context(observe('CheckTurn', 0, selected))
            for name, trials in multihit_counts.groups():
                rows = []
                for key, trial in trials:
                    snap = menus[trial.trainer, True]
                    snap.seek(0)
                    emu.load_state(snap)
                    side, other = ('wEnemy', 'wPlayer') if trial.trainer else ('wPlayer', 'wEnemy')
                    active, target = ('wEnemyMon', 'wBattleMon') if trial.trainer else ('wBattleMon', 'wEnemyMon')
                    party, foe = ('wOTPartyMon1', 'wPartyMon1') if trial.trainer else ('wPartyMon1', 'wOTPartyMon1')
                    move = multihit_counts.MOVES[trial.move]['source_id']
                    for prefix in (active, party):
                        put(prefix + 'Moves', move, 0, 0, 0)
                        put(prefix + 'PP', 10, 0, 0, 0)
                        put(prefix + 'Item', items['LOADED_DICE'] if trial.dice else 0)
                    for prefix in (target, foe):
                        put(prefix + 'Item', 0)
                        put(prefix + 'PP', 10, 0, 0, 0)
                    if trial.trainer:
                        put('wCurEnemyMove', move)
                    put(active + 'Attack', 0, 1)
                    put(side + 'Ability', abilities.index('SKILL_LINK' if trial.skill else 'NO_GUARD'))
                    put(other + 'Ability', abilities.index('UNNERVE' if trial.setup == 'unnerve' else 'BATTLE_ARMOR'))
                    order, draws, counts, messages, hp = [], [], [], [], [read(target + 'HP', 2)]
                    stop('BattleTurn')
                    assert order == [int(trial.trainer), int(not trial.trainer)], (key, order)
                    assert len(messages) <= 1 and hp[-1] == read(target + 'HP', 2) and any(hp[-1]), (key, hp, messages)
                    assert all(a > b for a, b in zip(hp, hp[1:])), (key, hp)
                    row = dict(draws=draws, planned=counts[0] if counts else 0, strikes=len(hp) - 1,
                               message=messages[0] if messages else 0, actor_pp=read(active + 'PP')[0],
                               target_pp=read(target + 'PP')[0])
                    assert row == multihit_counts.expected(trial), (key, trial, row, multihit_counts.expected(trial))
                    rows.append((key, row))
                result[name] = multihit_counts.pack(name, rows)
                print(f'Recorded {len(rows)} cartridge hit counts for {name}.', flush=True)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, groups=result)

    def post_hit_flinch_record():
        menus = action_menus('SCRATCH', initial_status=0)
        origin, ranged = labels['BattleRandom'][1], labels['BattleRandomRange'][1]
        command = 'BattleCommand_posthiteffects.no_serene_grace'
        compare_offset = after_call(command, ranged, [0xb9])
        caller = labels[command][1] + compare_offset
        finish = 'BattleCommand_posthiteffects.do_flinch_up'
        bank, addr = labels[finish]
        flinch = labels['BattleCommand_posthiteffects.flinch_up'][1]
        assert bytes(mem[bank, addr:addr + 3]) == bytes([0xcc, flinch & 255, flinch >> 8])

        def draw(_):
            sp = emu.register_file.SP
            if int.from_bytes(bytes(mem[sp + 2:sp + 4]), 'little') != caller:
                return
            assert emu.register_file.B == 100 and emu.register_file.C == 200
            assert read('hBattleTurn') == [int(trial.trainer)]
            emu.register_file.A = trial.rolls[len(draws)][len(pending)]
            pending.append(emu.register_file.A)

        def compare(_):
            assert pending and emu.register_file.A == pending[-1] % 100
            draws.append([emu.register_file.C, pending.copy(), False])
            pending.clear()

        def applied(_):
            assert draws and not draws[-1][2], (key, draws)
            draws[-1][2] = True

        def selected(_):
            order.append(read('hBattleTurn')[0])
            if order[-1] != int(trial.trainer):
                return
            assert read('wCurEnemyMove' if trial.trainer else 'wCurPlayerMove') == [post_hit_flinch.HITS[trial.move]['source_id']]
            put(target + 'Type1', types['WATER'], types['WATER'])
            put(side + 'AccLevel', 13)
            if trial.setup == 'protect':
                put(other + 'SubStatus1', read(other + 'SubStatus1')[0] | 4)
            if trial.sub_hp:
                put(other + 'SubStatus4', read(other + 'SubStatus4')[0] | 0x10)
                put(other + 'SubstituteHP', 0, trial.sub_hp)

        result = {}
        with ExitStack() as hooks:
            hooks.enter_context(observe('BattleRandomRange.loop2', after_call('BattleRandomRange.loop2', origin, [0xb9]), draw))
            hooks.enter_context(observe(command, compare_offset, compare))
            hooks.enter_context(observe('FlinchTarget', 0, applied))
            hooks.enter_context(observe('CheckTurn', 0, selected))
            for name, trials in post_hit_flinch.groups():
                rows = []
                for key, trial in trials:
                    snap = menus[trial.trainer, trial.setup != 'late']
                    snap.seek(0)
                    emu.load_state(snap)
                    side, other = ('wEnemy', 'wPlayer') if trial.trainer else ('wPlayer', 'wEnemy')
                    active, target = ('wEnemyMon', 'wBattleMon') if trial.trainer else ('wBattleMon', 'wEnemyMon')
                    party, foe = ('wOTPartyMon1', 'wPartyMon1') if trial.trainer else ('wPartyMon1', 'wOTPartyMon1')
                    for prefix in (active, party):
                        put(prefix + 'Moves', post_hit_flinch.HITS[trial.move]['source_id'], 0, 0, 0)
                        put(prefix + 'PP', 10, 0, 0, 0)
                        put(prefix + 'Item', items[trial.actor_item] if trial.actor_item else 0)
                        if trial.setup == 'attacker_ko':
                            put(prefix + 'HP', 0, 1)
                    for prefix in (target, foe):
                        put(prefix + 'Item', items[trial.target_item] if trial.target_item else 0)
                        put(prefix + 'PP', 10, 0, 0, 0)
                        if trial.setup == 'target_ko':
                            put(prefix + 'HP', 0, 1)
                    if trial.trainer:
                        put('wCurEnemyMove', post_hit_flinch.HITS[trial.move]['source_id'])
                    put(active + 'Attack', 0, 1)
                    put(active + 'SpAtk', 0, 1)
                    put(side + 'Ability', abilities.index(trial.actor_ability))
                    put(other + 'Ability', abilities.index(trial.target_ability))
                    hp, own_hp = read(target + 'HP', 2), read(active + 'HP', 2)
                    order, pending, draws = [], [], []
                    if trial.knockout:
                        # The conditional call has returned. Observe the flag before
                        # replacement or battle termination erases the evidence.
                        with breakpoint(finish, 3):
                            run_to(finish, 3400, advance_text=True, offset=3)
                    else:
                        stop('BattleTurn')
                    first = int(trial.trainer) ^ (trial.setup == 'late')
                    assert not pending and order == ([first] if trial.knockout else [first, 1-first]), (key, order, pending)
                    assert any(read(active + 'HP', 2)) == (trial.setup != 'attacker_ko')
                    assert any(read(target + 'HP', 2)) == (trial.setup != 'target_ko')
                    hit = 'target' if read(target + 'HP', 2) < hp else 'miss'
                    if trial.sub_hp and hit == 'miss':
                        intact = bool(read(other + 'SubStatus4')[0] & 0x10)
                        assert intact == (trial.setup != 'broken')
                        assert not intact or read(other + 'SubstituteHP', 2) < [0, trial.sub_hp]
                        hit = 'sub'
                    row = dict(draws=draws, hit=hit, actor_pp=read(active + 'PP')[0], target_pp=read(target + 'PP')[0],
                               speed=read(other + 'SpeLevel')[0] - 7, recoil=read(active + 'HP', 2) < own_hp,
                               pending=bool(read(other + 'SubStatus4')[0] & 0x20))
                    assert row == post_hit_flinch.expected(trial), (key, trial, row, post_hit_flinch.expected(trial))
                    rows.append((key, row))
                result[name] = post_hit_flinch.pack(name, rows)
                print(f'Recorded {len(rows)} cartridge flinch checks for {name}.', flush=True)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, groups=result)

    def hit_ability_record():
        menus = action_menus('SCRATCH', initial_status=0)
        origin, ranged = labels['BattleRandom'][1], labels['BattleRandomRange'][1]
        # BattleRandomRange has saved BC above the caller's return address.
        callers = {labels[label][1] + after_call(label, ranged, [0xfe, 3])
                   for label in ('_AfflictStatusAbility.enemy_ability', 'CuteCharmAbility', 'CursedBodyAbility')}
        sleep = labels['_AfflictStatusAbility'][1] + after_call('_AfflictStatusAbility', ranged, [0x3c])

        def roll(_):
            sp = emu.register_file.SP
            caller = int.from_bytes(bytes(mem[sp + 2:sp + 4]), 'little')
            if caller == sleep:
                assert emu.register_file.B == 3 and emu.register_file.C == 255
                emu.register_file.A = 1
                draws.append(['sleep', 1])
            elif caller in callers:
                assert emu.register_file.B == 10 and emu.register_file.C == 250
                owner = 'wEnemy' if read('hBattleTurn')[0] else 'wPlayer'
                ability = abilities[read(owner + 'Ability')[0]]
                if ability == 'POISON_TOUCH' and trial.setup.startswith('both'):
                    byte = 3 if trial.setup == 'both_fail_first' else 2
                else:
                    byte = trial.rolls[sum(name == ability for name, _ in draws)]
                emu.register_file.A = byte
                draws.append([ability, byte])

        def choice(_):
            emu.register_file.A = trial.spore
            draws.append(['choice', trial.spore])

        def selected(_):
            order.append(read('hBattleTurn')[0])
            if order[-1] != int(trial.trainer):
                return
            assert read('wCurEnemyMove' if trial.trainer else 'wCurPlayerMove') == [moves[trial.move]]
            if trial.setup == 'knockout':
                put(target + 'HP', 0, 1)
            recipient = target if trial.ability == 'POISON_TOUCH' else active
            put(recipient + 'Type1', types[trial.immune_type], types[trial.immune_type])
            if trial.setup == 'protect':
                put(other + 'SubStatus1', read(other + 'SubStatus1')[0] | 4)
            if trial.setup in ('substitute', 'broken'):
                put(other + 'SubStatus4', read(other + 'SubStatus4')[0] | 0x10)
                put(other + 'SubstituteHP', 0, 1 if trial.setup == 'broken' else 100)

        result = {}
        with ExitStack() as hooks:
            hooks.enter_context(observe('BattleRandomRange.loop2', after_call('BattleRandomRange.loop2', origin, [0xb9]), roll))
            hooks.enter_context(observe('EffectSporeAbility', after_call('EffectSporeAbility', origin, [0xfe, 85]), choice))
            hooks.enter_context(observe('CheckTurn', 0, selected))
            for name, cases in hit_abilities.groups():
                rows = []
                for key, trial in cases:
                    snap = menus[trial.trainer, False]
                    snap.seek(0)
                    emu.load_state(snap)
                    side, other = ('wEnemy', 'wPlayer') if trial.trainer else ('wPlayer', 'wEnemy')
                    active, target = ('wEnemyMon', 'wBattleMon') if trial.trainer else ('wBattleMon', 'wEnemyMon')
                    party, foe = ('wOTPartyMon1', 'wPartyMon1') if trial.trainer else ('wPartyMon1', 'wOTPartyMon1')
                    for prefix in (active, party):
                        put(prefix + 'Moves', moves[trial.move], 0, 0, 0)
                        put(prefix + 'PP', 1 if trial.setup == 'last_pp' else 10, 0, 0, 0)
                        put(prefix + 'Item', {'pads': items['PROTECT_PADS'], 'goggles': items['SAFE_GOGGLES']}.get(trial.setup, 0))
                    for prefix in (target, foe):
                        put(prefix + 'Item', 0)
                        if trial.setup != 'same_gender':
                            put(prefix + 'Gender', read(prefix + 'Gender')[0] | 0x80)
                    if trial.trainer:
                        put('wCurEnemyMove', moves[trial.move])
                    put(active + 'Attack', 0, 1)
                    put(active + 'SpAtk', 0, 1)
                    put(side + 'Ability', abilities.index(trial.user))
                    put(other + 'Ability', abilities.index(trial.target))
                    hp = read(target + 'HP', 2)
                    order, draws = [], []
                    # A knockout can enter a replacement menu or end the battle.
                    # Observe both abilities before the release processes that exit.
                    stop('BattleCommand_posthiteffects.defrost_done' if trial.setup == 'knockout' else 'BattleTurn')
                    assert order == [1 - int(trial.trainer), int(trial.trainer)] and read('wCurOTMon') == [0]
                    hit = 'target' if read(target + 'HP', 2) < hp else 'miss'
                    if trial.setup == 'knockout':
                        assert not any(read(target + 'HP', 2))
                        hit = 'knockout'
                    if trial.setup in ('broken', 'substitute'):
                        intact = bool(read(other + 'SubStatus4')[0] & 0x10)
                        assert hit == 'miss' and intact == (trial.setup == 'substitute')
                        assert not intact or read(other + 'SubstituteHP', 2) < [0, 100]
                        hit = 'sub'
                    row = dict(draws=draws, user=read(active + 'Status')[0], target=read(target + 'Status')[0],
                               attracted=bool(read(side + 'SubStatus1')[0] & 0x80),
                               disabled=bool(read(side + 'DisableCount')[0] & 15), pp=read(active + 'PP')[0], hit=hit)
                    assert row == hit_abilities.expected(trial), (name, key, trial, row, hit_abilities.expected(trial))
                    rows.append((key, row))
                result[name] = hit_abilities.pack(name, rows)
                print(f'Recorded {len(rows)} cartridge turns for {name}.', flush=True)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, groups=result)

    def secondary_chance_record():
        groups = list(secondary_chance.groups())
        menus = action_menus('TACKLE', initial_status=0)

        def selected(_):
            order.append(read('hBattleTurn')[0])
            if order[-1] != int(trial.trainer):
                return
            assert read('wCurEnemyMove' if trial.trainer else 'wCurPlayerMove') == [trial.move.number], (key, order)
            # The target has used Splash. Start with Water unless this trial
            # checks a type immunity before the status or damage step.
            target_type = 'WATER'
            if trial.setup == 'type_immune':
                target_type = ('ELECTRIC', 'ICE', 'FIRE')[status_index]
            if trial.setup == 'ghost':
                target_type = 'GHOST'
            put(target + 'Type1', types[target_type], types[target_type])
            if trial.setup == 'protect':
                put(other + 'SubStatus1', read(other + 'SubStatus1')[0] | 4)
            if trial.setup == 'frozen':
                put(target + 'Status', 0x20)
            if trial.setup in ('substitute', 'broken'):
                put(other + 'SubStatus4', read(other + 'SubStatus4')[0] | 0x10)
                put(other + 'SubstituteHP', 0, sub_hp)
            if trial.setup == 'safeguard':
                put(other + 'Guards', 5)

        def begin(is_self):
            def observe_command(_):
                assert read('hBattleTurn') == [int(trial.trainer)] and is_self == trial.move.affects_user
                assert read(side + 'MoveStructEffectChance') == [trial.move.chance], key
                calls.append('start')
            return observe_command

        def tri_start(_):
            if trial.status_rolls:
                assert calls == ['start', 'end'] and read('hBattleTurn') == [int(trial.trainer)]
                calls.append('tri')

        def tri_branch(status):
            def branch(_):
                if trial.status_rolls:
                    assert calls == ['start', 'end', 'tri'] and status_rolls, (key, calls)
                    calls.append('branch')
                    choices.append(status)
            return branch

        def draw(_):
            if calls == ['start']:
                assert emu.register_file.B == 100 and emu.register_file.C == 200 and len(rolls) < len(trial.rolls)
                emu.register_file.A = trial.rolls[len(rolls)]
                rolls.append(emu.register_file.A)
            elif calls == ['start', 'end', 'tri']:
                assert emu.register_file.B == 3 and emu.register_file.C == 255
                emu.register_file.A = trial.status_rolls[len(status_rolls)]
                status_rolls.append(emu.register_file.A)

        def compare(_):
            assert calls == ['start'] and emu.register_file.A == rolls[-1] % 100
            thresholds.append(emu.register_file.B)

        def finish(_):
            calls.append('end')
            passed.append(read('wEffectFailed') == [0])

        result = {}
        with ExitStack() as hooks:
            for label, callback in [('CheckTurn', selected), ('BattleCommand_effectchance', begin(False)),
                                    ('BattleCommand_selfeffectchance', begin(True)), ('EffectChanceEnd', finish),
                                    ('BattleCommand_tristatuschance', tri_start),
                                    ('BattleCommand_paralyzetarget', tri_branch('paralysis')),
                                    ('BattleCommand_freezetarget', tri_branch('freeze')),
                                    ('BurnTarget', tri_branch('burn'))]:
                hooks.enter_context(observe(label, 0, callback))
            for label, routine, opcode, callback in [
                    ('BattleRandomRange.loop2', 'BattleRandom', 0xb9, draw),
                    ('_CheckEffectChance.skip_serene_grace', 'BattleRandomRange', 0xb8, compare)]:
                bank, addr = labels[label]
                rng = labels[routine][1]
                code = bytes(mem[bank, addr:addr + 16])
                pattern = bytes([0xcd, rng & 255, rng >> 8, opcode])
                assert code.count(pattern) == 1, label
                hooks.enter_context(observe(label, code.index(pattern) + 3, callback))
            for name, cases in groups:
                rows = []
                for key, trial in cases:
                    snap = menus[trial.trainer, False]
                    snap.seek(0)
                    emu.load_state(snap)
                    side, other = ('wEnemy', 'wPlayer') if trial.trainer else ('wPlayer', 'wEnemy')
                    active, target = ('wEnemyMon', 'wBattleMon') if trial.trainer else ('wBattleMon', 'wEnemyMon')
                    party = 'wOTPartyMon1' if trial.trainer else 'wPartyMon1'
                    for prefix in (active, party):
                        put(prefix + 'Moves', trial.move.number, 0, 0, 0)
                        put(prefix + 'PP', 10, 0, 0, 0)
                    # The trainer chose slot one before the player's Fight menu.
                    # Keep that selection in sync before UpdateMoveData runs.
                    if trial.trainer:
                        put('wCurEnemyMove', trial.move.number)
                    put(active + 'Attack', 0, 1)
                    put(active + 'SpAtk', 0, 1)
                    user_ability, target_ability = 'NO_GUARD', 'REGENERATOR'
                    if trial.setup.startswith('grace_'):
                        user_ability, target_ability = 'SERENE_GRACE', 'NO_GUARD'
                    if trial.setup == 'sheer_force':
                        user_ability, target_ability = 'SHEER_FORCE', 'NO_GUARD'
                    if trial.setup == 'shield_dust':
                        target_ability = 'SHIELD_DUST'
                    status_index = trial.status_rolls[-1] % 3 if trial.status_rolls else None
                    if trial.setup == 'ability_immune':
                        target_ability = ('LIMBER', 'MAGMA_ARMOR', 'WATER_VEIL')[status_index]
                    if trial.setup == 'synchronize':
                        target_ability = 'SYNCHRONIZE'
                    put(side + 'Ability', abilities.index(user_ability))
                    put(other + 'Ability', abilities.index(target_ability))
                    put(target + 'Item', items['COVERT_CLOAK'] if trial.setup == 'covert_cloak' else 0)
                    hp = read(target + 'HP', 2)
                    sub_hp = 1 if trial.setup == 'broken' else 100
                    calls, rolls, thresholds, passed, order = [], [], [], [], []
                    status_rolls, choices = [], []
                    stop('BattleTurn')
                    assert order == [1 - int(trial.trainer), int(trial.trainer)], (name, key, order)
                    missed = trial.setup in ('ghost', 'protect')
                    commands = ['start', 'end'] if trial.move.chance and not missed else []
                    if trial.status_rolls and not missed:
                        commands.extend(('tri', 'branch'))
                    assert calls == commands, (key, calls)
                    assert len(passed) == bool(commands) and len(thresholds) == bool(rolls)
                    assert any(read(target + 'HP', 2)) and read('wCurOTMon') == [0]
                    hit = 'target' if read(target + 'HP', 2) < hp else 'sub'
                    if missed:
                        assert read(target + 'HP', 2) == hp
                        hit = 'miss'
                    if hit == 'sub':
                        # The release clears only the flag when a substitute breaks.
                        intact = bool(read(other + 'SubStatus4')[0] & 0x10)
                        assert ((trial.setup == 'broken' and not intact)
                                or (trial.setup == 'substitute' and intact
                                    and read(other + 'SubstituteHP', 2) < [0, sub_hp])), (name, key, intact)
                    row = dict(rolls=rolls, threshold=thresholds[0] if thresholds else 0,
                               passed=bool(passed and passed[0]), pp=read(active + 'PP')[0], hit=hit)
                    if trial.status_rolls:
                        statuses = {0: None, 0x10: 'burn', 0x20: 'freeze', 0x40: 'paralysis'}
                        row.update(status_rolls=status_rolls, choice=choices[0] if choices else None,
                                   target=statuses[read(target + 'Status')[0]], user=statuses[read(active + 'Status')[0]])
                    assert row == secondary_chance.expected(trial), (name, key, trial, row, secondary_chance.expected(trial))
                    rows.append((key, row))
                result[name] = secondary_chance.pack(name, rows)
                print(f'Recorded {len(rows)} secondary-effect turns for {name}.', flush=True)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, groups=result)

    def confusion_duration_record():
        groups = list(inflicted_confusion.groups())
        menus = {}
        for move, trainer, scenes in sorted({(t.move, t.trainer, t.scenes) for _, rows in groups for _, t in rows}):
            prepare_talk(move, trainer, 0, False, 'SLOWBRO', 'REGENERATOR', [moves[move], 0, 0, 0],
                         menu_only=True, initial_status=0, scenes=scenes)
            snap = io.BytesIO()
            emu.save_state(snap)
            menus[move, trainer, scenes] = snap

        text = {labels[label][1]: event for label, event in [
            ('BecameConfusedText', 'confused'), ('AlreadyConfusedText', 'already'),
            ('DoesntAffectText', 'unaffected'), ('SafeguardProtectText', 'safeguard')]}

        def actor():
            return read('hBattleTurn') == [int(trial.trainer)]

        def selected(_):
            order.append(read('hBattleTurn')[0])
            if actor():
                assert read('wCurEnemyMove' if trial.trainer else 'wCurPlayerMove') == [moves[trial.move]]
                # Insert guards after the target's Splash so it cannot spend a confusion turn.
                if trial.setup == 'already':
                    put(other + 'SubStatus3', read(other + 'SubStatus3')[0] | 0x80)
                    put(other + 'ConfuseCount', 4)
                if trial.setup in ('safeguard', 'guard_tempo'):
                    put(other + 'Guards', 5)
                if trial.setup in ('own_tempo', 'guard_tempo'):
                    put(other + 'Ability', abilities.index('OWN_TEMPO'))
                if trial.setup == 'shield_dust':
                    put(other + 'Ability', abilities.index('SHIELD_DUST'))
                if trial.setup == 'covert_cloak':
                    put(target + 'Item', items['COVERT_CLOAK'])

        def duration(_):
            assert actor()
            events.append(['duration', trial.byte])
            emu.register_file.A = trial.byte

        def secondary(_):
            if actor() and trial.move in inflicted_confusion.DAMAGING:
                emu.register_file.A = 99 if trial.setup == 'no_proc' else 0

        def used(_):
            if actor():
                events.append('used')

        def animated(_):
            anim = read('wFXAnimIDHi')[0] * 256 + read('wFXAnimIDLo')[0]
            if anim == 0x10e:
                events.append('animation')
            elif anim == moves[trial.move] and actor():
                events.append('move')

        def ability(_):
            if read(other + 'Ability') == [abilities.index('OWN_TEMPO')]:
                events.append('own_tempo')

        def textbox(_):
            event = text.get(emu.register_file.HL)
            if event:
                assert actor(), (key, event)
                events.append(event)

        result = {}
        with ExitStack() as hooks:
            for label, callback in [('CheckTurn', selected), ('DisplayUsedMoveText', used),
                                    ('StdBattleTextbox', textbox), ('RunBattleAnimScript', animated),
                                    ('ShowEnemyAbilityActivation', ability)]:
                hooks.enter_context(observe(label, 0, callback))
            # Supply inputs only at the returns from the two release RNG calls.
            for label, routine, suffix, callback in [
                    ('FinishConfusingTarget.got_confuse_count', 'BattleRandom', [0xe6, 3], duration),
                    ('_CheckEffectChance.skip_serene_grace', 'BattleRandomRange', [0xb8], secondary)]:
                bank, addr = labels[label]
                rng = labels[routine][1]
                code = bytes(mem[bank, addr:addr + 16])
                pattern = bytes([0xcd, rng & 255, rng >> 8, *suffix])
                assert code.count(pattern) == 1, label
                hooks.enter_context(observe(label, code.index(pattern) + 3, callback))
            for name, cases in groups:
                rows = []
                for key, trial in cases:
                    snap = menus[trial.move, trial.trainer, trial.scenes]
                    snap.seek(0)
                    emu.load_state(snap)
                    side, other = ('wEnemy', 'wPlayer') if trial.trainer else ('wPlayer', 'wEnemy')
                    active, target = ('wEnemyMon', 'wBattleMon') if trial.trainer else ('wBattleMon', 'wEnemyMon')
                    put(side + 'Ability', abilities.index('NO_GUARD'))
                    put(active + 'Attack', 0, 1)
                    put(active + 'SpAtk', 0, 1)
                    order, events = [], []
                    hp = read(target + 'HP', 2)
                    attack = read(other + 'AtkLevel')[0]
                    stop('BattleTurn')
                    assert order == [1 - int(trial.trainer), int(trial.trainer)], (name, key, order)
                    assert any(read(target + 'HP', 2)) and read('wCurOTMon') == [0]
                    timer = read(other + 'ConfuseCount')[0] if read(other + 'SubStatus3')[0] & 0x80 else 0
                    row = dict(events=events, confused=timer, pp=read(active + 'PP')[0],
                               hit=read(target + 'HP', 2) < hp, attack=read(other + 'AtkLevel')[0] - attack)
                    assert row == inflicted_confusion.expected(trial), (name, key, row, inflicted_confusion.expected(trial))
                    rows.append((key, row))
                result[name] = inflicted_confusion.pack(name, rows)
                print(f'Recorded {len(rows)} confusion turns for {name}.', flush=True)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, groups=result)

    def rampage_record():
        groups = list(rampage_turns.groups())
        menu_keys = {(t.move, t.scenes) for _, rows in groups for _, t in rows}
        menus = {key: action_menus(key[0], initial_status=0, scenes=key[1]) for key in sorted(menu_keys)}
        text = {labels[label][1]: event for label, event in [
            ('FlinchedText', 'flinch'), ('MustRechargeText', 'recharge'), ('FastAsleepText', 'sleep'),
            ('DisabledMoveText', 'disabled'), ('InfatuationText', 'attraction'),
            ('FullyParalyzedText', 'paralysis'), ('BecameConfusedDueToFatigueText', 'fatigue_text')]}

        def actor():
            return read('hBattleTurn') == [int(trial.trainer)]

        def selected(_):
            order.append(read('hBattleTurn')[0])
            if not actor():
                return
            assert read('wCurEnemyMove' if trial.trainer else 'wCurPlayerMove') == [moves[trial.move]]
            if trial.setup in ('complete', 'protected'):
                return
            # Apply the interrupted lock only after the menu and speed decision.
            put(side + 'RolloutCount', 2 if trial.setup.startswith('mid_') else 1)
            flags = read(side + 'SubStatus3')[0] | 2  # SUBSTATUS_RAMPAGE
            if trial.setup == 'recharge':
                flags |= 8
            elif trial.setup in ('sleep', 'mid_sleep'):
                put(active + 'Status', 3)
            elif trial.setup == 'disabled':
                put(side + 'DisableCount', 0x13)
            elif trial.setup == 'paralysis':
                put(active + 'Status', 0x40)
            elif trial.setup == 'attraction':
                put(side + 'SubStatus1', read(side + 'SubStatus1')[0] | 0x80)
            else:
                put(side + 'SubStatus4', read(side + 'SubStatus4')[0] | 0x20)
                if trial.setup == 'confused':
                    flags |= 0x80
                    put(side + 'ConfuseCount', 3)
                if trial.setup == 'substitute':
                    put(side + 'SubStatus4', read(side + 'SubStatus4')[0] | 0x10)
                    put(side + 'SubstituteHP', 0, 30)
            put(side + 'SubStatus3', flags)

        def draw(event):
            def supply(_):
                if actor():
                    byte = getattr(trial, event)
                    if event == 'length':
                        assert read(target + 'HP', 2) == before, (group, key, 'draw after damage')
                    events.append([event, byte])
                    emu.register_file.A = byte
            return supply

        def block(_):
            if actor():
                emu.register_file.A = 128 if trial.setup == 'attraction' else 0

        def used(_):
            if actor():
                events.append('used')

        def animated(_):
            if read('wFXAnimIDHi') == [1] and read('wFXAnimIDLo') == [0x0e]:
                events.append('animation')

        def textbox(_):
            event = text.get(emu.register_file.HL)
            if event:
                # Fatigue targets the user by temporarily reversing hBattleTurn.
                assert actor() == (event != 'fatigue_text'), (key, event)
                events.append(event)

        result = {}
        with ExitStack() as hooks:
            for label, callback in [('CheckTurn', selected), ('DisplayUsedMoveText', used),
                                    ('StdBattleTextbox', textbox), ('RunBattleAnimScript', animated)]:
                hooks.enter_context(observe(label, 0, callback))
            # Supply the byte immediately after BattleRandom, before the release's AND or CP.
            rng = labels['BattleRandom'][1]
            for label, op, arg, callback in [
                    ('BattleCommand_rampage', 0xe6, 1, draw('length')),
                    ('HandleRampage_ConfuseUser', 0xe6, 3, draw('fatigue')),
                    ('BattleCommand_checkturn.not_confused', 0xfe, 128, block),
                    ('BattleCommand_checkturn.not_disabled', 0xfe, 64, block)]:
                bank, addr = labels[label]
                code = bytes(mem[bank, addr:addr + 72])
                pattern = bytes([0xcd, rng & 255, rng >> 8, op, arg])
                assert code.count(pattern) == 1, label
                hooks.enter_context(observe(label, code.index(pattern) + 3, callback))
            for group, cases in groups:
                rows = []
                for key, trial in cases:
                    snap = menus[trial.move, trial.scenes][trial.trainer, trial.first]
                    snap.seek(0)
                    emu.load_state(snap)
                    side, other = ('wEnemy', 'wPlayer') if trial.trainer else ('wPlayer', 'wEnemy')
                    active, target = ('wEnemyMon', 'wBattleMon') if trial.trainer else ('wBattleMon', 'wEnemyMon')
                    # Keep both sides alive through all three attacks.
                    put(active + 'Attack', 0, 1)
                    put(active + 'SpAtk', 0, 1)
                    if trial.setup == 'protected':
                        put(target + 'Moves', moves['PROTECT'], 0, 0, 0)
                        put('wPartyMon1Moves', moves['PROTECT'], 0, 0, 0)
                    if trial.setup in ('own_tempo', 'gas'):
                        put(side + 'Ability', abilities.index('OWN_TEMPO'))
                    if trial.setup == 'gas':
                        put(other + 'Ability', abilities.index('NEUTRALIZING_GAS'))
                    turns = []
                    for turn in range(trial.turns):
                        order, events = [], []
                        before = read(target + 'HP', 2)
                        if turn:
                            emu.tick(1, False)  # Leave the preceding BattleTurn breakpoint.
                        stop('BattleTurn')
                        first = int(trial.trainer == trial.first)
                        assert order == [first, 1 - first], (group, key, turn, order)
                        flags = read(side + 'SubStatus3')[0]
                        remaining = read(side + 'RolloutCount')[0] if flags & 2 else 0
                        timer = read(side + 'ConfuseCount')[0] if flags & 0x80 else 0
                        assert any(read(target + 'HP', 2)) and read('wCurOTMon') == [0]
                        turns.append(dict(events=events, remaining=remaining, confused=timer,
                                          pp=read(active + 'PP')[0], hit=read(target + 'HP', 2) < before))
                    assert turns == rampage_turns.expected(trial), (group, key, turns, rampage_turns.expected(trial))
                    rows.append((key, turns))
                result[group] = rampage_turns.pack(group, rows)
                print(f'Recorded {len(rows)} rampage battles for {group}.', flush=True)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, groups=result)

    def confusion_damage_record():
        def put_word(label, value):
            put(label, value >> 8, value & 255)

        def word(label):
            return int.from_bytes(bytes(read(label, 2)), 'big')

        def user_stats(trainer, level, attack, defense, astage, dstage):
            active, side = ('wEnemyMon', 'wEnemy') if trainer else ('wBattleMon', 'wPlayer')
            put(active + 'Level', level)
            put_word(active + 'Attack', attack)
            put_word(active + 'Defense', defense)
            put(side + 'AtkLevel', astage + 1)
            put(side + 'DefLevel', dstage + 1)

        # Run the two consecutive damage routines from HitConfusion, returning
        # to a WRAM loop. The original arithmetic, banks and registers run in PyBoy.
        bank, hit = labels['HitSelfInConfusion']
        calc_bank, calc = labels['ConfusedDamageCalc']
        assert bank == calc_bank
        mem[0xffff] = 0
        mem[0xff70] = 1
        mem[0x2000] = bank
        put('hROMBank', bank)
        put('wMoveHitState', 0)
        stub = 0xc080
        mem[stub:stub + 9] = [0xf3, 0xcd, hit & 255, hit >> 8, 0xcd, calc & 255, calc >> 8, 0x18, 0xfe]
        matrices = {}
        for trainer, role in enumerate(('player', 'trainer')):
            put('hBattleTurn', trainer)
            user_stats(not trainer, 1, 1, 255, 0, 12)
            damages = []
            for inputs in damage_turns.confusion_inputs():
                user_stats(trainer, *inputs)
                emu.register_file.SP = 0xc0f0
                emu.register_file.PC = stub
                for _ in range(8):
                    emu.tick(1, False)
                    if emu.register_file.PC == stub + 7:
                        break
                else:
                    raise RuntimeError((role, inputs, 'confusion calculation did not return'))
                assert emu.register_file.SP == 0xc0f0 and read('hROMBank') == [bank]
                damages.append(word('wCurDamage'))
            matrices[role] = damage_turns.vector_record(damages)
        assert matrices['player'] == matrices['trainer']

        # At the Fight menu the trainer has already chosen Seismic Toss or
        # Splash. Both sides' real turn order and HP subtraction still execute.
        menus = action_menus('SEISMIC_TOSS')
        names = {row['source_move']: row['source_id'] for row in identities}
        hit_bank, start_addr = labels['HitConfusion']
        subtract = labels['TakeOpponentDamage'][1]
        raise_sub = labels['BattleCommand_raisesub'][1]
        code = bytes(mem[hit_bank, start_addr:start_addr + 70])
        op = bytes([0xcd, subtract & 255, subtract >> 8, 0xc3, raise_sub & 255, raise_sub >> 8])
        calls = bytes([0xcd, hit & 255, hit >> 8, 0xcd, calc & 255, calc >> 8])
        assert code.count(calls) == code.count(op) == 1 and code.index(calls) < code.index(op)
        write_offset = code.index(op)
        label = 'BattleCommand_checkturn.not_frozen'
        check_bank, check_addr = labels[label]
        random_addr = labels['BattleRandom'][1]
        comparison = bytes([0xcd, random_addr & 255, random_addr >> 8, 0xfe, 85])
        code = bytes(mem[check_bank, check_addr:check_addr + 90])
        assert code.count(comparison) == 1

        def supply_roll(_):
            emu.register_file.A = trial.rolls[0]
            rolls.append((read('hBattleTurn')[0], emu.register_file.A))

        def record_pre_write(_):
            inputs = (read(active + 'Level')[0], word(active + 'Attack'), word(active + 'Defense'),
                      read(side + 'AtkLevel')[0] - 1, read(side + 'DefLevel')[0] - 1, word(active + 'MaxHP'),
                      read(side + 'Ability')[0], read(active + 'Item')[0], bool(read(active + 'Status')[0] & 0x10),
                      bool(read(side + 'SubStatus1')[0] & 0x20))
            before.append((word('wCurDamage'), word(active + 'HP'), inputs))

        def selected(_):
            turn = read('hBattleTurn')[0]
            order.append(turn)
            if turn == int(trial.trainer) and profile.endure:
                put(side + 'SubStatus1', read(side + 'SubStatus1')[0] | 0x20)

        groups = {}
        with observe(label, code.index(comparison) + 3, supply_roll), observe('CheckTurn', 0, selected), \
                observe('HitConfusion', write_offset, record_pre_write), breakpoint('HitConfusion', write_offset + 3):
            for name, trials in damage_turns.groups(names):
                rows = []
                for key, trial in trials:
                    profile = damage_turns.PROFILES[trial.damage_profile]
                    snap = menus[trial.trainer, trial.first]
                    snap.seek(0)
                    emu.load_state(snap)
                    active, other = ('wEnemyMon', 'wBattleMon') if trial.trainer else ('wBattleMon', 'wEnemyMon')
                    side = 'wEnemy' if trial.trainer else 'wPlayer'
                    party = 'wOTPartyMon1' if trial.trainer else 'wPartyMon1'
                    for mon_label in (active, party):
                        put(mon_label + 'Moves', names[trial.move], 0, 0, 0)
                        put(mon_label + 'PP', 10, 0, 0, 0)
                        put(mon_label + 'Item', items[profile.item])
                        put(mon_label + 'Status', 0x10 if profile.burn else 0)
                        put_word(mon_label + 'HP', profile.hp)
                        put_word(mon_label + 'MaxHP', profile.max_hp)
                    user_stats(trial.trainer, profile.level, profile.attack, profile.defense, profile.attack_stage, profile.defense_stage)
                    put(side + 'Ability', abilities.index(profile.ability))
                    put(side + 'ConfuseCount', 2)
                    put(side + 'SubStatus3', read(side + 'SubStatus3')[0] | 0x80)
                    if trial.setup == 'substitute':
                        put(side + 'SubStatus4', read(side + 'SubStatus4')[0] | 0x10)
                        put_word(side + 'SubstituteHP', 30)
                    rolls, before, order = [], [], []
                    other_hp = word(other + 'HP')
                    run_to('HitConfusion', 3400, advance_text=True, offset=write_offset + 3)
                    (roller, roll), = rolls
                    assert (roller, roll) == (int(trial.trainer), trial.rolls[0]), (name, key, 'self-hit draw', rolls)
                    assert order[-1] == int(trial.trainer) and order.count(int(trial.trainer)) == 1, (name, key, order)
                    if name == 'controls':
                        assert len(order) == (1 if trial.first else 2), (name, key, order)
                    assert read('wCurEnemyMove' if trial.trainer else 'wCurPlayerMove') == [names[trial.move]], (name, key, 'chosen move')
                    (raw, hp_before, inputs), = before
                    wanted_inputs = (*profile[:5], profile.max_hp, abilities.index(profile.ability), items[profile.item], profile.burn, profile.endure)
                    assert inputs == wanted_inputs, (name, key, 'damage inputs', inputs, wanted_inputs)
                    assert read(active + 'Item') == [items[profile.item]], (name, key, 'held item')
                    state = dict(damage=raw, hp_before=hp_before, hp_after=word(active + 'HP'), target_hp_lost=other_hp - word(other + 'HP'),
                                 substitute_hp=word(side + 'SubstituteHP'), item=profile.item, pp=read(active + 'PP')[0], rolls=[roll])
                    assert state == damage_turns.expected_turn(trial, raw), (name, key, state)
                    rows.append((key, state))
                groups[name] = damage_turns.pack(name, rows)
                print(f'Recorded {len(rows)} cartridge self-hits for {name}.', flush=True)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, vectors=matrices, groups=groups)

    def interrupted_actions(suite):
        presentation = suite is not interrupts
        trace_early = suite is flinch_recharge_turns
        trace_late = suite is attraction_paralysis or trace_early
        trace_confusion = suite is confusion_turns or trace_late
        trials = list(suite.groups([row['source_move'] for row in identities]))
        # Enemy AI commits its move before the player's Fight menu.
        def menu_key(t):
            return (t.move if t.trainer else 'SLEEP_TALK', t.scenes)
        initial_status = 0x20 if suite is freeze_turns else 3
        menus = {key: action_menus(key[0], initial_status=initial_status, scenes=key[1])
                 for key in sorted({menu_key(t) for _, rows in trials for _, t in rows})}
        # Supply a byte at the cartridge's CP instruction, after BattleRandom.
        # Leave its comparison, branch, messages, HP, PP and history untouched.
        random_addr = labels['BattleRandom'][1]
        branches = []
        comparisons = list(zip(('not_frozen', 'not_confused', 'not_disabled'), interrupts.BOUNDARIES))
        if suite is freeze_turns:
            comparisons.append(('not_asleep', 52))
        for start_label, threshold in comparisons:
            label = 'BattleCommand_checkturn.' + start_label
            bank, addr = labels[label]
            code = bytes(mem[bank, addr:addr + 90])
            comparison = bytes([0xcd, random_addr & 255, random_addr >> 8, 0xfe, threshold])
            branches.append((label, code.index(comparison) + 3))
        texts = {labels[name][1]: status for name, status in zip(
            ('HurtItselfText', 'InfatuationText', 'FullyParalyzedText'), interrupts.CHECKS)}
        names = {row['source_id']: row['source_move'] for row in identities}
        names[0] = 'NONE'
        source_ids = {name: number for number, name in names.items()}
        groups = {}
        def actor():
            return read('hBattleTurn')[0] == int(trial.trainer)
        def roll(index):
            def supply(_):
                if actor():
                    if index == len(interrupts.CHECKS):
                        name, value = 'thaw', trial.thaw_roll
                    else:
                        name, value = interrupts.CHECKS[index], trial.rolls[index]
                    if trace_late or (trace_confusion and name == 'confusion'):
                        events.append(name + '_roll')
                    checks.append([name, value])
                    emu.register_file.A = value
            return supply
        text_events = interrupts.TEXT_EVENTS + (confusion_turns.TEXT_EVENTS if trace_confusion else ())
        if trace_late:
            text_events += attraction_paralysis.TEXT_EVENTS
        if trace_early:
            text_events += flinch_recharge_turns.TEXT_EVENTS
        event_texts = {labels[label][1]: event for event, label, _ in text_events}
        def pending_flags():
            return [bool(read(side + 'SubStatus4')[0] & 0x20), bool(read(side + 'SubStatus3')[0] & 8)]
        def selected(_):
            order.append(read('hBattleTurn')[0])
            if actor():
                committed.append(names[read(current)[0]])
                # Apply the preceding hit or recharge at action entry. The move
                # has already been chosen and its normal check runs unchanged.
                if trace_early:
                    put(side + 'SpeLevel', 7 + trial.speed_stage)
                if trial.setup == 'flinch' or trial.flinch_ability:
                    put(side + 'SubStatus4', read(side + 'SubStatus4')[0] | 0x20)
                if trial.setup == 'recharge':
                    put(side + 'SubStatus3', read(side + 'SubStatus3')[0] | 8)
                elif trial.setup == 'disabled':
                    put(side + 'DisableCount', 0x13)  # First move slot, three turns left.
        def announce(_):
            if actor():
                used.append(names[read(current)[0]])
                events.append('used ' + used[-1])
        def animation(_):
            if actor() and read('wFXAnimIDHi') == [1]:
                anim = read('wFXAnimIDLo')[0]
                if anim == 4:  # ANIM_SLP
                    events.append('sleep_animation')
                elif anim == 8:  # ANIM_FRZ
                    events.append('freeze_animation')
                elif trace_confusion and anim == 0x0e:  # ANIM_CONFUSED
                    events.append('confusion_animation')
                elif trace_late and anim == 0x0a:  # ANIM_IN_LOVE
                    events.append('attraction_animation')
                elif trace_late and anim == 0x09:  # ANIM_PAR
                    events.append('paralysis_animation')
                elif trace_early and anim == 0x0f:  # ANIM_STAT_UP
                    events.append('speed_animation')
        def ability(_):
            if actor() and read(side + 'Ability') == [abilities.index('EARLY_BIRD')]:
                events.append('early_bird')
            elif trace_early and actor() and read(side + 'Ability') == [abilities.index('STEADFAST')]:
                events.append('steadfast')
        def textbox(_):
            if actor():
                messages.append(emu.register_file.HL)
                if messages[-1] in event_texts:
                    event = event_texts[messages[-1]]
                    events.append(event)
                    if suite is freeze_turns and event in ('frozen', 'thawed'):
                        at_message.append([bool(read(mon + 'Status')[0] & 0x20) for mon in (active, party)])
                    if trace_early and event in ('flinch', 'recharge'):
                        at_message.append(pending_flags())
        def hp(mon):
            return int.from_bytes(bytes(read(mon + 'HP', 2)), 'big')

        with ExitStack() as hooks:
            for i, (label, offset) in enumerate(branches):
                hooks.enter_context(observe(label, offset, roll(i)))
            for label, callback in [('CheckTurn', selected), ('DisplayUsedMoveText', announce), ('StdBattleTextbox', textbox)]:
                hooks.enter_context(observe(label, 0, callback))
            if presentation:
                hooks.enter_context(observe('RunBattleAnimScript', 0, animation))
                hooks.enter_context(observe('ShowAbilityActivation', 0, ability))
            for group, cases in trials:
                rows = []
                for key, trial in cases:
                    snap = menus[menu_key(trial)][trial.trainer, trial.first]
                    snap.seek(0)
                    emu.load_state(snap)
                    party = 'wOTPartyMon1' if trial.trainer else 'wPartyMon1'
                    active, target = ('wEnemyMon', 'wBattleMon') if trial.trainer else ('wBattleMon', 'wEnemyMon')
                    side = 'wEnemy' if trial.trainer else 'wPlayer'
                    current = 'wCurEnemyMove' if trial.trainer else 'wCurPlayerMove'
                    if trace_early:
                        # The shared menu snapshot equips Eject Pack. Its switch
                        # would replace the battler at negative Speed stages.
                        put('wEnemyMonItem', 0)
                        put('wOTPartyMon1Item', 0)
                    for mon_label in (party, active):
                        put(mon_label + 'Moves', *[source_ids[m] for m in trial.moves()])
                        put(mon_label + 'PP', 10, 0, 0, 0)
                        put(mon_label + 'Status', 0x20 if trial.thaw_roll is not None else 0x40 if trial.paralyzed else trial.sleep)
                    put(side + 'ConfuseCount', trial.confused)
                    put(side + 'SubStatus3', read(side + 'SubStatus3')[0] | (0x80 if trial.confused else 0))
                    put(side + 'SubStatus1', read(side + 'SubStatus1')[0] | (0x80 if trial.attracted else 0))
                    if trial.early_bird:
                        put(side + 'Ability', abilities.index('EARLY_BIRD'))
                    if trial.flinch_ability:
                        put(side + 'Ability', abilities.index(trial.flinch_ability))
                    if trial.setup == 'gas':
                        put(('wPlayer' if trial.trainer else 'wEnemy') + 'Ability', abilities.index('NEUTRALIZING_GAS'))
                    if trial.setup == 'substitute':
                        put(side + 'SubStatus4', read(side + 'SubStatus4')[0] | 0x10)
                        put(side + 'SubstituteHP', 0, 30)
                    elif trial.setup in ('flying', 'underground'):
                        put(side + 'SubStatus3', read(side + 'SubStatus3')[0] | (0x40 if trial.setup == 'flying' else 0x20))
                    checks, used, messages, committed, order, events, at_message = [], [], [], [], [], [], []
                    own_hp, other_hp = hp(active), hp(target)
                    stop('BattleTurn')
                    assert committed == [trial.move], (group, key, 'selected move', committed)
                    if group in ('sleep_talk', 'controls'):
                        first = int(trial.trainer == trial.first)
                        assert order == [first, 1 - first], (group, key, 'action order', order)
                    assert read(active + 'PP', 4)[1:] == [0, 0, 0]
                    blocked = [texts[m] for m in messages if m in texts]
                    if trial.move != 'SLEEP_TALK' and labels['FastAsleepText'][1] in messages:
                        blocked.append('sleep')
                    blocked.extend(kind for kind in ('flinch', 'recharge', 'disabled') if kind in events)
                    if 'frozen' in events:
                        blocked.append('freeze')
                    assert len(blocked) <= 1
                    status = read(active + 'Status')[0]
                    state = dict(checks=checks, blocked=next(iter(blocked), None), pp=read(active + 'PP')[0],
                                 used=used, history=[names[m] for m in read('wPlayerUsedMoves', 4) if m])
                    if suite is freeze_turns:
                        state.update(frozen=bool(status & 0x20), party_frozen=bool(read(party + 'Status')[0] & 0x20),
                                     status_at_message=at_message)
                    else:
                        state.update(sleep=status & 7, paralyzed=bool(status & 0x40), self_hit=hp(active) < own_hp,
                                     target_hp_lost=other_hp - hp(target), failed=labels['ButItFailedText'][1] in messages)
                    if trace_confusion:
                        timer = read(side + 'ConfuseCount')[0]
                        assert bool(read(side + 'SubStatus3')[0] & 0x80) == bool(timer), (group, key, 'confused flag', timer)
                        state['confusion_timer'] = timer
                    if trace_late:
                        state.update(attracted=bool(read(side + 'SubStatus1')[0] & 0x80),
                                     party_paralyzed=bool(read(party + 'Status')[0] & 0x40),
                                     disable_timer=read(side + 'DisableCount')[0] & 0x0f)
                    if trace_early:
                        assert read('wCurOTMon') == [0], (group, key, 'unexpected replacement')
                        flinched, recharging = pending_flags()
                        state.update(speed_stage=read(side + 'SpeLevel')[0] - 7, flags_at_message=at_message,
                                     flinched=flinched, recharging=recharging)
                    if presentation:
                        state['events'] = events
                    wanted = suite.expected_turn(trial) if presentation else interrupts.expected(trial)
                    assert state == wanted, (group, key, state, wanted)
                    rows.append((key, state))
                groups[group] = suite.pack(group, rows) if presentation else interrupts.pack_group(group, rows)
                print(f'Recorded {len(rows)} cartridge turns for {group}.', flush=True)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, groups=groups)

    def sleep_durations():
        origin = labels['BattleRandom'][1]
        ranged = labels['BattleRandomRange'][1]

        # At the range comparison, the stack contains saved BC followed by
        # the return address to the sleep command or the contact ability.
        move = 'BattleCommand_sleep'
        ability = '_AfflictStatusAbility'
        duration_returns = {labels[label][1] + after_call(label, ranged, suffix)
                            for label, suffix in ((move, [0xc6, 2]), (ability, [0x3c]))}
        proc_return = labels[ability][1] + after_call(ability, ranged, [0xfe, 3])
        def roll(_):
            caller = int.from_bytes(bytes(mem[emu.register_file.SP + 2:emu.register_file.SP + 4]), 'little')
            if caller in duration_returns:
                assert emu.register_file.B == 3 and len(seen) < len(trial.rolls), (key, caller, seen)
                emu.register_file.A = trial.rolls[len(seen)]
                seen.append(emu.register_file.A)
            elif caller == proc_return and trial.source == 'EFFECT_SPORE':
                emu.register_file.A = 0

        def spore_type(_):
            if trial.source == 'EFFECT_SPORE':
                emu.register_file.A = 255

        def selected(_):
            side = read('hBattleTurn')[0]
            order.append(side)
            if side == int(trial.trainer):
                chosen.append(read('wCurEnemyMove' if side else 'wCurPlayerMove')[0])

        def status(_):
            statuses.append(read(sleeper + 'Status')[0] & 7)

        def hp(label):
            return int.from_bytes(bytes(read(label, 2)), 'big')

        groups = {}
        trials = list(durations.groups())
        menus_by_source = {source: action_menus(cases[0][1].move, initial_status=0) for source, cases in trials}
        with ExitStack() as hooks:
            hooks.enter_context(observe('BattleRandomRange.loop2', after_call('BattleRandomRange.loop2', origin, [0xb9]), roll))
            hooks.enter_context(observe('EffectSporeAbility', after_call('EffectSporeAbility', origin, [0xfe, 85]), spore_type))
            hooks.enter_context(observe('CheckTurn', 0, selected))
            hooks.enter_context(observe('StdBattleTextbox', 0, status))
            for source, cases in trials:
                menus = menus_by_source[source]
                rows = []
                for key, trial in cases:
                    snap = menus[trial.trainer, trial.first]
                    snap.seek(0)
                    emu.load_state(snap)
                    actor, other = ('wEnemyMon', 'wBattleMon') if trial.trainer else ('wBattleMon', 'wEnemyMon')
                    sleeper = other if trial.targets_other else actor
                    for side, (active, party, prefix) in enumerate((('wBattleMon', 'wPartyMon1', 'wPlayer'),
                                                                     ('wEnemyMon', 'wOTPartyMon1', 'wEnemy'))):
                        is_actor = side == int(trial.trainer)
                        for mon_label in (active, party):
                            put(mon_label + 'Moves', moves[trial.move if is_actor else 'SPLASH'], 0, 0, 0)
                            put(mon_label + 'PP', 10, 0, 0, 0)
                            put(mon_label + 'Status', 0)
                            if is_actor and source == 'REST':
                                put(mon_label + 'HP', 0, 50)
                        passive = 'NO_GUARD' if is_actor else 'EFFECT_SPORE' if source == 'EFFECT_SPORE' else 'REGENERATOR'
                        put(prefix + 'Ability', abilities.index(passive))
                    before, other_before = hp(actor + 'HP'), hp(other + 'HP')
                    seen, statuses, chosen, order = [], [], [], []
                    stop('BattleTurn')
                    assert chosen == [moves[trial.move]] and len(order) == 2 and order[0] != order[1], (source, key, chosen, order)
                    assert read((actor if trial.targets_other else other) + 'Status') == [0]
                    state = dict(rolls=seen, stored=max(statuses), remaining=read(sleeper + 'Status')[0],
                                 actor_pp=read(actor + 'PP')[0], other_pp=read(other + 'PP')[0],
                                 actor_first=order[0] == int(trial.trainer), contact_hit=hp(other + 'HP') < other_before,
                                 healed=before < hp(actor + 'HP') == hp(actor + 'MaxHP'))
                    assert state == durations.expected(trial), (source, key, state, durations.expected(trial))
                    rows.append((key, state))
                groups[source] = durations.pack(source, rows)
                print(f'Recorded {len(rows)} cartridge sleep turns for {source}.', flush=True)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, groups=groups)

    def three_move_talk():
        bank, loop = labels['BattleCommand_sleeptalk.get_move_loop']
        fail = labels['BattleCommand_sleeptalk.fail'][1]
        rand_bank, rand_addr = labels['RandomRange.loop']
        assert list(mem[bank, loop+8:loop+10]) == [0x09, 0x5e]
        assert list(mem[rand_bank, rand_addr+3:rand_addr+5]) == [0xf0, labels['hRandomAdd'][1] & 255]
        prepare_talk('matrix', False, 0, True, 'SLOWBRO', 'REGENERATOR',
                     [moves['SLEEP_TALK'], moves['SCRATCH'], moves['TACKLE'], 0])
        snapshot = io.BytesIO()
        emu.save_state(snapshot)
        matrix = {}
        with breakpoint('BattleCommand_sleeptalk.get_move_loop', 9), breakpoint('BattleCommand_sleeptalk.fail'):
            for talk, anchor, candidate in triples.LAYOUTS:
                for disabled in (0, 1):
                    for byte in (0, 1):
                        row = []
                        with observe('RandomRange.loop', 3, lambda _: put('hRandomAdd', byte)):
                            for identity in range(1, 256):
                                snapshot.seek(0)
                                emu.load_state(snapshot)
                                known = [0] * 4
                                known[talk], known[anchor], known[candidate] = moves['SLEEP_TALK'], moves['SCRATCH'], identity
                                put('wBattleMonMoves', *known)
                                put('wPlayerDisableCount', ((candidate + 1) << 4 | 2) if disabled else 0)
                                for _ in range(20):
                                    emu.tick(1, False)
                                    pc = emu.register_file.PC
                                    if pc in (fail, loop + 9) and read('hROMBank') == [bank]:
                                        break
                                else:
                                    raise AssertionError((known, disabled, byte, 'no slot'))
                                row.append(str(0 if pc == fail else emu.register_file.HL - labels['wBattleMonMoves'][1] + 1))
                        matrix[f'{talk}{anchor}{candidate}_{disabled}_{byte}'] = ''.join(row)

        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST,
                    slots=matrix, contexts=talk_turns(triples))

    def four_move_talk():
        bank, loop = labels['BattleCommand_sleeptalk.get_move_loop']
        fail = labels['BattleCommand_sleeptalk.fail'][1]
        rand_bank, addr = labels['RandomRange.loop']
        assert list(mem[bank, loop+8:loop+10]) == [0x09, 0x5e]
        assert list(mem[rand_bank, addr+3:addr+5]) == [0xf0, labels['hRandomAdd'][1] & 255]
        prepare_talk('full matrix', False, 0, True, 'SLOWBRO', 'REGENERATOR',
                     [moves[m] for m in ('SLEEP_TALK', 'SCRATCH', 'SEISMIC_TOSS', 'TACKLE')])
        snapshot = io.BytesIO()
        emu.save_state(snapshot)
        numbers = {record['source_move']: record['source_id'] for record in identities}
        partners = list(numbers)
        checks = {}
        def raw_byte(_):
            nonlocal consumed
            put('hRandomAdd', (byte, 255, 2)[consumed])
            consumed += 1
        with breakpoint('BattleCommand_sleeptalk.get_move_loop', 9), breakpoint('BattleCommand_sleeptalk.fail'), observe('RandomRange.loop', 3, raw_byte):
            for index, (key, cases) in enumerate(full_talk.groups(partners), 1):
                row = bytearray()
                for known, disabled, byte in cases:
                    snapshot.seek(0)
                    emu.load_state(snapshot)
                    put('wBattleMonMoves', *(numbers[m] for m in known))
                    put('wPlayerDisableCount', (disabled << 4) | 4 if disabled else 0)
                    consumed = 0
                    for _ in range(20):
                        emu.tick(1, False)
                        pc = emu.register_file.PC
                        if pc in (fail, loop + 9) and read('hROMBank') == [bank]:
                            break
                    else:
                        raise AssertionError((key, known, disabled, byte, 'no physical slot'))
                    slot = 0 if pc == fail else emu.register_file.HL - labels['wBattleMonMoves'][1] + 1
                    row.append((consumed << 3) | slot)
                checks[key] = full_talk.digest(row)
                if index <= len(full_talk.LAYOUTS) and index % 6 == 0:
                    print(f'Recorded {index} of {len(full_talk.LAYOUTS)} four-move slot arrangements.', flush=True)
        assert checks == full_talk.expected_groups(partners)
        return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST,
                    groups=checks, contexts=talk_turns(full_talk))

    def talk_turns(cases):
        names = {n: k for k, n in moves.items()}
        names[0] = 'NONE'
        contexts = {}
        for trial, trainer, first in cases.BATTLES:
            case = triples.name(trial, trainer, first)
            known, rolls = cases.TRIALS[trial]
            slot = known.index('SLEEP_TALK')
            known_ids = [moves[m] for m in known] + [0] * (4 - len(known))
            active, target = prepare_talk(case, trainer, slot, first, 'SLOWBRO', 'REGENERATOR', known_ids,
                                          full_talk.DISABLED_SLOT.get(trial, 0) if four_talk else 0)
            physical = []
            def selected(_):
                physical.append(emu.register_file.HL - labels[active + 'Moves'][1] + 1)
            stats_prefix = 'wEnemy' if trainer else 'wPlayer'
            stats_before = [read(stats_prefix + stat)[0] for stat in ('DefLevel', 'SDefLevel')]
            seen, texts, draws = [], [], []
            def raw_hp(mon):
                return int.from_bytes(bytes(read(mon + 'HP', 2)), 'big')
            hp, caller_hp = raw_hp(target), raw_hp(active)
            if trial == 'called_struggle':
                stats = [int.from_bytes(bytes(read(field, 2)), 'big')
                         for field in (active + 'MaxHP', active + 'Attack', target + 'Defense')]
                assert stats == ([150, 1, 125] if trainer else [155, 80, 240]), (case, stats)
            def roll(_):
                # Only feed RandomRange called directly by the Sleep Talk selector.
                sp = emu.register_file.SP
                caller = mem[sp + 4] | (mem[sp + 5] << 8)
                if caller == labels['BattleCommand_sleeptalk.end_loop'][1] + 8:
                    index = 0 if trial == 'self_only' else len(draws)
                    assert index < len(rolls), (case, draws, seen)
                    draws.append(rolls[index])
                    put('hRandomAdd', rolls[index])
            def called(_):
                if read('hBattleTurn') == [int(trainer)]:
                    seen.append(names[read('wCurEnemyMove' if trainer else 'wCurPlayerMove')[0]])
            def textbox(_):
                if read('hBattleTurn') == [int(trainer)]:
                    texts.append(emu.register_file.HL)
            def metronome(_):
                emu.register_file.A = moves['SEISMIC_TOSS']
            with observe('BattleCommand_sleeptalk.get_move_loop', 9, selected), observe('RandomRange.loop', 3, roll), observe('ResetTurn', 0, called), observe('StdBattleTextbox', 0, textbox), observe('BattleCommand_metronome.GetMove', 3, metronome):
                with breakpoint('BattleTurn'):
                    for i in range(3400):
                        if i % 8 == 0:
                            emu.button('a', delay=2)
                        emu.tick(1, False)
                        if trial == 'self_only' and len(seen) == 8:
                            break
                        if emu.register_file.PC == labels['BattleTurn'][1] and read('hROMBank') == [labels['BattleTurn'][0]]:
                            break
                    else:
                        raise AssertionError((case, 'turn did not finish', seen, draws))
            if trial == 'self_only':
                assert seen == ['SLEEP_TALK'] * 8 and draws == [0] * 8, (case, seen, draws)
            else:
                assert draws == list(rolls), (case, draws, seen)
            state = dict(calls=seen, hp_lost=hp-raw_hp(target), sleep=read(active+'Status')[0], pp=read(active+'PP', 4),
                         moves=[names[i] for i in read(active+'Moves', 4)], history=[names[i] for i in read('wPlayerUsedMoves', 4) if i],
                         failed=labels['ButItFailedText'][1] in texts, missed=labels['AttackMissedText'][1] in texts)
            if trial == 'called_struggle':
                state['recoil'] = caller_hp - raw_hp(active)
            if trial == 'called_sketch':
                actor = 'wOTPartyMon1' if trainer else 'wPartyMon1'
                state['unaffected'] = labels['DidntAffectText'][1] in texts
                state['party_moves'] = [names[i] for i in read(actor + 'Moves', 4)]
            if four_talk:
                assert len(physical) == len(seen) <= 1, (case, physical, seen)
                state.update(slot=physical[0] if physical else 0, draws=draws,
                             defense_changes=[read(stats_prefix + stat)[0] - before
                                              for stat, before in zip(('DefLevel', 'SDefLevel'), stats_before)])
            contexts[case] = state
        return contexts

    boot = io.BytesIO()
    tables, contexts = {}, {}
    try:
        emu.tick(220, False)  # Initialize LCD, interrupt handlers and joypad before entering battle.
        emu.save_state(boot)
        if anticipation:
            return anticipation_record()
        if forewarn:
            return forewarn_record()
        if stat_selection:
            return stat_record()
        if recovery:
            return recovery_record()
        if survival:
            return survival_record()
        if protection:
            return protect_record()
        if critical_hits or damage_variation or hit_checks:
            return strike_record()
        if multihit:
            return multihit_record()
        if flinch_rolls:
            return post_hit_flinch_record()
        if hit_rolls:
            return hit_ability_record()
        if effect_rolls:
            return secondary_chance_record()
        if confusion_duration:
            return confusion_duration_record()
        if rampage:
            return rampage_record()
        if sleep_rolls:
            return sleep_durations()
        if confusion_damage:
            return confusion_damage_record()
        if early_checks:
            return interrupted_actions(flinch_recharge_turns)
        if late_checks:
            return interrupted_actions(attraction_paralysis)
        if confused_turns:
            return interrupted_actions(confusion_turns)
        if frozen_turns:
            return interrupted_actions(freeze_turns)
        if action_interrupts or sleep_presentation:
            return interrupted_actions(sleep_turns if sleep_presentation else interrupts)
        if four_talk:
            return four_move_talk()
        if three_talk:
            return three_move_talk()
        if short_talk:
            matrix = {}
            for case in short_lists.CASES:
                state, sample = short_talk_battle(*case, record_slots=not matrix)
                contexts[short_lists.case_name(*case)] = state
                if sample:
                    matrix = sample
            return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST,
                        slots=matrix, disabled_failures=510, contexts=contexts)
        if called_swaps:
            for role in called_swap.CASES:
                for scenes in (False, True):
                    state, choices = called_swap_battle(role, scenes)
                    inverse_state, inverse = called_swap_battle(role, scenes, inverse=True)
                    assert state == inverse_state
                    choices.update(inverse)
                    digest = choices_digest(choices)
                    tables[digest] = choices
                    contexts[role + ('_on' if scenes else '_off')] = dict(
                        **state, choices_sha256=digest,
                        controls={c: called_swap_battle(role, scenes, control=c) for c in ('immune', 'no_reserve')})
                    print(f"Recorded {role} with scenes {'on' if scenes else 'off'}.", flush=True)
            return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST,
                        trigger='ResetTurn', routine='GetSwitchScores', deferred_switch=0x45, contexts=contexts, choices=tables)
        if delayed_traces:
            for player in ('ABRA', 'PORYGON2'):
                for scenes in (False, True):
                    choices = delayed_trace(player, scenes) | delayed_trace(player, scenes, inverse=True)
                    digest = choices_digest(choices)
                    tables[digest] = choices
                    contexts[player.lower() + ('_on' if scenes else '_off')] = dict(
                        base_species='ARBOK', choices_sha256=digest,
                        controls={c: delayed_trace(player, scenes, control=c) for c in ('uncopyable', 'no_reserve')})
            return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST,
                        trigger='RunEntryAbilities', routine='GetSwitchScores', deferred_switch=0x45,
                        contexts=contexts, choices=tables)
        if swaps or late_swaps:
            for context in (skill_swap.LATE_CASES if late_swaps else skill_swap.CASES):
                for scenes in (False, True):
                    regular = swap_battle(context, scenes)
                    inverse = swap_battle(context, scenes, inverse=True)
                    if late_swaps:
                        state, regular = regular
                        inverse_state, inverse = inverse
                        assert state == inverse_state
                    else:
                        state = dict(base_species='STANTLER')
                    choices = regular | inverse
                    digest = choices_digest(choices)
                    tables[digest] = choices
                    contexts[context + ('_on' if scenes else '_off')] = dict(
                        **state, known_moves=skill_swap.known_moves(context), choices_sha256=digest,
                        controls={c: swap_battle(context, scenes, control=c) for c in (skill_swap.LATE_CONTROLS if late_swaps else skill_swap.CONTROLS)})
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
    modes.add_argument('--delayed-traces', action='store_true', help='Record Trace when a trainer replaces a fainted lead.')
    modes.add_argument('--hazards', action='store_true', help='Record the manual switch after Spikes and Toxic Spikes.')
    modes.add_argument('--skill-swap', action='store_true', help='Record Eject Pack switches during Skill Swap.')
    modes.add_argument('--late-skill-swap', action='store_true', help='Record Skill Swap on and after the natural wake turn.')
    modes.add_argument('--called-skill-swap', action='store_true', help='Record Sleep Talk and Metronome calling Skill Swap.')
    modes.add_argument('--short-sleep-talk', action='store_true', help='Record short Sleep Talk move lists and live Eject Pack controls.')
    modes.add_argument('--three-move-sleep-talk', action='store_true', help='Record three-slot reads and called moves in live trainer battles.')
    modes.add_argument('--confusion-damage', action='store_true', help='Record exact confusion damage and HP writes.')
    modes.add_argument('--confusion-turns', action='store_true', help='Record confusion countdowns, animation, self-hit draws and recovery.')
    modes.add_argument('--attraction-paralysis', action='store_true', help='Record attraction, Disable and paralysis in order.')
    modes.add_argument('--flinch-recharge', action='store_true', help='Record recharge, flinch, Inner Focus and Steadfast turns.')
    modes.add_argument('--anticipation', action='store_true', help='Record Anticipation messages in ordinary and inverse battles.')
    modes.add_argument('--forewarn-rolls', action='store_true', help='Record Forewarn entry messages and tie draws.')
    modes.add_argument('--stat-rolls', action='store_true', help='Record Moody and Starf Berry stat selection.')
    modes.add_argument('--recovery-rolls', action='store_true', help='Record affection, Shed Skin and Harvest checks.')
    modes.add_argument('--survival-rolls', action='store_true', help='Record per-strike survival checks and HP.')
    modes.add_argument('--protect-rolls', action='store_true', help='Record Protect and Endure chains and their draws.')
    modes.add_argument('--binding-rolls', action='store_true', help='Record Wrap, Fire Spin and Whirlpool turns.')
    modes.add_argument('--accuracy-rolls', action='store_true', help='Record accuracy, affection evasion and strike order.')
    modes.add_argument('--bulletproof', action='store_true', help='Record all ten projectile moves against Bulletproof.')
    modes.add_argument('--soundproof', action='store_true', help='Record damaging sound moves against Soundproof.')
    modes.add_argument('--direct-attacks', action='store_true', help='Record the typed direct-attack catalog on both charts.')
    modes.add_argument('--screen-attacks', action='store_true', help='Record damage, critical hits and screen counters on each side.')
    modes.add_argument('--substitute-attacks', action='store_true', help='Record single and multi-hit attacks through Substitute.')
    modes.add_argument('--fire-grass-absorption', action='store_true', help='Record Flash Fire and Sap Sipper turns.')
    modes.add_argument('--water-absorption', action='store_true', help='Record Water damage, misses and absorption.')
    modes.add_argument('--electric-absorption', action='store_true', help='Record Electric damage, misses and absorption.')
    modes.add_argument('--ground-accuracy', action='store_true', help='Record Ground and Hidden Power accuracy, immunities and Blunder Policy.')
    modes.add_argument('--ground-matchups', action='store_true', help='Record Ground damage, immunity text and Levitate overlays.')
    modes.add_argument('--magnitude-rolls', action='store_true', help='Record Magnitude power, messages and damage.')
    modes.add_argument('--damage-rolls', action='store_true', help='Record per-strike damage rolls and HP writes.')
    modes.add_argument('--critical-rolls', action='store_true', help='Record per-strike critical checks and messages.')
    modes.add_argument('--multihit-counts', action='store_true', help='Record hit-count selection and completed strikes.')
    modes.add_argument('--post-hit-flinch', action='store_true', help='Record direct item and Stench flinch checks.')
    modes.add_argument('--hit-abilities', action='store_true', help='Record post-hit ability draws and effects.')
    modes.add_argument('--secondary-chance', action='store_true', help='Record both secondary-effect commands.')
    modes.add_argument('--confusion-duration', action='store_true', help='Record move-inflicted confusion.')
    modes.add_argument('--rampage', action='store_true', help='Record rampage locks, interruptions and fatigue.')
    modes.add_argument('--freeze-turns', action='store_true', help='Record frozen moves, thaw rolls and status messages.')
    modes.add_argument('--sleep-presentation', action='store_true', help='Record sleep animations, wake announcements and selected moves.')
    modes.add_argument('--sleep-durations', action='store_true', help='Record direct sleep, Effect Spore and Rest in trainer battles.')
    modes.add_argument('--action-interrupts', action='store_true', help='Record action checks for confusion, attraction and paralysis.')
    modes.add_argument('--four-move-sleep-talk', action='store_true', help='Record full Sleep Talk selection, byte consumption and turns.')
    args = parser.parse_args()
    reference = skill_swap.LATE_REFERENCE if args.late_skill_swap else skill_swap.REFERENCE if args.skill_swap else TRACE_PACK_REFERENCE if args.traces else HAZARD_PACK_REFERENCE if args.hazards else ENTRY_PACK_REFERENCE
    if args.called_skill_swap:
        reference = called_swap.REFERENCE
    if args.delayed_traces:
        reference = TRACE_PACK_REFERENCE.with_name('trainer_delayed_trace_reserves.json')
    if args.short_sleep_talk:
        reference = short_lists.REFERENCE
    if args.three_move_sleep_talk:
        reference = triples.REFERENCE
    if args.confusion_damage:
        reference = damage_turns.REFERENCE
    if args.confusion_turns:
        reference = confusion_turns.REFERENCE
    if args.attraction_paralysis:
        reference = attraction_paralysis.REFERENCE
    if args.flinch_recharge:
        reference = flinch_recharge_turns.REFERENCE
    if args.anticipation:
        reference = anticipation_entries.REFERENCE
    if args.forewarn_rolls:
        reference = forewarn_rolls.REFERENCE
    if args.stat_rolls:
        reference = stat_rolls.REFERENCE
    if args.recovery_rolls:
        reference = recovery_rolls.REFERENCE
    if args.survival_rolls:
        reference = survival_rolls.REFERENCE
    if args.protect_rolls:
        reference = protect_rolls.REFERENCE
    if args.accuracy_rolls:
        reference = accuracy_rolls.REFERENCE
    if args.bulletproof:
        reference = bulletproof_turns.REFERENCE
    if args.soundproof:
        reference = soundproof_turns.REFERENCE
    if args.direct_attacks:
        reference = direct_attack_turns.REFERENCE
    if args.screen_attacks:
        reference = screen_attacks.REFERENCE
    if args.substitute_attacks:
        reference = substitute_attacks.REFERENCE
    if args.fire_grass_absorption:
        reference = fire_grass_absorption.REFERENCE
    if args.water_absorption:
        reference = water_absorption.REFERENCE
    if args.electric_absorption:
        reference = electric_absorption.REFERENCE
    if args.ground_accuracy:
        reference = ground_accuracy.REFERENCE
    if args.ground_matchups:
        reference = ground_matchups.REFERENCE
    if args.magnitude_rolls:
        reference = magnitude_rolls.REFERENCE
    if args.binding_rolls:
        reference = binding_rolls.REFERENCE
    if args.damage_rolls:
        reference = damage_rolls.REFERENCE
    if args.critical_rolls:
        reference = critical_rolls.REFERENCE
    if args.multihit_counts:
        reference = multihit_counts.REFERENCE
    if args.post_hit_flinch:
        reference = post_hit_flinch.REFERENCE
    if args.hit_abilities:
        reference = hit_abilities.REFERENCE
    if args.secondary_chance:
        reference = secondary_chance.REFERENCE
    if args.confusion_duration:
        reference = inflicted_confusion.REFERENCE
    if args.rampage:
        reference = rampage_turns.REFERENCE
    if args.freeze_turns:
        reference = freeze_turns.REFERENCE
    if args.sleep_presentation:
        reference = sleep_turns.REFERENCE
    if args.sleep_durations:
        reference = durations.REFERENCE
    if args.action_interrupts:
        reference = interrupts.REFERENCE
    if args.four_move_sleep_talk:
        reference = full_talk.REFERENCE
    observed = record(args.rom, args.symbols, hazards=args.hazards, traces=args.traces, swaps=args.skill_swap,
                      late_swaps=args.late_skill_swap, called_swaps=args.called_skill_swap, delayed_traces=args.delayed_traces,
                      short_talk=args.short_sleep_talk, three_talk=args.three_move_sleep_talk, four_talk=args.four_move_sleep_talk,
                      action_interrupts=args.action_interrupts, sleep_rolls=args.sleep_durations,
                      sleep_presentation=args.sleep_presentation, frozen_turns=args.freeze_turns, confused_turns=args.confusion_turns,
                      confusion_damage=args.confusion_damage, late_checks=args.attraction_paralysis,
                      early_checks=args.flinch_recharge, rampage=args.rampage, confusion_duration=args.confusion_duration,
                      effect_rolls=args.secondary_chance, hit_rolls=args.hit_abilities, flinch_rolls=args.post_hit_flinch,
                      multihit=args.multihit_counts, critical_hits=args.critical_rolls,
                      damage_variation=args.damage_rolls, magnitude=args.magnitude_rolls, binding=args.binding_rolls,
                      hit_checks=args.accuracy_rolls, protection=args.protect_rolls, survival=args.survival_rolls,
                      recovery=args.recovery_rolls, stat_selection=args.stat_rolls, forewarn=args.forewarn_rolls,
                      anticipation=args.anticipation, ground=args.ground_matchups, ground_checks=args.ground_accuracy,
                      electric=args.electric_absorption, water=args.water_absorption, fire_grass=args.fire_grass_absorption,
                      bulletproof=args.bulletproof, soundproof=args.soundproof, direct=args.direct_attacks, substitutes=args.substitute_attacks, screens=args.screen_attacks)
    if args.write:
        formatted = re.sub(r'\[\s+(\d+),\s+(\d+)\s+\]', r'[\1, \2]', json.dumps(observed, indent=2))
        reference.write_text(formatted + '\n')
    elif observed != json.loads(reference.read_text()):
        raise ValueError('Release entry observations differ from the recorded fixture.')
    if args.confusion_damage:
        print('Verified the cartridge confusion damage matrix and self-hit HP writes.')
    elif args.attraction_paralysis:
        print('Verified cartridge attraction, Disable and paralysis turns.')
    elif args.flinch_recharge:
        print('Verified cartridge flinch, recharge and ability turns.')
    elif args.anticipation:
        print('Verified cartridge Anticipation messages.')
    elif args.forewarn_rolls:
        print('Verified cartridge Forewarn reveals and tie draws.')
    elif args.stat_rolls:
        print('Verified cartridge Moody and Starf Berry rolls.')
    elif args.recovery_rolls:
        print('Verified cartridge status cures and Harvest.')
    elif args.survival_rolls:
        print('Verified cartridge survival checks.')
    elif args.protect_rolls:
        print('Verified the cartridge Protect and Endure chains.')
    elif args.accuracy_rolls:
        print('Verified cartridge accuracy rolls and affection evasion.')
    elif args.bulletproof:
        print('Verified cartridge Bulletproof turns.')
    elif args.soundproof:
        print('Verified cartridge Soundproof attacks.')
    elif args.direct_attacks:
        print('Verified cartridge direct-attack matchups.')
    elif args.screen_attacks:
        print('Verified cartridge Reflect and Light Screen attacks.')
    elif args.substitute_attacks:
        print('Verified cartridge Substitute attacks.')
    elif args.fire_grass_absorption:
        print('Verified cartridge Flash Fire and Sap Sipper turns.')
    elif args.water_absorption:
        print('Verified cartridge Water damage, misses and absorption.')
    elif args.electric_absorption:
        print('Verified cartridge Electric absorption, immunity and accuracy.')
    elif args.ground_accuracy:
        print('Verified cartridge Ground and Hidden Power accuracy, immunities and Blunder Policy.')
    elif args.ground_matchups:
        print('Verified cartridge Ground damage, immunity text and Levitate overlays.')
    elif args.magnitude_rolls:
        print('Verified cartridge Magnitude rolls, messages and damage.')
    elif args.binding_rolls:
        print('Verified cartridge binding rolls, countdowns and residual damage.')
    elif args.damage_rolls:
        print('Verified cartridge damage variation and HP writes.')
    elif args.critical_rolls:
        print('Verified cartridge critical-hit checks.')
    elif args.multihit_counts:
        print('Verified cartridge multi-hit counts.')
    elif args.post_hit_flinch:
        print('Verified cartridge direct flinch rolls.')
    elif args.hit_abilities:
        print('Verified cartridge hit ability rolls.')
    elif args.secondary_chance:
        print('Verified cartridge secondary-effect rolls.')
    elif args.confusion_duration:
        print('Verified cartridge move-inflicted confusion.')
    elif args.rampage:
        print('Verified cartridge rampage locks, interruptions and fatigue.')
    elif args.confusion_turns:
        print('Verified cartridge confusion checks and presentation.')
    elif args.freeze_turns:
        print('Verified the cartridge freeze, thaw and presentation results.')
    elif args.sleep_presentation:
        print('Verified the cartridge sleep presentation against complete trainer turns.')
    elif args.sleep_durations:
        print('Verified the cartridge sleep duration groups.')
    elif args.action_interrupts:
        print("Verified the cartridge action interruption groups.")
    elif args.four_move_sleep_talk:
        print(f"Verified 77,280 four-slot selections and {len(observed['contexts'])} cartridge turns.")
    elif args.three_move_sleep_talk:
        print(f"Verified 6,120 three-slot selections and {len(observed['contexts'])} cartridge cases.")
    elif args.short_sleep_talk:
        print(f"Verified 1,020 short Sleep Talk selections and {len(observed['contexts'])} cartridge battles.")
    elif args.skill_swap or args.late_skill_swap or args.called_skill_swap:
        print(f"Verified {len(observed['contexts']) * 2 * len(release_move_records())} Skill Swap reserve choices and {sum(len(c['controls']) for c in observed['contexts'].values())} controls in Polished Crystal v3.2.3.")
    elif args.delayed_traces:
        print(f"Verified {len(observed['contexts']) * 2 * len(release_move_records())} delayed Trace reserve choices and eight controls in Polished Crystal v3.2.3.")
    elif args.traces:
        print(f"Verified {len(observed['contexts']) * 2 * len(release_move_records())} Trace reserve choices and {len(observed['contexts'])} controls in Polished Crystal v3.2.3.")
    elif args.hazards:
        print(f"Verified {len(observed['contexts']) * 2 * len(release_move_records())} hazard reserve choices and {len(observed['controls'])} controls in Polished Crystal v3.2.3.")
    else:
        print('Verified 2040 reserve choices and four Eject Pack controls in Polished Crystal v3.2.3.')
