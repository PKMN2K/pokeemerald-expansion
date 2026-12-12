#!/usr/bin/env python3
"""Walk from Violet City and replay the cemetery encounter with and without SilphScope2."""
import argparse
from functools import lru_cache
import hashlib
import json
import struct
import tempfile
from pathlib import Path

from audit_moves_machines import ROOT, compile_probe
from build_new_bark import source_files
import build_mon_pictures as art
from build_pokemon_learnsets import PIN
from build_field_context_reference import reference, REFERENCE_SHA256
from test_academy_emulator import wait_for
from test_cherrygrove_emulator import enter, extra_layout, flag, interact, leave, map_id, sea_step
from test_johto_demo_emulator import A, B, DOWN, LEFT, UP, Game
from test_new_bark_battle_emulator import choose_cell, controller
from test_new_bark_emulator import actors, map_data, save_game, walk
from test_new_bark_intro_emulator import advance, layout, party, script_active, task_active, text_matches
from test_rock_smash_emulator import boot, idle
from test_violet_mart_emulator import count, select_bag_item


@lru_cache
def battle_art():
    files = art.read_inputs()
    ghost = next(art.source_frames(source_files()['gfx/battle/ghost.png'], True))
    path = 'gfx/pokemon/typhlosion_hisuian/'
    typhlosion = next(art.source_frames(files[path + 'front.png'], True))
    return (b''.join(art.tile_bytes(ghost)), b''.join(art.tile_bytes(typhlosion)),
            [art.colors(files[path + palette + '.pal']) for palette in ('normal', 'shiny')])


def check_sprite(game, sprite_size, scoped):
    ghost, typhlosion, palettes = battle_art()
    sprite = game.read(game.sym['gBattlerSpriteIds'] + 1, 1)[0]
    attr = int.from_bytes(game.read(game.sym['gSprites'] + sprite_size * sprite + 4, 2), 'little')
    assert game.read(0x6010000 + (attr & 0x3ff) * 32, 2048) == (typhlosion if scoped else ghost)
    assert game.read(game.sym['gPlttBufferUnfaded'] + (16 + (attr >> 12)) * 32, 32) in palettes


def battle_menu(game):
    return controller(game, 'HandleInputChooseAction')


def investigate(game, house):
    interact(game, house, (0, 2), UP, 'PolishedShrine_OldShrine')
    advance(game, lambda: text_matches(game, 'PolishedShrine_Ah'))
    # B advances the intro without opening Fight on the first input frame.
    for _ in range(400):
        if battle_menu(game):
            return
        game.press(B, 12)
    raise AssertionError('Shrine did not start a battle')


def use_ball(game, ball):
    choose_cell(game, 'gActionSelectionCursor', 1)
    wait_for(game, lambda: task_active(game, 'Task_BagMenu_HandleInput'), 'battle Bag')
    game.frames(90)
    select_bag_item(game, ball, pocket=1)
    game.press(A, 120)


def finish(game, label=None):
    for _ in range(400):
        if label and text_matches(game, label):
            advance(game, lambda: idle(game))
            return
        if idle(game) and not label:
            return
        game.press(B, 24)
    raise AssertionError(('Shrine exit', label, game.position(), party(game)))


def check_campaign_shrine(game, city, checks):
    """Follow a player-created save into the unscoped encounter on the shipping ROM."""
    outside = map_data('PolishedVioletOutskirts')
    house = map_data('PolishedVioletOutskirtsHouse')
    # The cemetery is on the far side of Violet's pond.
    walk(game, city, (21, 10))
    game.face(DOWN)
    game.press(A)
    advance(game, lambda: bool(game.read(game.sym['gPlayerAvatar'], 1)[0] & 8) and not script_active(game))
    game.frames(180)
    assert game.position() == (21, 11)
    water = [(extra_layout()['poliwag'], 15), (extra_layout()['poliwag'], 20), (extra_layout()['poliwhirl'], 20)]
    for direction in [LEFT] * 7 + [UP] * 4:
        sea_step(game, direction, water_table=water, area='violet')
    assert game.position() == (14, 7)
    walk(game, city, (10, 0))
    game.step(UP)
    game.frames(60)
    assert game.map_number() == map_id(game, outside)
    from test_route31_emulator import travel
    travel(game, outside, (21, 10), [])
    enter(game, outside, house)
    advance(game, lambda: idle(game))
    investigate(game, house)
    opponent = party(game, enemy=True, details=True)[0]
    assert opponent['level'] == 60
    choose_cell(game, 'gActionSelectionCursor', 3)
    finish(game, 'PolishedShrine_NotSafeHere')
    assert 1 not in actors(game)
    game.screenshot('violet-shrine-campaign')
    checks.append('The campaign party reaches the cemetery from Violet City and escapes the unidentified level-60 ghost')
    print('PASS: campaign Violet shrine escape', flush=True)


