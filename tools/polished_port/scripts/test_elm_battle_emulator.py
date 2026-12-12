"""Play Elm's source reward and battle scripts from seeded lab saves."""
import json
from pathlib import Path
import struct
import tempfile

from audit_moves_machines import ROOT, compile_probe
from build_experience_awards import FIXTURE, elm_awards
from test_cherrygrove_emulator import money
from test_johto_demo_emulator import Game, A, B, UP, DOWN
from test_new_bark_battle_emulator import choose_cell, controller, optional_trainer_shift_prompt
from test_new_bark_emulator import save_game
from test_new_bark_intro_emulator import advance, choice_prompt, layout, party, text_matches
from test_rock_smash_emulator import boot, idle
from test_violet_mart_emulator import count

BADGES = (1, 2, 4, 8, 1, 1, 1, 8, 1, 1, 1, 1, 1, 1, 1, 1)
LEVELS = ((11, 12, 13, 13, 13), (15, 16, 17, 17, 17), (24, 25, 26, 26, 26), (43, 44, 44, 45, 45, 45))


def encounter(driver, output, scenario, badges):
    code = (ROOT / 'tools/polished_port/tests/elm_battle_fixture.c').read_text()
    code = code.replace('/* CASE */', str(scenario)).replace('/* BADGES */', str(badges))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        elf = compile_probe(ROOT, tmp, code)
        game = Game(driver, elf, elf, output, tmp)
        def talk():
            game.face(UP)
            game.press(A, 40)
        def wait_for(label):
            advance(game, lambda: text_matches(game, label))
        def reload_field():
            save_game(game)
            game.command('reset')
            boot(game)
        try:
            boot(game)
            souvenir, ball, *ids = struct.unpack('<10I', game.read(game.sym['gElmFixtureIds'], 40))
            def variable(id_):
                pos = game.u32(game.sym['gSaveBlock1Ptr']) + layout()['vars'] + 2 * (id_ - 0x4000)
                return int.from_bytes(game.read(pos, 2), 'little')
            before = money(game)
            if scenario >= 9:
                recipient = party(game, details=True, rewards=True)[1]
                assert recipient['hp'] > 0 and not recipient['is_egg']
            assert game.position() == (5, 3)
            talk()
            if scenario in (4, 5):
                wait_for('PolishedEgg_ElmWaitingText')
                advance(game, lambda: idle(game))
                assert variable(ids[5]) == 0 and count(game, souvenir) == 0
                return 'first OT mismatch' if scenario == 4 else 'unhatched'
            if scenario in (6, 7):
                wait_for('PolishedElm_Full')
                advance(game, lambda: idle(game))
                reload_field()
                assert count(game, ball if scenario == 7 else souvenir) == 0 and variable(ids[5]) == 0
                if scenario == 6:
                    assert variable(ids[4]) == 3
                talk()
                wait_for('PolishedElm_ElmGiveMasterBallText1' if scenario == 7 else 'PolishedElm_ElmGiveOddSouvenirText1')
                return 'full Ball Pocket' if scenario == 7 else 'full Item Pocket'
            gift = ball if scenario == 3 else souvenir
            wait_for('PolishedElm_ElmGiveMasterBallText1' if scenario == 3 else 'PolishedElm_ElmGiveOddSouvenirText1')
            choice_prompt(game, 'PolishedElm_ElmAskBattleText')
            game.press(DOWN, 12)
            game.press(A, 40)
            wait_for('PolishedElm_ElmRefusedBattleText')
            advance(game, lambda: idle(game))
            reload_field()
            assert variable(ids[5]) == 1 and count(game, gift) == 1
            talk()
            choice_prompt(game, 'PolishedElm_ElmAskBattleText')
            game.press(A, 40)
            advance(game, lambda: controller(game, 'HandleInputChooseAction'))
            team = scenario if scenario < 4 else 0
            trainer = int.from_bytes(game.read(game.sym['gTrainerBattleParameter'] + 2, 2), 'little')
            assert trainer == ids[team], (scenario, trainer, ids[team])
            levels = tuple(mon['level'] for mon in party(game, enemy=True))
            assert levels == LEVELS[team], (scenario, levels)
            won = scenario == 0 or scenario >= 9
            if won:
                evolution = scenario >= 12
                cancelled = scenario in (13, 15)
                animation_in_battle = None
                reserve_during = None
                for _ in range(1600):
                    if text_matches(game, 'PolishedElm_ElmAfterBattleText'):
                        break
                    if evolution and game.u32(game.sym['gMain'] + 4) == game.sym['CB2_EvolutionSceneUpdate'] | 1:
                        animation_in_battle = bool(game.u32(game.sym['sBattleEvolution']))
                        if cancelled:
                            game.frames(20, B)
                            game.press(B, 1)
                        else:
                            game.press(A, 20)
                    elif optional_trainer_shift_prompt(game):
                        game.press(B, 25)
                    elif controller(game, 'HandleInputChooseAction'):
                        if evolution and reserve_during is None and int.from_bytes(game.read(game.sym['gBattlerPartyIndexes'] + 2, 2), 'little') > 0:
                            reserve_during = party(game)[1]['species']
                        choose_cell(game, 'gActionSelectionCursor', 0)
                    elif controller(game, 'HandleInputChooseMove'):
                        choose_cell(game, 'gMoveSelectionCursor', 0)
                    else:
                        game.press(A, 30)
                else:
                    raise AssertionError('Elm trainer win did not return to the lab')
                assert game.read(game.sym['gBattleOutcome'], 1) == bytes([1]) and money(game) > before
            else:
                choose_cell(game, 'gActionSelectionCursor', 3)
                advance(game, lambda: controller(game, 'PlayerHandleYesNoInput'))
                game.press(DOWN, 12)
                game.press(A, 40)
                wait_for('PolishedElm_ElmAfterBattleText')
                assert game.read(game.sym['gBattleOutcome'], 1) == bytes([2]) and money(game) == before
            advance(game, lambda: idle(game))
            reload_field()
            assert variable(ids[5]) == 2 and count(game, gift) == 1 and game.position() == (5, 3)
            assert all(m['hp'] == m['max_hp'] and not m['status'] for m in party(game, details=True))
            talk()
            if scenario == 3:
                wait_for('PolishedElm_ElmGiveOddSouvenirText1')
                advance(game, lambda: idle(game))
                assert count(game, souvenir) == 1 and count(game, ball) == 1
                talk()
            wait_for('PolishedElm_ElmText_CallYou')
            if scenario >= 12:
                old, evolved = ids[6:]
                saved = party(game)[1]
                during = evolved if scenario == 12 else old
                after = old if cancelled else evolved
                assert animation_in_battle == (scenario < 14) and (reserve_during, saved['species'], saved['level']) == (during, after, 20), (
                    scenario, animation_in_battle, reserve_during, saved)
                return dict(evolution='deferred' if scenario >= 14 else 'during battle',
                            cancelled=cancelled, after_first_faint=reserve_during, after_continue=saved['species'])
            if scenario >= 9:
                mode = scenario - 9
                cases = list(elm_awards(mode))
                original = json.loads(FIXTURE.read_text())['awards'][-15:][5 * mode:5 * (mode + 1)]
                assert len(original) == len(cases) == 5
                gained = sum(amount for amount, _, _ in original)
                evs = [sum((packed >> (2 * i)) & 3 for _, _, packed in original) for i in range(6)]
                saved = party(game, rewards=True)[1]
                assert (saved['experience'] - recipient['experience'], saved['level']) == (gained, 50), (mode, recipient, saved, gained)
                assert saved['evs'] == [a + b for a, b in zip(recipient['evs'], evs, strict=True)], (mode, saved, evs)
                return dict(mode=('old', 'new', 'no')[mode], saved_experience_gain=gained, saved_evs=evs)
            return {'team': team + 1, 'levels': list(levels), 'outcome': 'win' if won else 'forfeit',
                    'gift': 'Master Ball' if scenario == 3 else 'Odd Souvenir', 'saved': True}
        finally:
            game.close()


def replay(driver, output):
    return [encounter(driver, output, index, badges) for index, badges in enumerate(BADGES)]
