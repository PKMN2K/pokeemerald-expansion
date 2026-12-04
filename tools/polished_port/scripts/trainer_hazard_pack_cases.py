"""Party and field setups for a trainer's Eject Pack after entry hazards."""
import json
import struct
from typing import NamedTuple

from test_johto_demo_emulator import A, B, DOWN, LEFT, START, Game
from test_new_bark_battle_emulator import controller, task_active
from test_new_bark_intro_emulator import party
from trainer_pivot_cases import (ENTRY_PACK_REFERENCE, L_BUTTON, SELECT, choices_digest, release_move_records,
                                 replay_entry_pack_chart, reserve_move_ids, switch_to_second_mon, wait_for_action_menu)
from trainer_transform_cases import battle_message, select_next_move

HAZARD_PACK_REFERENCE = ENTRY_PACK_REFERENCE.with_name('trainer_hazard_pack_reserves.json')


class HazardPack(NamedTuple):
    spikes: int
    toxic: int
    entrant: str = 'grounded'

    @property
    def species(self):
        return 'QWILFISH' if self.entrant in ('absorber', 'boots') else 'GYARADOS'

    @property
    def item(self):
        if self.entrant == 'boots':
            return 'HEAVY_BOOTS'
        return 'NONE' if self.entrant in ('airborne', 'absorber') else 'IRON_BALL'

    def setup_keys(self, scenes):
        modes = ('grounded', 'airborne', 'absorber', 'boots', 'poisoned', 'faints')
        return self.spikes | (self.toxic << 2) | (int(scenes) << 4) | (modes.index(self.entrant) << 5)


HAZARD_PACKS = {'spikes': HazardPack(1, 0), 'toxic_spikes': HazardPack(0, 1), 'both': HazardPack(1, 1)}
HAZARD_CONTROLS = {
    f'layers_{s}_{t}': HazardPack(s, t) for s in range(4) for t in range(3)
    if (s or t) and HazardPack(s, t) not in HAZARD_PACKS.values()
}
HAZARD_CONTROLS.update({
    'airborne': HazardPack(3, 2, 'airborne'),
    'absorbs_toxic_spikes': HazardPack(0, 2, 'absorber'),
    'absorbs_after_spikes': HazardPack(2, 2, 'absorber'),
    'boots': HazardPack(3, 2, 'boots'),
    'already_poisoned': HazardPack(0, 2, 'poisoned'),
    'spikes_knockout': HazardPack(3, 2, 'faints'),
})


def hazard_group(hazard):
    if hazard.spikes and hazard.toxic:
        return 'both'
    return 'spikes' if hazard.spikes else 'toxic_spikes'


def field_observation(recorded):
    return {k: v for k, v in recorded.items() if k not in ('base_species', 'choices_sha256')}