def walking_cycle(game, counter):
    def state():
        base = game.u32(game.sym['gSaveBlock1Ptr'])
        offset = layout()['vars'] + 2 * (counter - 0x4000)
        return int.from_bytes(game.read(base + offset, 2), 'little'), party(game, friendship=True)[0]['friendship']
    assert state() == (254, 98)
    game.step(DOWN)
    advance(game, lambda: idle(game))
    assert state() == (254, 98), state()  # The Repel expiration consumes this step.
    game.step(UP)
    assert state() == (255, 98), state()
    save_game(game)
    game.command('reset')
    boot(game)
    assert state() == (255, 98)
    game.step(DOWN)
    assert state() == (0, 100), state()
    game.step(UP)
    assert state() == (1, 100), state()


def attack(game):
    choose_cell(game, 'gActionSelectionCursor', 0)
    wait_for(game, lambda: controller(game, 'HandleInputChooseMove'), 'move menu')
    choose_cell(game, 'gMoveSelectionCursor', 0)


def run_case(driver, output, scoped):
    city, outside, house = [map_data('Polished' + name) for name in
                            ('VioletCity', 'VioletOutskirts', 'VioletOutskirtsHouse')]
    with tempfile.TemporaryDirectory(prefix='polished-shrine-') as tmp:
        directory = Path(tmp)
        fixture = (ROOT/'tools/polished_port/tests/violet_shrine_fixture.c').read_text()
        elf = compile_probe(ROOT, directory, fixture.replace('/* SCOPE */', str(int(scoped))))
        game = Game(driver, elf, elf, output, directory)
        try:
            boot(game)
            ball, typhlosion, caught, caretaker, ghost, national, seen, owned, counter, sprite_size = struct.unpack(
                '<10I', game.read(game.sym['gShrineFixtureIds'], 40))

            def dex(offset):
                base = game.u32(game.sym['gSaveBlock1Ptr']) + offset
                bit = national - 1
                return bool(game.read(base + bit // 8, 1)[0] & (1 << (bit % 8)))

            if not scoped:
                walking_cycle(game, counter)
            assert game.map_number() == map_id(game, city)
            game.step(UP)
            game.step(UP)
            game.frames(60)
            assert game.map_number() == map_id(game, outside), game.position()
            enter(game, outside, house)
            advance(game, lambda: text_matches(game, 'PolishedShrine_NotAlone'))
            advance(game, lambda: idle(game))
            assert 1 not in actors(game)
            investigate(game, house)
            opponent = party(game, enemy=True, details=True)[0]
            assert (opponent['species'], opponent['level']) == (typhlosion, 60), opponent
            assert bool(game.u32(game.sym['gBattleTypeFlags']) & ghost) == (not scoped)
            assert dex(seen) == scoped and not dex(owned)
            check_sprite(game, sprite_size, scoped)
            game.snapshot('shrine-fight')
            if scoped:
                before = party(game, rewards=True)[0]
                attack(game)
                finish(game, 'PolishedShrine_StillAPresence')
                after = party(game, rewards=True)[0]
                assert not flag(game, caught) and dex(seen) and not dex(owned)
                assert [b - a for a, b in zip(before['evs'], after['evs'])] == [0, 0, 0, 0, 3, 0]
                assert before['experience'] == after['experience']  # The winner is level 100.
                game.restore('shrine-fight')
            else:
                before = party(game, details=True)[0]
                attack(game)
                for _ in range(300):
                    if battle_menu(game):
                        break
                    game.press(B, 12)
                assert battle_menu(game)
                after = party(game, details=True)[0]
                enemy = party(game, enemy=True, details=True)[0]
                assert (before['hp'], before['pp'], opponent['hp'], opponent['pp']) == (
                    after['hp'], after['pp'], enemy['hp'], enemy['pp'])

                use_ball(game, ball)
                # Dismiss the refusal and exit the Bag. The battle is still on turn one.
                for _ in range(40):
                    if battle_menu(game) and not task_active(game, 'Task_BagMenu_HandleInput'):
                        break
                    game.press(B, 30)
                assert count(game, ball) == 2
                assert not flag(game, caught) and len(party(game)) == 1
            assert battle_menu(game)
            choose_cell(game, 'gActionSelectionCursor', 3)
            label = 'PolishedShrine_' + ('StillAPresence' if scoped else 'NotSafeHere')
            finish(game, label)
            assert not flag(game, caught) and dex(seen) == scoped and not dex(owned)
            interact(game, house, (0, 2), UP, label)
            advance(game, lambda: idle(game))
            leave(game, house, outside, int(scoped))
            enter(game, outside, house)
            advance(game, lambda: idle(game))
            investigate(game, house)
            if scoped:
                use_ball(game, ball)
                finish(game)
                assert flag(game, caught) and dex(seen) and dex(owned) and 1 in actors(game)
                result = party(game, details=True)[1]
                assert (result['species'], result['level'], result['met_landmark']) == (typhlosion, 60, 9), result
                assert count(game, ball) == 1
                interact(game, house, (2, 4), UP, 'PolishedShrine_FirstThanks')
                advance(game, lambda: idle(game))
                assert flag(game, caretaker)
                save_game(game)
                game.command('reset')
                boot(game)
                assert game.map_number() == map_id(game, house)
                assert flag(game, caught) and flag(game, caretaker) and dex(owned) and 1 in actors(game)
                assert party(game, details=True)[1] == result and count(game, ball) == 1
                interact(game, house, (2, 4), UP, 'PolishedShrine_CaretakerThankYou')
                advance(game, lambda: idle(game))
                interact(game, house, (0, 2), UP, 'PolishedShrine_OldShrine')
                advance(game, lambda: idle(game))
            print('PASS Violet shrine ' + ('revealed, caught and reloaded' if scoped else 'unidentified, refused capture and retried'), flush=True)
        finally:
            game.close()


def check_grass(driver, output):
    source = reference()
    def three_periods(row):
        return ', '.join('{' + ', '.join(map(str, row[i:i + 7])) + '}' for i in range(0, 21, 7))
    from test_suite3_contexts_emulator import draws, first_bytes
    selections = []
    for first, seed in enumerate(first_bytes()):
        stream = draws(seed)
        byte = next(stream) & 255
        assert byte == first
        while byte >= 200:
            byte = next(stream) & 255
        slot = next(i for i, limit in enumerate(source['grass_limits']) if byte % 100 < limit)
        selections.append(f'{{{seed}, {slot}, {next(stream)}}}')
    species = three_periods(['SPECIES_' + name for name in source['species']])
    levels = ',\n'.join('{' + three_periods(row) + '}' for row in source['levels'])
    code = (ROOT/'tools/polished_port/tests/outskirts_grass.c').read_text()
    with tempfile.TemporaryDirectory(prefix='polished-outskirts-grass-') as tmp:
        directory = Path(tmp)
        code = code.replace('/* SPECIES */', species).replace('/* LEVELS */', levels)
        elf = compile_probe(ROOT, directory, code.replace('/* DRAWS */', ', '.join(selections)))
        game = Game(driver, elf, elf, output, directory)
        try:
            wait_for(game, lambda: game.read(game.sym['gGrassReady'], 1) == b'\1', 'badge-level grass tables')
            checks = struct.unpack('<2I', game.read(game.sym['gGrassResult'], 8))
            assert checks == (17 * 3 * 12, 256), checks
        finally:
            game.close()
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    for scoped in (False, True):
        run_case(args.driver.resolve(), output, scoped)
    grass = check_grass(args.driver.resolve(), output)
    report = dict(source_commit=PIN, field_reference_sha256=REFERENCE_SHA256, grass_checks=grass[0], grass_first_bytes=grass[1], production_rom_sha256=hashlib.sha256(
        (ROOT/'pokeemerald-johto-demo.gba').read_bytes()).hexdigest(), level=60,
        species='Hisuian Typhlosion', exit_tiles=2, refused_master_ball=True,
        escapes=['unidentified', 'revealed'], retried_on_reentry=True, caught_landmark=9,
        caretaker_survives_reset=True, scope_seeded=True, ghost_attack_spends_pp=False, source_sprites_in_vram=2,
        revealed_knockout_special_attack_evs=3, pokedex_seen_on_reveal=True, unidentified_seen=False,
        friendship_steps=[254, 255, 0, 1], walking_award=2, expires_repel_before_count=True)
    (output/'report.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
