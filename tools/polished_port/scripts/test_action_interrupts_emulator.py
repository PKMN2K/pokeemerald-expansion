#!/usr/bin/env python3
"""Compare status-interrupted actions and Sleep Talk turns with the pinned GBC release."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import tempfile

import action_interrupt_cases as cases
import attraction_paralysis
import flinch_recharge_turns
import confusion_turns
import freeze_turns
import sleep_turn_presentation as sleep_turns
from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
from test_johto_demo_emulator import DOWN, LEFT, RIGHT, UP, Game
from test_short_sleep_talk_emulator import turn_messages
from trainer_pivot_cases import L_BUTTON, R_BUTTON, release_move_records, wait_for_action_menu
from trainer_transform_cases import select_next_move


def link(directory, groups, targets, *, trace_confusion=False, trace_late=False, trace_early=False, damage_fixture=None):
    trace_late = trace_late or trace_early
    trace_confusion = trace_confusion or trace_late
    code = (ROOT / 'tools/polished_port/tests/action_interrupt_fixture.c').read_text()
    trials, ends = [], []
    for _, group in groups:
        for _, t in group:
            fields = (t.trainer, t.first, t.sleep, t.confused, t.attracted, t.paralyzed)
            trials.append('{' + targets[t.move] + ', ' + ', '.join(str(int(x)) for x in fields)
                          + ', {' + ', '.join(map(str, t.rolls)) + '}, '
                          + ', '.join(str(int(flag)) for flag in (t.early_bird, t.scenes, t.solo))
                          + ', SETUP_' + t.setup.upper() + f', {int(t.thaw_roll is not None)}, {t.thaw_roll or 0}'
                          + f', ABILITY_{t.flinch_ability or "NONE"}, {t.speed_stage}' + '}')
        ends.append(len(trials))
    text_events = cases.TEXT_EVENTS + (confusion_turns.TEXT_EVENTS if trace_confusion else ())
    if trace_late:
        text_events += attraction_paralysis.TEXT_EVENTS
    if trace_early:
        text_events += flinch_recharge_turns.TEXT_EVENTS
    code = code.replace('/* TRACE EARLY CHECKS */', str(int(trace_early)))
    code = code.replace('/* TRACE LATE CHECKS */', str(int(trace_late)))
    code = code.replace('/* TRACE CONFUSION */', str(int(trace_confusion)))
    code = code.replace('/* TEXT IDS */', ', '.join(string for _, _, string in text_events))
    code = code.replace('/* MOVE IDS */', ', '.join(targets.values()))
    code = code.replace('/* GROUP ENDS */', ', '.join(map(str, ends))).replace('/* TRIALS */', ',\n'.join(trials))
    wrap = ('RandomByteBelow', 'RandomUniform', 'DoAttackCanceler', 'BtlController_EmitChooseAction',
            'BtlController_EmitPrintString', 'LaunchStatusAnimation', 'CreateAbilityPopUp')
    if trace_early:
        wrap += ('LaunchBattleAnimation',)
    if damage_fixture is not None:
        code = '#define TEST_CONFUSION_DAMAGE\n' + code.replace('/* OPTIONAL DAMAGE FIXTURE */', damage_fixture)
        wrap += ('CalculateMoveDamage', 'BtlController_EmitSetMonData')
    return compile_probe(ROOT, directory, code, wrap=wrap)


def press_trial(game, n):
    index = n & 7 | (R_BUTTON if n & 8 else 0) | (L_BUTTON if n & 16 else 0)
    game.press(index | (UP if n & 32 else 0) | (DOWN if n & 64 else 0)
               | (RIGHT if n & 128 else 0) | (LEFT if n & 256 else 0), 1)


def presentation_events(game, ids, trainer):
    count = game.read(game.sym['gInterruptEventCount'], 1)[0]
    assert count <= 16, 'event log overflow'
    events = []
    for kind, value in struct.iter_unpack('<HH', game.read(game.sym['gInterruptEvents'], count * 4)):
        if kind == 0:
            texts = cases.TEXT_EVENTS + confusion_turns.TEXT_EVENTS + attraction_paralysis.TEXT_EVENTS + flinch_recharge_turns.TEXT_EVENTS
            events.append(texts[value][0])
        elif kind == 1:
            events.append('used ' + ids[value])
        elif kind == 2:
            events.append('sleep_animation')
        elif kind == 3:
            events.append('early_bird')
        elif kind == 4:
            events.append('freeze_animation')
        elif kind == 5:
            events.append('confusion_animation')
        elif kind in (6, 8, 10):
            assert not value, ('roll during active status animation', kind)
            events.append({6: 'confusion_roll', 8: 'attraction_roll', 10: 'paralysis_roll'}[kind])
        elif kind == 7:
            events.append('attraction_animation')
        elif kind == 9:
            events.append('paralysis_animation')
        elif kind == 11:
            events.append('steadfast')
        elif kind == 12:
            assert value == int(trainer), ('stat animation on wrong battler', value)
            events.append('speed_animation')
        else:
            raise AssertionError(('unknown presentation event', kind, value))
    return events


def play_group(driver, elf, directory, group_index, group, move_names, output, *, suite=cases):
    name, trials = group
    presentation = suite is not cases
    check_names = (*cases.CHECKS, 'thaw')
    game = Game(driver, elf, elf, output, directory)
    def half(addr):
        return int.from_bytes(game.read(addr, 2), 'little')
    def number(symbol):
        return game.read(game.sym[symbol], 1)[0]
    try:
        game.frames(160)
        game.press(group_index + 1)
        game.snapshot('group')
        size, hp, pp, status, paralysis, moves, freeze, party_status = struct.unpack('<8I', game.read(game.sym['gInterruptLayout'], 32))
        ids = dict(zip(struct.unpack('<255H', game.read(game.sym['gInterruptMoveIds'], 510)), move_names, strict=True))
        ids[0] = 'NONE'
        rows = []
        for n, (key, trial) in enumerate(trials, 1):
            game.restore('group')
            press_trial(game, n)
            wait_for_action_menu(game, (name, key))
            actor = game.sym['gBattleMons'] + int(trial.trainer) * size
            target = game.sym['gBattleMons'] + int(not trial.trainer) * size
            def mon_moves():
                return [ids[m] for m in struct.unpack('<4H', game.read(actor + moves, 8))]
            assert mon_moves() == trial.moves() and game.read(actor + pp, 4) == bytes([10, 0, 0, 0]), (name, key, 'initial moves')
            initial_status = freeze if trial.thaw_roll is not None else paralysis if trial.paralyzed else trial.sleep
            assert game.u32(actor + status) == initial_status
            own_hp, target_hp = half(actor + hp), half(target + hp)
            select_next_move(game, 0)
            messages = turn_messages(game, (name, key))
            assert ids[half(game.sym['gInterruptChosen'])] == trial.move, (name, key, 'selected move', messages)
            assert mon_moves() == trial.moves() and game.read(actor + pp + 1, 3) == bytes(3)
            if name in ('sleep_talk', 'controls'):
                assert number('gInterruptSeenCount') == 2 and game.read(game.sym['gInterruptSeen'], 1)[0] == (trial.trainer == trial.first), (key, 'move order')
            used_count, check_count = number('gInterruptUseCount'), number('gInterruptCheckCount')
            assert used_count <= 2 and check_count <= len(check_names), (name, key, 'announcement or RNG count', used_count, check_count)
            used = [ids[m] for m in struct.unpack('<2H', game.read(game.sym['gInterruptUsed'], 4))[:used_count]]
            checks = [[check_names[tag], byte] for tag, byte in list(struct.iter_unpack('BB', game.read(game.sym['gInterruptChecks'], 8)))[:check_count]]
            history = struct.unpack('<4H', game.read(game.sym['gPolishedPlayerUsedMoves'], 8))
            flags = game.u32(actor + status)
            blockers = [kind for kind, text in zip(cases.CHECKS, ('hurt itself in its confusion', 'infatuation kept it from attacking', 'is fully paralyzed'))
                        if any(text in message for message in messages)]
            if trial.move != 'SLEEP_TALK' and any('fast asleep' in message for message in messages):
                blockers.append('sleep')
            if presentation:
                events = presentation_events(game, ids, trial.trainer)
                blockers.extend(kind for kind in ('flinch', 'recharge', 'disabled') if kind in events)
                if 'frozen' in events:
                    blockers.append('freeze')
            assert len(blockers) <= 1, (name, key, messages)
            state = dict(checks=checks, blocked=next(iter(blockers), None),
                         pp=game.read(actor + pp, 1)[0], used=used, history=[ids[m] for m in history if m])
            if suite is freeze_turns:
                count = number('gFreezeMessageCount')
                assert count <= 2, (key, 'freeze messages', count)
                at_message = game.read(game.sym['gFreezeStatusAtMessage'], 2)[:count]
                party = game.u32(game.sym['gEnemyPartyPtr' if trial.trainer else 'gPlayerPartyPtr'])
                state.update(frozen=bool(flags & freeze), party_frozen=bool(game.u32(party + party_status) & freeze),
                             status_at_message=[[bool(bits & 1), bool(bits & 2)] for bits in at_message])
                for event, text in (('frozen', 'is frozen solid!'), ('thawed', 'was defrosted!')):
                    assert any(msg.endswith(text) for msg in messages) == (event in events), (key, event, messages)
            else:
                state.update(sleep=flags & 7, paralyzed=bool(flags & paralysis), self_hit=half(actor + hp) < own_hp,
                             target_hp_lost=target_hp - half(target + hp), failed=any('but it failed' in m for m in messages))
            if suite in (confusion_turns, attraction_paralysis, flinch_recharge_turns):
                state['confusion_timer'] = number('gInterruptFinalConfusion')
                subject = 'the opposing stantler' if trial.trainer else 'slowbro'
                for event, message in (('confused', subject + ' is confused!'),
                                       ('clear_confusion', subject + ' is confused no more!'),
                                       ('self_hit', 'it hurt itself in its confusion!')):
                    assert (message in messages) == (event in events), (name, key, message, messages)
            if suite in (attraction_paralysis, flinch_recharge_turns):
                partner = 'slowbro' if trial.trainer else 'the opposing stantler'
                party = game.u32(game.sym['gEnemyPartyPtr' if trial.trainer else 'gPlayerPartyPtr'])
                attraction = number('gInterruptFinalAttraction')
                assert attraction in (0, 1 if trial.trainer else 2), (name, key, 'wrong attraction target', attraction)
                state.update(attracted=bool(attraction),
                             party_paralyzed=bool(game.u32(party + party_status) & paralysis),
                             disable_timer=number('gInterruptFinalDisable'))
                for event, message in (('in_love', f'{subject} is in love with {partner}!'),
                                       ('immobilized', f"{subject}'s infatuation kept it from attacking!"),
                                       ('paralyzed', f'{subject} is fully paralyzed!')):
                    assert any(m.replace('’', "'") == message for m in messages) == (event in events), (name, key, message, messages)
                assert any(m.endswith(' is disabled!') for m in messages) == ('disabled' in events), (name, key, messages)
            if suite is flinch_recharge_turns:
                assert game.read(game.sym['gBattlerPartyIndexes'], 4) == bytes(4), (name, key, 'unexpected replacement')
                count = number('gPendingMessageCount')
                assert count <= 1, (name, key, 'multiple interruptions', count)
                pending = number('gInterruptFinalFlags')
                state.update(speed_stage=number('gInterruptSpeedStage') - 6,
                             flags_at_message=[[bool(bits & 1), bool(bits & 2)]
                                               for bits in game.read(game.sym['gPendingAtMessage'], 2)[:count]],
                             flinched=bool(pending & 1), recharging=bool(pending & 2))
                for event, message in (('flinch', f'{subject} flinched!'), ('recharge', f'{subject} must recharge!'),
                                       ('speed_rose', f"{subject}'s speed rose!")):
                    assert any(m.replace('’', "'") == message for m in messages) == (event in events), (name, key, message, messages)
                assert not any('higher' in m or 'any more' in m for m in messages), (name, key, messages)
            if presentation:
                state['events'] = events
            wanted = suite.expected_turn(trial) if presentation else cases.expected(trial)
            assert state == wanted, (name, key, state, wanted, messages)
            rows.append((key, state))
        print(f'Passed {len(rows)} GBA turns for {name}.', flush=True)
        return suite.pack(name, rows) if presentation else cases.pack_group(name, rows)
    finally:
        game.close()


def run(driver, output, *, suite=cases):
    targets = {r['source_move']: r['target_move'] for r in release_move_records()}
    groups = list(suite.groups(targets))
    reference = json.loads(suite.REFERENCE.read_text())
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='action-interrupts-') as tmp:
        directory = Path(tmp)
        elf = link(directory, groups, targets, trace_confusion=suite is confusion_turns,
                   trace_late=suite is attraction_paralysis, trace_early=suite is flinch_recharge_turns)
        with ThreadPoolExecutor(max_workers=len(groups)) as pool:
            jobs = {}
            for i, group in enumerate(groups):
                folder = directory / group[0]
                folder.mkdir()
                jobs[group[0]] = pool.submit(play_group, driver, elf, folder, i, group, targets, output, suite=suite)
            measured = {key: future.result() for key, future in jobs.items()}
    assert measured == reference['groups'], 'Action interruptions differ from the pinned release'
    report = dict(source_commit=PIN, production_rom_sha256=hashlib.sha256((ROOT / 'pokeemerald-johto-demo.gba').read_bytes()).hexdigest(),
                  groups=measured)
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'Passed {sum(len(rows) for _, rows in groups)} trainer turns against Polished Crystal.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--sleep-presentation', dest='suite', action='store_const', const=sleep_turns)
    modes.add_argument('--confusion-turns', dest='suite', action='store_const', const=confusion_turns)
    modes.add_argument('--attraction-paralysis', dest='suite', action='store_const', const=attraction_paralysis)
    modes.add_argument('--flinch-recharge', dest='suite', action='store_const', const=flinch_recharge_turns)
    modes.add_argument('--freeze-turns', dest='suite', action='store_const', const=freeze_turns)
    parser.set_defaults(suite=cases)
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve(), suite=args.suite)