def replay(driver, elf, directory, output, context):
    group, setting = context.rsplit('_', 1)
    scenes = setting == 'on'
    release = json.loads(HAZARD_PACK_REFERENCE.read_text())
    expected = json.loads(ENTRY_PACK_REFERENCE.read_text())['choices']['GEODUDE']
    target = release['contexts'][context]
    assert choices_digest(expected) == target['choices_sha256'], context
    identities = release_move_records()
    game = Game(driver, elf, elf, output, directory)
    try:
        game.frames(160)
        game.press(START | SELECT | DOWN | LEFT | B)
        game.snapshot('hazard-options')
        ids = reserve_move_ids(game)
        history, indexes = game.sym['gPolishedPlayerUsedMoves'], game.sym['gBattlerPartyIndexes']
        ready = game.sym['gEntryPackReady']
        battle_mon = game.sym['gBattleMons']
        hp_offset = game.u32(game.sym['gPivotLayout'] + 8 * 4)
        pack = game.u32(game.sym['gPivotLayout'] + 11 * 4)
        cursor = game.sym['gPartyMenu'] + game.u32(game.sym['gPivotLayout'])
        size, status_offset, poison, toxic = struct.unpack('<4I', game.read(game.sym['gHazardPackLayout'], 16))
        markers = game.sym['gHazardPackLayerUnits']
        units = [int.from_bytes(game.read(markers + i * size, size), 'little') for i in range(2)]
        assert all(unit and unit.bit_count() == 1 for unit in units)

        def layers():
            bits = int.from_bytes(game.read(game.sym['gSideTimers'], size), 'little')
            return tuple((bits // unit) & 15 for unit in units)

        def configure(hazard):
            game.restore('hazard-options')
            game.press(hazard.setup_keys(scenes))
            game.snapshot('hazard-parties')

        def decision(index, hazard, name, rows, scores):
            game.restore('hazard-parties')
            game.press((index & ~START) | (L_BUTTON if index & START else 0), 1)
            wait_for_action_menu(game, name)
            assert game.read(indexes, 4) == bytes(4) and layers() == (0, 0), name
            trainer = party(game, enemy=True, details=True)
            candidate_move = ids[identities[(index - 1) // 2]['target_move'].removeprefix('MOVE_')]
            assert len(trainer) == 4 and trainer[0]['item'] == pack and trainer[1]['hp'] == 0, (name, 'trainer party', [(m['species'], m['item'], m['hp']) for m in trainer])
            assert trainer[2]['moves'][0] == candidate_move and trainer[3]['moves'][0] == ids['THUNDERBOLT'], name
            previous = (ids['SPLASH'], 0, 0, 0)
            for turn in range(1, hazard.spikes + hazard.toxic + 1):
                select_next_move(game, 0)  # Splash while Geodude lays a layer.
                wait_for_action_menu(game, name)
                assert sum(layers()) == turn, (context, name, 'layers laid', turn, layers())
            assert layers() == (hazard.spikes, hazard.toxic), name
            assert game.read(indexes, 4) == bytes(4), (context, name, 'active parties before choosing switch', game.read(indexes, 4).hex())
            switch_to_second_mon(game, history, cursor, previous, name)
            faint = hazard.entrant == 'faints'
            before_cleanup = 0
            saw_drop = saw_pack = False
            for _ in range(850):
                msg = battle_message(game).lower()
                saw_drop |= 'attack fell' in msg or ('cuts' in msg and 'attack' in msg)
                saw_pack |= 'eject pack!' in msg
                player, replacement = struct.unpack('<2H', game.read(indexes, 4))
                if faint and player == 1 and game.read(battle_mon + hp_offset, 2) == bytes(2):
                    before_cleanup |= game.u32(battle_mon + status_offset)
                if game.u32(ready) or (faint and player == 1 and task_active(game, 'Task_HandleChooseMonInput')):
                    assert player == 1 and replacement == 0 and game.read(history, 8) == bytes(8), (context, name, 'party and history', player, replacement, msg)
                    hp = int.from_bytes(game.read(battle_mon + hp_offset, 2), 'little')
                    status = game.u32(battle_mon + status_offset)
                    spikes, toxic_spikes = layers()
                    held = party(game, enemy=True)[0]['item']
                    assert held == (pack if faint else 0), (context, name, 'Pack', held, hp, status, replacement, msg)
                    assert saw_drop == saw_pack == (not faint), (context, name, saw_drop, saw_pack, msg)
                    state = dict(hp=hp, status={0: 'healthy', poison: 'poison', toxic: 'toxic'}[status],
                                 spikes=spikes, toxic_spikes=toxic_spikes, pack='retained' if faint else 'consumed')
                    if faint:
                        assert hp == 0 and not game.u32(ready), (name, hp)
                        assert party(game, details=True)[1]['status'] == status, (name, status)
                        state['status_before_faint_cleanup'] = {0: 'healthy', poison: 'poison', toxic: 'toxic'}[before_cleanup]
                        return state, {}, set()
                    assert hp and game.u32(ready), (name, hp)

                    def check_field_after_send(key):
                        assert int.from_bytes(game.read(indexes, 2), 'little') == 1, (context, key, 'player slot')
                        assert int.from_bytes(game.read(battle_mon + hp_offset, 2), 'little') == hp, (context, key, 'HP')
                        assert game.u32(battle_mon + status_offset) == status and layers() == (spikes, toxic_spikes), (context, key, 'field')

                    choices, sent = replay_entry_pack_chart(game, context, index % 2 == 0, rows, ids, scores,
                                                            holder_slot=0, backup=ids['THUNDERBOLT'], known=bytes(8),
                                                            after_send=check_field_after_send)
                    return state, choices, sent
                assert not controller(game, 'HandleInputChooseAction'), (context, name, 'missing Pack or faint', msg)
                game.press(A, 8)
            raise AssertionError((context, name, 'entry did not resolve', battle_message(game)))

        observed, sent_in = {}, set()
        configure(HAZARD_PACKS[group])
        for index in (1, 2):
            state, chart, sent = decision(index, HAZARD_PACKS[group], context, identities, expected)
            assert state == field_observation(target), (context, state, target)
            observed.update(chart)
            sent_in.update(sent)
        assert sent_in == {row['source_move'] for row in identities}, context
        primary_state = state
        controls = {}
        row = next(row for row in identities if row['source_move'] == 'THUNDERPUNCH')
        index = 2 * row['source_id'] - 1
        move = row['source_move']
        for label, hazard in HAZARD_CONTROLS.items():
            if hazard_group(hazard) != group:
                continue
            name = label + '_' + setting
            configure(hazard)
            source = release['controls'][name]
            state, choices, _ = decision(index, hazard, name, [row], {move: source['choice']})
            controls[name] = {**state, 'choice': choices.get(move)}
            assert controls[name] == field_observation(source), (name, controls[name], source)
        print(f'Passed {context} with {len(observed)} reserve choices and {len(controls)} hazard controls.', flush=True)
        return dict(choices=observed, state=primary_state, controls=controls)
    finally:
        game.close()
