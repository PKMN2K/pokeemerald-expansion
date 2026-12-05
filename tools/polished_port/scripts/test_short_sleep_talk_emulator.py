#!/usr/bin/env python3
"""Compare short Sleep Talk selections and complete trainer turns with the pinned cartridge."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import tempfile

from audit_moves_machines import compile_probe
from build_pokemon_learnsets import PIN, ROOT
from test_johto_demo_emulator import A, Game
from test_new_bark_battle_emulator import controller
from test_new_bark_intro_emulator import party
from trainer_pivot_cases import L_BUTTON, R_BUTTON, release_move_records, wait_for_action_menu
from trainer_transform_cases import battle_message, select_next_move

REFERENCE = ROOT/'tools/polished_port/fixtures/battle_logic/short_sleep_talk.json'
CASES = [(trainer, slot, kind, first) for trainer in (False, True) for slot in (0, 1)
         for kind in ('skill_swap', 'no_guard', 'excluded', 'solo') if not (slot and kind == 'solo')
         for first in (True, False)]


def case_name(trainer, slot, kind, first):
    return f'{"trainer" if trainer else "player"}_slot{slot + 1}_{kind}_{"first" if first else "second"}'


def turn_messages(game, name):
    messages = []
    for _ in range(1200):
        msg = ' '.join(battle_message(game).lower().split())
        if msg and (not messages or msg != messages[-1]):
            messages.append(msg)
        if controller(game, 'HandleInputChooseAction'):
            return messages
        game.press(A, 5)
    raise AssertionError((name, 'next turn', messages))


def run(driver, output):
    reference = json.loads(REFERENCE.read_text())
    rows = release_move_records()
    code = (ROOT/'tools/polished_port/tests/short_sleep_talk_fixture.c').read_text()
    code = code.replace('/* PARTNER MOVES */', ', '.join(r['target_move'] for r in rows))
    cases = [f'{{{int(trainer)}, {slot}, {int(first)}, {"ORDINARY" if kind == "skill_swap" else kind.upper()}}}'
             for trainer, slot, kind, first in CASES]
    code = code.replace('/* LIVE CASES */', ',\n'.join(cases))
    output.mkdir(parents=True, exist_ok=True)
    observed = {}
    with tempfile.TemporaryDirectory(prefix='short-sleep-talk-') as tmp:
        directory = Path(tmp)
        elf = compile_probe(ROOT, directory, code, wrap=('BufferStringBattle',))
        game = Game(driver, elf, elf, output, directory)
        try:
            game.frames(170)
            checks = struct.unpack('<4I', game.read(game.sym['gShortTalkChecks'], 16))
            assert checks == (1, 0, 0, 510), checks
            slots = {str(i + 1): list(game.read(game.sym['gShortTalkSlots'] + len(rows) * i, len(rows))) for i in range(2)}
            assert slots == reference['slots'] and checks[3] == reference['disabled_failures']
            game.snapshot('short-talk-fixture')
            size, hp, pp, status, ability, stages, speed, pack, regen, guard, intimidate, talk, splash = struct.unpack(
                '<13I', game.read(game.sym['gShortTalkLayout'], 52))
            player = game.sym['gBattleMons']
            enemy = player + size
            for index, (trainer, slot, kind, first) in enumerate(CASES, 1):
                name = case_name(trainer, slot, kind, first)
                caller, target = (enemy, player) if trainer else (player, enemy)
                game.restore('short-talk-fixture')
                game.press(index & 7 | (R_BUTTON if index & 8 else 0) | (L_BUTTON if index & 16 else 0))
                wait_for_action_menu(game, name)
                caller_speed = int.from_bytes(game.read(caller + speed, 2), 'little')
                target_speed = int.from_bytes(game.read(target + speed, 2), 'little')
                assert (caller_speed > target_speed) == first and caller_speed != target_speed, (name, caller_speed, target_speed)
                hp_before = int.from_bytes(game.read(target + hp, 2), 'little')
                assert game.u32(caller + status) == 3 and party(game, enemy=True)[0]['item'] == pack, name
                assert game.read(caller + pp + slot, 1) == bytes([10]), name
                assert game.read(game.sym['gPolishedPlayerUsedMoves'], 8) == bytes(8), name
                select_next_move(game, 0 if trainer else slot)
                messages = turn_messages(game, name)
                talk_at = next(i for i, msg in enumerate(messages) if 'used sleep talk' in msg)
                splash_at = next(i for i, msg in enumerate(messages) if 'used splash' in msg)
                assert (talk_at < splash_at) == first, (name, messages)
                hp_lost = hp_before - int.from_bytes(game.read(target + hp, 2), 'little')
                failed = any('but it failed' in m for m in messages)
                missed = any('avoided' in m or 'missed' in m for m in messages)
                # An empty called slot prints the previous move name again. Count
                # actual announcements even when consecutive text is identical.
                count = game.read(game.sym['gShortTalkCount'], 1)[0]
                assert count == (1 if failed else 2), (name, count, messages)
                assert game.read(game.sym['gShortTalkWrongName'], 1) == bytes(1), (name, 'wrong displayed move name')
                announced = struct.unpack('<2H', game.read(game.sym['gShortTalkAnnouncements'], 4))
                assert announced[:count] == ((talk,) if failed else (talk, 0)), (name, announced, messages)
                assert not (failed and missed) and (failed or missed or hp_lost), (name, messages, hp_lost)
                assert not any('swapped abilities' in m or 'eject pack!' in m for m in messages), (name, messages)
                assert game.read(game.sym['gBattlerPartyIndexes'], 4) == bytes(4), name
                assert party(game, enemy=True)[0]['item'] == pack, name
                assert int.from_bytes(game.read(player + ability, 2), 'little') == (guard if kind == 'no_guard' else regen), name
                assert int.from_bytes(game.read(enemy + ability, 2), 'little') == intimidate, name
                assert game.read(enemy + stages, 1) == bytes([6]), name
                history = struct.unpack('<4H', game.read(game.sym['gPolishedPlayerUsedMoves'], 8))
                assert history == (splash if trainer else talk, 0, 0, 0), (name, history)
                observed[name] = dict(
                    outcome='no_candidate' if failed else 'miss' if missed else 'hit', target_hp_lost=hp_lost,
                    caller_pp=game.read(caller + pp + slot, 1)[0], partner_pp=game.read(caller + pp + 1 - slot, 1)[0],
                    sleep_turns=game.u32(caller + status), pack='retained', known_moves=['SPLASH' if trainer else 'SLEEP_TALK'])
                assert observed[name] == reference['contexts'][name], (name, observed[name], messages)
        finally:
            game.close()
    report = dict(source_commit=PIN, production_rom_sha256=hashlib.sha256((ROOT/'pokeemerald-johto-demo.gba').read_bytes()).hexdigest(),
                  slots=slots, disabled_failures=checks[3], contexts=observed)
    (output/'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'Passed 1,020 short Sleep Talk selections and {len(observed)} trainer battles.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.driver.resolve(), args.output.resolve())
