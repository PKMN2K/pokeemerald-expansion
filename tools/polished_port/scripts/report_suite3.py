#!/usr/bin/env python3
"""Verify Suite 3 against the build, emulator and battle evidence from one CI run."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

import build_battle_completion_plan as plan
import build_battle_suite as coverage
import build_trainer_attributes as trainers
import run_attack_suite as battle
from build_pokemon_base_data import MANIFEST as SPECIES_BASE_DATA
from build_pokemon_learnsets import MOVE_IDENTITIES
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from build_experience_awards import EXPERIENCE_DIGEST
from build_field_context_reference import REFERENCE_SHA256 as FIELD_CONTEXT_DIGEST
from build_battle_settlements import SETTLEMENT_DIGEST
from trainer_hazard_pack_cases import HAZARD_CONTROLS, HAZARD_PACK_REFERENCE, HAZARD_PACKS, field_observation, hazard_group
from trainer_move_history_cases import CALLED_MOVES
import trainer_skill_swap_pack_cases as skill_swap
import trainer_called_skill_swap_pack_cases as called_swap
import trainer_delayed_trace_cases as delayed_trace
import test_short_sleep_talk_emulator as short_talk
import three_move_sleep_talk as triples
import four_move_sleep_talk as full_talk
import action_interrupt_cases as interrupts
import attraction_paralysis
import flinch_recharge_turns
import rampage_turns
import confusion_duration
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
import fire_grass_absorption
import bulletproof_turns
import soundproof_turns
import direct_attack_turns
import substitute_attacks
import screen_attacks
import water_absorption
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
import confusion_damage
import confusion_turns
import freeze_turns
from trainer_pivot_cases import (ENTRY_PACK_REFERENCE, HIT_PIVOT_REFERENCE, ITEM_PIVOT_REFERENCE, RESERVE_REFERENCE, TELEPORT_REFERENCE,
                                 TRACE_PACK_REFERENCE, TRACE_PACKS, choices_digest, reserve_move_catalog)
import basic_ai_field_cases as basic_cases
import smart_ai_reactive_cases as reactive_cases
import smart_ai_matchup_cases as matchup_cases
import smart_ai_tactics_cases as tactics_cases

# Paths below are relative to the production emulator artifact. Each probe
# writes its result only after its assertions pass. The full battle catalog is
# required in addition to these distinguishing cases from each owned domain.
DOMAIN_CHECKS = {
    'setup': (
        ['violet-shrine/report.json', 'trainer-roster/report.json', 'experience-awards/report.json', 'new-bark/departure-branches.json', 'suite3-contexts/report.json', 'battle-systems/report.json', 'new-bark/sprout-validation.json', 'new-bark/falkner-validation.json',
         'shift-source/shift-switch-validation.json', 'shift-native/shift-switch-validation.json'],
        ['Polished systems trainer generation preserves source slots stats gender and friendship',
         'Polished systems trainer ability selection uses source species byte trainer ID and one based slot']),
    'capture_escape': (
        ['violet-shrine/report.json', 'new-bark/departure-branches.json', 'suite3-contexts/report.json', 'capture-storage/report.json', 'escape-storage/report.json', 'shift-source/shift-switch-validation.json',
         'shift-native/shift-switch-validation.json'],
        ['Polished Dusk Ball triples catch probability in Dark Cave and uses normal odds in Sprout Tower',
         'Polished systems Friend Ball delivers source friendship with capture EXP',
         'Polished escape resolves inclusive random boundaries and repeated attempts through Run']),
    'rewards': (
        ['violet-shrine/report.json', 'suite3-contexts/report.json', 'factory-points/report.json', 'friendship-storage/report.json', 'new-bark/battle-loss.json',
         'experience-awards/report.json', 'new-bark/departure-branches.json', 'new-bark/battle-forfeit.json', 'new-bark/falkner-validation.json'],
        ['Polished systems EXP combines participant and held share fractions before rounding',
         'Polished systems Safari rewards exclude the unsent lead and retain held shares']),
    'ai': (
        ['suite3-contexts/report.json', 'trainer-hit-pivots/report.json', 'trainer-item-pivots/report.json',
         'trainer-entry-packs/report.json', 'trainer-hazard-packs/report.json', 'trainer-trace-packs/report.json',
         'trainer-skill-swap-packs/report.json', 'trainer-late-skill-swap-packs/report.json',
         'trainer-called-skill-swap-packs/report.json', 'trainer-delayed-trace/report.json', 'short-sleep-talk/report.json',
         'three-move-sleep-talk/report.json', 'four-move-sleep-talk/report.json', 'action-interrupts/report.json'],
        ['Polished action AI Destiny Bond failure queries cannot clear the live volatile',
         'Polished escape roamer AI and action execution both reject sleep and freeze']),
    'facility_link': (
        ['suite3-contexts/report.json', 'tower-parties/report.json', 'factory-rentals/report.json', 'factory-points/report.json', 'link-conversion/report.json'],
        ["Polished linked Conversion plays both trainers' choices and leaves the next turn aligned",
         'Polished affection excludes actual link and frontier battles',
         'Polished critical evolution counter excludes link battles',
         'Polished Sketch boundary rejects link mode and invalid or duplicate Sketch history without mutation']),
    'presentation_rng': (
        ['mon-pictures/report.json', 'trainer-roster/report.json', 'battle-art/report.json', 'link-conversion/report.json', 'conversion-selection/report.json', 'metronome-pool/report.json', 'new-bark/validation.json',
         'shift-source/shift-switch-validation.json', 'shift-native/shift-switch-validation.json', 'action-interrupts/report.json',
         'sleep-duration/report.json', 'sleep-presentation/report.json', 'freeze-turns/report.json',
         'confusion-turns/report.json', 'confusion-damage/report.json', 'attraction-paralysis/report.json',
         'flinch-recharge/report.json', 'rampage/report.json', 'confusion-duration/report.json',
         'secondary-chance/report.json', 'hit-abilities/report.json', 'post-hit-flinch/report.json', 'multihit-counts/report.json',
         'accuracy-rolls/report.json', 'protect-rolls/report.json', 'survival-rolls/report.json',
         'critical-rolls/report.json', 'damage-rolls/report.json', 'magnitude-rolls/report.json',
         'binding-rolls/report.json', 'recovery-rolls/report.json', 'stat-rolls/report.json', 'forewarn-rolls/report.json',
         'anticipation-entries/report.json', 'ground-matchups/report.json', 'ground-accuracy/report.json',
         'electric-absorption/report.json', 'water-absorption/report.json', 'fire-grass-absorption/report.json',
         'bulletproof/report.json', 'soundproof/report.json', 'direct-attacks/report.json', 'substitute-attacks/report.json',
         'screen-attacks/report.json'],
        ['Polished Safari bait and rock consume every rejected draw and one accepted draw']),
}
EVOLUTION_REPORTS = ('evolution-input-validation.json', 'source-rules/evolution-input-validation.json',
                     'forms/form-evolution-input-validation.json')
EVIDENCE_ERRORS = (OSError, ValueError, KeyError, TypeError, AssertionError)


def check_catalog(directory, inventory, target, errors):
    passed = set()
    counts = {}
    try:
        counts['native'] = battle.summary((directory / 'native.log').read_text())
    except EVIDENCE_ERRORS as error:
        errors.append(f'Native battle catalog: {error}')
    try:
        report = json.loads((directory / 'battle-suite.json').read_text())
        if report['target_commit'] != target or report['source_commit'] != inventory['source_commit']:
            raise ValueError('battle report belongs to a different source or target commit')
        if report['manifest_sha256'] != hashlib.sha256(coverage.MANIFEST.read_bytes()).hexdigest():
            raise ValueError('battle report refers to a different test inventory')
    except EVIDENCE_ERRORS as error:
        errors.append(f'Battle report: {error}')
        return passed, counts
    if report['execution'] != 'passed':
        errors.append(f"Battle catalog execution was {report['execution']}")

    names = {case['name'] for case in inventory['regression_tests']}
    source = {name for name in names if name.startswith('Polished')}
    groups = {'source': source, 'ai': names - source}
    groups.update({test['label']: {test['name']} for test in battle.REVIEWED_SHARED_TESTS})
    for label, expected in groups.items():
        try:
            log = battle.ANSI.sub('', (directory / (label + '.log')).read_text())
            actual = set(re.findall(r'^(?:\[\d+\] )?(.+): PASS[ \t]*$', log, re.M))
            passed.update(actual & expected)
            missing = expected - actual
            if missing:
                raise ValueError(f'{len(missing)} missing passing result(s), including {min(missing)}')
            counts[label] = battle.summary(log, expected=len(expected))
        except EVIDENCE_ERRORS as error:
            errors.append(f'{label} battle catalog: {error}')
    return passed, counts


def check_probe(path, rom_hash, pin):
    data = json.loads(path.read_text())
    if not isinstance(data, dict) or not data:
        raise ValueError('missing probe results')
    if data.get('source_commit', pin) != pin:
        raise ValueError('unexpected source commit')
    if path.parent.name == 'violet-shrine':
        required = dict(source_commit=pin, production_rom_sha256=rom_hash, field_reference_sha256=FIELD_CONTEXT_DIGEST,
                        species='Hisuian Typhlosion', level=60, grass_checks=612, grass_first_bytes=256, exit_tiles=2,
                        escapes=['unidentified', 'revealed'], retried_on_reentry=True, caught_landmark=9,
                        refused_master_ball=True, ghost_attack_spends_pp=False, source_sprites_in_vram=2, revealed_knockout_special_attack_evs=3,
                        pokedex_seen_on_reveal=True, unidentified_seen=False, caretaker_survives_reset=True,
                        scope_seeded=True, friendship_steps=[254, 255, 0, 1], walking_award=2, expires_repel_before_count=True)
        if any(data.get(key) != expected for key, expected in required.items()):
            raise ValueError('Missing Violet shrine outcome, badge level or field friendship evidence')
    if path.parent.name == 'friendship-storage':
        required = dict(maps=34, ordered_pairs=1156, distinct_landmarks=9, hatch_and_box_reload=True,
                        party_reload=True, legacy_and_trade=True, source_high_bit=True)
        if (data['source_commit'] != pin or data['production_rom_sha256'] != rom_hash
                or data['field_reference_sha256'] != FIELD_CONTEXT_DIGEST or data['landmarks'] != required):
            raise ValueError('Missing release landmark or Flash storage comparison')
    if path.parent.name == 'experience-awards':
        other = ['TRADED_AS_OT', 'DEFER_EVOLUTION', 'CLASSIC_CATEGORIES', 'AFFECTION']
        if (data['source_commit'] != pin or data['production_rom_sha256'] != rom_hash
                or data['release_fixture_sha256'] != EXPERIENCE_DIGEST
                or (data['species_forms'], data['awards'], data['growth_thresholds'], data['level_boundaries'], data['effort_cases'], data['restored_parties'])
                != (391, 1997, 39100, 796, 1653, 63)
                or data['ev_consumers'] != dict(vitamins=18, tyrogue=9, rentals=1296)
                or data['flash_options'] != {'old': [], 'new': ['SCALED_EXP', *other, 'ALL_EVS'], 'no': ['NO_EXP', *other, 'NO_EV_STATS']}
                or data['settlements'] != dict(trainer_teams=951, badge_counts=17, trainer_prizes=16167,
                                                whiteouts=340, boss_friendship_checks=2868, fixture_sha256=SETTLEMENT_DIGEST)):
            raise ValueError('missing cartridge rewards, wallet balances or new-game Flash choices')
        levels = [[11, 12, 13, 13, 13], [15, 16, 17, 17, 17], [24, 25, 26, 26, 26], [43, 44, 44, 45, 45, 45]]
        teams = [dict(team=i + 1, levels=row, outcome='win' if i == 0 else 'forfeit',
                      gift='Master Ball' if i == 3 else 'Odd Souvenir', saved=True) for i, row in enumerate(levels)]
        growth = [dict(mode=mode, saved_experience_gain=gain, saved_evs=[3, 1, 0, 1, 0, 1])
                  for mode, gain in (('old', 434), ('new', 97), ('no', 0))]
        evolutions = [dict(evolution=timing, cancelled=cancel, after_first_faint=during, after_continue=after)
                      for timing, cancel, during, after in (('during battle', False, 20, 20),
                          ('during battle', True, 19, 19), ('deferred', False, 19, 20), ('deferred', True, 19, 19))]
        if data['elm'] != [*teams, 'first OT mismatch', 'unhatched', 'full Item Pocket', 'full Ball Pocket',
                           dict(teams[0], outcome='forfeit'), *growth, *evolutions]:
            raise ValueError('Elm team, gift eligibility, pocket limits or Flash state mismatch')
    if path.name == 'departure-branches.json':
        branches = data['tutorial_branches']
        if (len(branches) != 4 or {(r['approach_row'], r['accepted']) for r in branches}
                != {(row, accept) for row in (8, 9) for accept in (False, True)}):
            raise ValueError('missing Route 29 tutorial choice')
        for row in branches:
            if (row['refusal_recorded'] == row['accepted'] or not row['party_preserved']
                    or not row['box_and_dex_preserved'] or row['balls_after_continue'] != row['balls_before'] + 5):
                raise ValueError('tutorial altered party, storage, Dex or gift after Continue')
            if row['accepted'] and (row['opponent_species'] != 16 or row['opponent_level'] != 5
                    or not row['backpic_and_palette_in_vram'] or not row['tutorial_ball_pocket_checked']
                    or len(row['opponent_ivs']) != 6 or any(iv not in range(0, 32, 2) for iv in row['opponent_ivs'])):
                raise ValueError('missing source tutorial Pidgey or bag evidence')
    if path.name == 'falkner-validation.json':
        result = data['forfeit']
        if (not result['friendship_before'] or result['friendship_on_entry'] != result['friendship_after_continue']
                or result['fee'] <= 0 or result['fee'] != min(result['wallet_before'], 8 * result['highest_level'])
                or result['wallet_after_continue'] != result['wallet_before'] - result['fee']):
            raise ValueError('Falkner did not charge exactly one saved zero-badge whiteout')
    if path.name == 'battle-forfeit.json':
        if (data['prompt'] != 'Are you sure you want to forfeit?' or data['cancellations'] != ['No', 'B']
                or data['outcome'] != 'loss' or not data['healed'] or data['continued_scene'] != 5
                or data['wallet_before'] <= 0 or data['wallet_before'] != data['wallet_after_continue']):
            raise ValueError('Lyra forfeit, wallet or field persistence mismatch')
    if path.parent.name == 'mon-pictures':
        if (data['identities'], data['egg'], data['palettes'], data['playback_sequences'],
                data['expansion_control']) != (391, True, 784, 784, 'RAYQUAZA') or (data['playback_steps'], data['stationary_egg_from_cycle']) != (12733, 11):
            raise ValueError('missing source picture, palette or animation evidence')
    if path.parent.name == 'battle-art':
        if (len(set(data['verified_items'])) != 244
                or not {'ITEM_POLISHED_ARMOR_SUIT', 'ITEM_POLISHED_MINT_LEAF'} <= set(data['verified_items'])
                or not data['item_vram_checked'] or data['registered_trainer_portraits'] != ['GIOVANNI1'] or not data['expansion_item_fallback']):
            raise ValueError('missing decoded source item tiles, palettes or Giovanni portrait')
    if path.parent.name == 'link-conversion':
        if (data['choices'] != [1, 2] or len(set(data['types'])) != 2
                or len(data['tackle_pp_before']) != 2 or len(data['tackle_pp_after']) != 2
                or any(before - after != 1 for before, after in zip(data['tackle_pp_before'], data['tackle_pp_after']))):
            raise ValueError('missing serial choice retry or next-turn synchronization')
    if path.parent.name == 'factory-points':
        cases = data['cases']
        expected = {'loss': 5, 'factory-head': 26, 'interruption': 16,
                    'pause-resume': 7, 'wallet-and-wrap': 16, 'long-streak': 56}
        if (data['prefix_cases'] != 64 or data['complete_set_awards'] != [12, 19, 26, 33, 40, 47, 53, 56]
                or {name: case['earned'] for name, case in cases.items()} != expected
                or any(case['verified_reloads'] != 2 for case in cases.values())
                or {name: case['mint_leaves'] for name, case in cases.items()} != {name: int(name == 'factory-head') for name in expected}
                or {name: (case['ability_patches'], case['earned'], case['verified_reloads']) for name, case in data['tower'].items()}
                   != {'win': (1, 20, 2), 'full': (0, 20, 2), 'loss': (0, 15, 2)}
                or cases['factory-head']['streak'] != 21 or cases['long-streak']['record'] != 10003
                or cases['wallet-and-wrap']['wallet'] != 50000 or cases['wallet-and-wrap']['card'] != 65535):
            raise ValueError('missing Factory BP, streak, lobby or Flash evidence')
    if path.parent.name == 'factory-rentals':
        if (data['drafts'] < 40 or data['draft_rows'] != list(range(2, 9))
                or not data['repeated_item_drafts'] or not data['whole_draft_retries']
                or data['tower_factory_carry_cases'] != 6 or data['flash_rentals'] != 3
                or data['selection_order'] != [5, 2, 4] or data['opponent_teams'] != data['drafts'] * 7
                or len(data['scout_messages']) != 6 or min(data['scout_messages']) <= 0
                or sum(data['scout_messages']) != data['opponent_teams']
                or not all(data[k] for k in ('rental_rejections', 'history_rejections', 'third_slot_repeats', 'other_shared_type_ignored'))
                or data['attendant_dialogue'] != 'You can expect to see Sneasel, Mr. Rime and Yanma.'):
            raise ValueError('missing Factory draft, opponents, scouting, streak, Flash or selection evidence')
    if path.parent.name == 'tower-parties':
        if (data['sets'] != 432 or data['generated_teams'] < 700 or data['retained_history_slots'] != 9
                or data['player_registration_cases'] != 11 or data['player_battle_levels'] != [50, 50, 50]
                or data['restored_roster_levels'] != [1, 33, 44, 100, 55, 77]
                or data['streak_cases'] != 10
                or data['streak_board_after_resets'] != [['Streak: 0 wins', 'Record: 10005 wins']] * 2
                or data['point_award_cases'] != 65 or data['flash_bp'] != 50000
                or data['difficulty_rows'] != 8 or not data['third_slot_history_repeats']):
            raise ValueError('missing Tower sets, tier, third-slot repeat or Flash history evidence')
    if path.parent.name == 'trainer-roster':
        if data['trainer_badge_policies'] != 16252 or data['alternative_ev_party_builds'] != 1912:
            raise ValueError('missing source trainer class and badge policy combinations')
        if (data['source_parties'], data['roster_entries'], data['party_builds'],
                data['portraits_and_palettes'], data['inver_omissions'], data['saved_trainer_flags'], data['inverse_matchups']) != (956, 2659, 1912, 154, 7, 934, 324):
            raise ValueError('missing full source trainer, portrait, or saved flag evidence')
    if path.parent.name == 'trainer-hit-pivots':
        release = json.loads(HIT_PIVOT_REFERENCE.read_text())
        catalog = json.loads((coverage.ROOT / 'tools/polished_port/manifests/attack_suite.json').read_text())
        moves = {row['source_move'] for row in catalog['moves']}
        pivots = {row['source_move'] for row in catalog['moves'] if row['source_effect'] == 'EFFECT_SWITCH_HIT'}
        if (catalog['source_commit'] != pin or len(moves) != 255 or pivots != {'U_TURN', 'VOLT_SWITCH'}
                or release['source_commit'] != pin or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or (release['switch_command'], release['deferred_switch'], release['routine']) != ('BattleCommand_switchout', 0x11, 'GetUserSwitchTarget')
                or data.get('production_rom_sha256') != rom_hash or data.get('source_commit') != pin
                or set(data['pivots']) != pivots or set(release['choices']) != pivots):
            raise ValueError('missing release or production evidence for the two damaging pivots')
        both_charts = moves | {'inverse_' + name for name in moves}
        for move in pivots:
            choices = release['choices'][move]
            if set(choices) != both_charts or data['pivots'][move] != {'choices': choices, 'protected': True}:
                raise ValueError(f'incorrect {move} reserve choices or Protect control')
    if path.parent.name == 'trainer-item-pivots':
        release = json.loads(ITEM_PIVOT_REFERENCE.read_text())
        expected = {'button': ('EndMoveDamageChecks.EndMoveOpponentItems', 0x45, 'consumed_and_blocked'),
                    'target_pack': ('CheckWhiteHerbEjectPack', 0x45, 'consumed_and_blocked'),
                    'user_pack': ('CheckWhiteHerbEjectPack', 0x21, 'retained_without_drop')}
        identities = json.loads(MOVE_IDENTITIES.read_text())
        moves = {row['source_move'] for row in identities['records'] if row['source_id']}
        both_charts = moves | {'inverse_' + move for move in moves}
        if (identities['source_commit'] != pin or len(moves) != 255 or release['source_commit'] != pin
                or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or release['routine'] != 'GetUserSwitchTarget' or data.get('source_commit') != pin
                or data.get('production_rom_sha256') != rom_hash or set(release['contexts']) != set(expected)
                or set(data['pivots']) != set(expected)):
            raise ValueError('missing release or production evidence for trainer eject items')
        for context, (trigger, flags, control) in expected.items():
            recorded = release['contexts'][context]
            group = data['pivots'][context]
            if ((recorded['trigger'], recorded['deferred_switch']) != (trigger, flags) or group['control'] != control
                    or set(group['choices']) != both_charts or choices_digest(group['choices']) != recorded['choices_sha256']):
                raise ValueError(f'incorrect trainer item reserve choices or control for {context}')
    if path.parent.name == 'trainer-entry-packs':
        release = json.loads(ENTRY_PACK_REFERENCE.read_text())
        identities = json.loads(MOVE_IDENTITIES.read_text())
        moves = {row['source_move'] for row in identities['records'] if row['source_id']}
        both_charts = moves | {'inverse_' + move for move in moves}
        expected = {when + '_' + scene: (base, control)
                    for when, control in [('opening', 'retained_with_inner_focus'), ('switch', 'retained_without_reserve')]
                    for scene, base in [('off', 'GYARADOS'), ('on', 'GEODUDE')]}
        if (identities['source_commit'] != pin or len(moves) != 255 or release['source_commit'] != pin
                or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or (release['routine'], release['deferred_switch']) != ('GetSwitchScores', 0x45)
                or data.get('source_commit') != pin or data.get('production_rom_sha256') != rom_hash
                or set(release['contexts']) != set(expected) or set(data['pivots']) != set(expected)):
            raise ValueError('missing release or production evidence for Intimidate Eject Pack')
        for context, (base, control) in expected.items():
            choices = release['choices'][base]
            if (set(choices) != both_charts or data['pivots'][context] != dict(choices=choices, control=control)
                    or release['contexts'][context] != dict(base_species=base, choices_sha256=choices_digest(choices), control=control)):
                raise ValueError(f'incorrect entry Pack choices, source types or control for {context}')
    if path.parent.name == 'trainer-delayed-trace':
        release = json.loads(delayed_trace.REFERENCE.read_text())
        identities = json.loads(MOVE_IDENTITIES.read_text())
        moves = {r['source_move'] for r in identities['records'] if r['source_id']}
        charts = moves | {'inverse_' + m for m in moves}
        contexts = {f'{holder}_{scene}' for holder in ('abra', 'porygon2') for scene in ('off', 'on')}
        controls = {k: dict(pack='retained', attack_delta=d) for k, d in [('uncopyable', 0), ('no_reserve', -1)]}
        if (len(moves) != 255 or identities['source_commit'] != pin or release['source_commit'] != pin
                or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or (release['trigger'], release['routine'], release['deferred_switch']) != ('RunEntryAbilities', 'GetSwitchScores', 0x45)
                or data.get('source_commit') != pin or data.get('production_rom_sha256') != rom_hash
                or set(release['contexts']) != contexts or set(data['pivots']) != contexts):
            raise ValueError('missing release or production evidence for delayed Trace')
        for context in contexts:
            recorded = release['contexts'][context]
            choices = release['choices'][recorded['choices_sha256']]
            if (set(choices) != charts or recorded != dict(base_species='ARBOK', controls=controls, choices_sha256=choices_digest(choices))
                    or data['pivots'][context] != dict(base_species='ARBOK', choices=choices, controls=controls)):
                raise ValueError(f'delayed Trace reserve mismatch in {context}')
    if path.parent.name == 'trainer-trace-packs':
        release = json.loads(TRACE_PACK_REFERENCE.read_text())
        identities = json.loads(MOVE_IDENTITIES.read_text())
        species = json.loads(SPECIES_BASE_DATA.read_text())
        moves = {row['source_move'] for row in identities['records'] if row['source_id']}
        both_charts = moves | {'inverse_' + move for move in moves}
        holders = {(row['source_species'], i) for row in species['records']
                   for i, ability in enumerate(row['abilities']) if ability == 'ABILITY_TRACE'}
        contexts = {name + '_' + scene for name in TRACE_PACKS for scene in ('off', 'on')}
        if (identities['source_commit'] != pin or species['source_commit'] != pin or len(moves) != 255
                or holders != {(c.species, c.ability_slot) for c in TRACE_PACKS.values()} or len(contexts) != 12
                or release['source_commit'] != pin or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or (release['routine'], release['deferred_switch']) != ('GetSwitchScores', 0x45)
                or data.get('source_commit') != pin or data.get('production_rom_sha256') != rom_hash
                or set(release['contexts']) != contexts or set(data['pivots']) != contexts
                or set(release['choices']) != {r['choices_sha256'] for r in release['contexts'].values()}):
            raise ValueError('missing Trace species, release observations or GBA battles')
        for context, recorded in release['contexts'].items():
            name, scene = context.rsplit('_', 1)
            profile = TRACE_PACKS[name]
            choices = release['choices'][recorded['choices_sha256']]
            control = 'retained_without_reserve' if profile.timing == 'switch' else 'retained_against_trace'
            if (set(choices) != both_charts or choices_digest(choices) != recorded['choices_sha256']
                    or recorded['base_species'] != ('ARBOK' if scene == 'on' else profile.species)
                    or recorded['control'] != control or recorded['player_attack_delta'] != -int(profile.timing == 'second')
                    or data['pivots'][context] != dict(choices=choices, control=control,
                                                       player_attack_delta=recorded['player_attack_delta'],
                                                       player_speed=recorded['player_speed'])):
                raise ValueError(f'incorrect copied Intimidate, order or trainer reserve for {context}')
    if path.parent.name == 'short-sleep-talk':
        release = json.loads(short_talk.REFERENCE.read_text())
        records = json.loads(MOVE_IDENTITIES.read_text())['records'][1:]
        if [r['source_id'] for r in records] != list(range(1, 256)):
            raise ValueError('incomplete short Sleep Talk move identities')
        excluded = {'DIG', 'FLY', 'METRONOME', 'SKETCH', 'SLEEP_TALK', 'SOLAR_BEAM'}
        slots = {str(i): [0 if r['source_move'] in excluded else 5-i for r in records] for i in (1, 2)}
        contexts = {}
        for trainer, slot, kind, first in short_talk.CASES:
            outcome = {'skill_swap': 'miss', 'no_guard': 'hit', 'excluded': 'no_candidate', 'solo': 'no_candidate'}[kind]
            contexts[short_talk.case_name(trainer, slot, kind, first)] = dict(
                outcome=outcome, target_hp_lost=int(kind == 'no_guard'), caller_pp=9, partner_pp=0,
                sleep_turns=2, pack='retained', known_moves=['SPLASH' if trainer else 'SLEEP_TALK'])
        if (release['source_commit'] != pin or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or data.get('production_rom_sha256') != rom_hash or data.get('source_commit') != pin
                or data['slots'] != slots or release['slots'] != slots or len(contexts) != 28
                or data['disabled_failures'] != 510 or release['disabled_failures'] != 510
                or data['contexts'] != contexts or release['contexts'] != contexts):
            raise ValueError('incorrect short Sleep Talk slot, Disable result or live trainer turn')
    if path.parent.name == 'three-move-sleep-talk':
        release = json.loads(triples.REFERENCE.read_text())
        records = json.loads(MOVE_IDENTITIES.read_text())['records'][1:]
        if ([r['source_id'] for r in records] != list(range(1, 256)) or release['source_commit'] != pin
                or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or data.get('source_commit') != pin or data.get('production_rom_sha256') != rom_hash):
            raise ValueError('wrong cartridge, move catalog or GBA build for three-move Sleep Talk')
        slots = {}
        excluded = {'DIG', 'FLY', 'METRONOME', 'SKETCH', 'SLEEP_TALK', 'SOLAR_BEAM'}
        for talk, anchor, candidate in triples.LAYOUTS:
            for disabled in (0, 1):
                for byte in (0, 1):
                    row = []
                    for record in records:
                        partner = record['source_move']
                        moves = [None] * 3
                        moves[talk], moves[anchor], moves[candidate] = 'SLEEP_TALK', 'SCRATCH', partner
                        eligible = [slot + 2 for slot in (2, 1, 0) if moves[slot] not in excluded
                                    and not (disabled and moves[slot] == partner)]
                        row.append(str(eligible[byte % len(eligible)] if eligible else 0))
                    slots[f'{talk}{anchor}{candidate}_{disabled}_{byte}'] = ''.join(row)
        cases = {triples.name(t, e, f) for t, e, f in triples.BATTLES}
        if (len(cases) != 48 or set(release['contexts']) != cases or set(data['contexts']) != cases
                or release['slots'] != slots or data['slots'] != slots):
            raise ValueError('incorrect three-move Sleep Talk slot or missing battle')
        for trial, trainer, first in triples.BATTLES:
            case = triples.name(trial, trainer, first)
            original = release['contexts'][case]
            if trial == 'self_only' and (original['calls'] != ['SLEEP_TALK'] * 8 or original['failed']
                    or original['sleep'] != 2 or original['pp'] != [0, 9, 0, 0]):
                raise ValueError(f'missing repeated cartridge selection in {case}')
            if trial == 'called_struggle' and (original['calls'] != ['STRUGGLE'] or original['recoil'] != (37 if trainer else 38)
                    or original['pp'][0] != 9 or original['hp_lost'] < 1):
                raise ValueError(f'incorrect Struggle PP, damage or recoil in {case}')
            if trial == 'called_sketch':
                base = [*triples.TRIALS[trial][0], 'NONE']
                active, party = base.copy(), base.copy()
                if not first:
                    active[2 if trainer else 0] = 'SPLASH'
                    if trainer:
                        party[2] = 'SPLASH'
                if original['unaffected'] != first or original['party_moves'] != party or original['moves'] != active:
                    raise ValueError(f'incorrect permanent or temporary Sketch move in {case}')
            if data['contexts'][case] != triples.gba_turn(trial, trainer, original):
                raise ValueError(f'incorrect three-move Sleep Talk turn in {case}')
    if path.parent.name == 'sleep-duration':
        release = json.loads(durations.REFERENCE.read_text())
        if (release['source_commit'] != pin or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or data.get('source_commit') != pin or data.get('production_rom_sha256') != rom_hash):
            raise ValueError('incorrect source or production ROM for sleep durations')
        catalog = json.loads(MOVE_IDENTITIES.with_name('attack_suite.json').read_text())
        sleep_moves = [m['source_move'] for m in catalog['moves'] if m['source_effect'] == 'EFFECT_SLEEP']
        groups = list(durations.groups())
        expected = {source: durations.pack(source, [(key, durations.expected(t)) for key, t in rows]) for source, rows in groups}
        if (catalog['source_commit'] != pin or [source for source, _ in groups] != [*sleep_moves, 'EFFECT_SPORE', 'REST']
                or [len(rows) for _, rows in groups] != [258, 258, 258, 258, 258, 4]
                or release['groups'] != expected or data.get('groups') != expected):
            raise ValueError('incorrect sleep duration, RNG consumption, PP or turn order')
    if path.parent.name == 'rampage':
        release = json.loads(rampage_turns.REFERENCE.read_text())
        if (release['source_commit'] != pin or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or data.get('source_commit') != pin or data.get('production_rom_sha256') != rom_hash):
            raise ValueError('incorrect source or production ROM for rampage turns')
        groups = list(rampage_turns.groups())
        expected = {name: rampage_turns.pack(name, [(key, rampage_turns.expected(t)) for key, t in rows])
                    for name, rows in groups}
        if ([(v['battles'], v['turns']) for v in expected.values()] != [(256, 640)] * 3 + [(6, 6), (288, 288)]
                or any(sorted(getattr(t, field) for _, t in rows) != list(range(256))
                       for _, rows in groups[:3] for field in ('length', 'fatigue'))
                or release['groups'] != expected or data.get('groups') != expected):
            raise ValueError('incorrect rampage byte coverage, move lock, PP or fatigue')
    if path.parent.name == 'electric-absorption':
        electric_absorption.verify(data, rom_hash)
    if path.parent.name == 'bulletproof':
        bulletproof_turns.verify(data, rom_hash)
    if path.parent.name == 'soundproof':
        soundproof_turns.verify(data, rom_hash)
    if path.parent.name == 'direct-attacks':
        direct_attack_turns.verify(data, rom_hash)
    if path.parent.name == 'screen-attacks':
        screen_attacks.verify(data, rom_hash)
    if path.parent.name == 'substitute-attacks':
        substitute_attacks.verify(data, rom_hash)
    if path.parent.name == 'fire-grass-absorption':
        fire_grass_absorption.verify(data, rom_hash)
    if path.parent.name == 'water-absorption':
        water_absorption.verify(data, rom_hash)
    if path.parent.name == 'ground-accuracy':
        ground_accuracy.verify(data, rom_hash)
    if path.parent.name == 'ground-matchups':
        ground_matchups.verify(data, rom_hash)
    if path.parent.name == 'magnitude-rolls':
        magnitude_rolls.verify(data, rom_hash)
    if path.parent.name == 'binding-rolls':
        binding_rolls.verify(data, rom_hash)
    if path.parent.name == 'recovery-rolls':
        recovery_rolls.verify(data, rom_hash)
    if path.parent.name == 'stat-rolls':
        stat_rolls.verify(data, rom_hash)
    if path.parent.name == 'anticipation-entries':
        anticipation_entries.verify(data, rom_hash)
    if path.parent.name == 'forewarn-rolls':
        forewarn_rolls.verify(data, rom_hash)
    if path.parent.name == 'survival-rolls':
        survival_rolls.verify(data, rom_hash)
    if path.parent.name == 'protect-rolls':
        protect_rolls.verify(data, rom_hash)
    if path.parent.name == 'accuracy-rolls':
        accuracy_rolls.verify(data, rom_hash)
    if path.parent.name == 'damage-rolls':
        damage_rolls.verify(data, rom_hash)
    if path.parent.name == 'critical-rolls':
        release = json.loads(critical_rolls.REFERENCE.read_text())
        if (release['source_commit'] != pin or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or data.get('source_commit') != pin or data.get('production_rom_sha256') != rom_hash):
            raise ValueError('incorrect source or production ROM for critical hits')
        groups = dict(critical_rolls.groups())
        for suffix in ('', '_affection'):
            for stage in range(3):
                trials = groups[f'stage_{stage}{suffix}']
                if [t.byte for _, t in trials if t.affection == bool(suffix)] != list(range(256)):
                    raise ValueError(f'incomplete critical-hit sweep for stage {stage}{suffix}')
        for side in ('player', 'trainer'):
            controls = [t for _, t in groups[side] if t.trainer == (side == 'trainer')]
            strikes = [t for _, t in groups[side + '_strikes'] if t.trainer == (side == 'trainer')]
            if (len(controls) != 37 or {t.move for t in controls if t.setup == 'normal'} != set(critical_rolls.HIGH)
                    or len(strikes) != 14 or {t.move for t in strikes} != set(critical_rolls.MULTI)):
                raise ValueError(f'incomplete critical-hit controls for {side}')
        expected = {name: critical_rolls.pack(name, [(key, critical_rolls.expected(t)) for key, t in trials])
                    for name, trials in groups.items()}
        misses = {(t.trainer, t.setup) for _, t in groups['misses']}
        if (len(groups) != 11 or len(groups['misses']) != 14
                or misses != {(side, setup) for side in (False, True) for setup in
                              ('accuracy', 'flying', 'underground', 'armor_tail', 'soundproof', 'protect', 'immune')}
                or release['groups'] != expected or data.get('groups') != expected):
            raise ValueError('incorrect critical rolls, per-strike flags, messages, evolution credit or PP')
    if path.parent.name == 'multihit-counts':
        release = json.loads(multihit_counts.REFERENCE.read_text())
        if (release['source_commit'] != pin or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or data.get('source_commit') != pin or data.get('production_rom_sha256') != rom_hash):
            raise ValueError('incorrect source or production ROM for multi-hit counts')
        groups = dict(multihit_counts.groups())
        expected = {name: multihit_counts.pack(name, [(key, multihit_counts.expected(t)) for key, t in rows])
                    for name, rows in groups.items()}
        for move in multihit_counts.VARIABLE:
            for mode in ('normal', 'dice'):
                trials = groups[f'{move}_{mode}']
                if [t.byte for _, t in trials if t.move == move and t.setup == mode] != list(range(256)):
                    raise ValueError(f'incomplete multi-hit sweep for {move} with {mode}')
        controls = {(t.move, t.trainer, t.setup) for _, t in groups['controls']}
        if (len(groups) != 11 or len(multihit_counts.VARIABLE) != 5 or len(multihit_counts.MOVES) != 7
                or len(controls) != 146 or len(groups['controls']) != 146
                or any((move, side, setup) not in controls for move in multihit_counts.MOVES for side in (False, True)
                       for setup in ('skill', 'stacked', 'protect', 'protect_dice', 'flinch', 'retry_twice'))
                or release['groups'] != expected or data.get('groups') != expected):
            raise ValueError('incorrect hit-count coverage, draws, HP changes, PP or displayed count')
    if path.parent.name == 'post-hit-flinch':
        release = json.loads(post_hit_flinch.REFERENCE.read_text())
        if (release['source_commit'] != pin or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or data.get('source_commit') != pin or data.get('production_rom_sha256') != rom_hash):
            raise ValueError('incorrect source or production ROM for direct flinch rolls')
        groups = dict(post_hit_flinch.groups())
        expected = {name: post_hit_flinch.pack(name, [(key, post_hit_flinch.expected(t)) for key, t in trials])
                    for name, trials in groups.items()}
        for origin in post_hit_flinch.SWEEPS:
            if [t.byte for _, t in groups[origin] if t.origin == origin] != list(range(256)):
                raise ValueError(f'incomplete direct flinch sweep for {origin}')
        if (len(groups) != 7 or len(groups['controls']) != 178 or len(groups['strikes']) != 64
                or {t.move for _, t in groups['strikes']} != set(post_hit_flinch.MULTI)
                or {t.move for _, t in groups['controls'] if t.setup == 'intrinsic'} != set(post_hit_flinch.INTRINSIC)
                or {t.move for _, t in groups['controls'] if t.setup == 'sound'} != set(post_hit_flinch.SOUNDS)
                or release['groups'] != expected or data.get('groups') != expected):
            raise ValueError('incorrect direct flinch coverage, draw order, damage or action outcome')
    if path.parent.name == 'hit-abilities':
        release = json.loads(hit_abilities.REFERENCE.read_text())
        if (release['source_commit'] != pin or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or data.get('source_commit') != pin or data.get('production_rom_sha256') != rom_hash):
            raise ValueError('incorrect source or production ROM for post-hit abilities')
        groups = dict(hit_abilities.groups())
        expected = {name: hit_abilities.pack(name, [(key, hit_abilities.expected(t)) for key, t in rows])
                    for name, rows in groups.items()}
        if (any([t.first for _, t in groups[ability] if t.ability == ability] != list(range(256))
                for ability in hit_abilities.ABILITIES)
                or [t.spore for _, t in groups['spore_choice'] if t.ability == 'EFFECT_SPORE'] != list(range(256))
                or len(groups['controls']) != 140 or len(groups) != 10
                or {(t.ability, t.trainer) for _, t in groups['knockouts'] if t.setup == 'knockout'}
                != {(a, side) for a in hit_abilities.ABILITIES for side in (False, True)}
                or release['groups'] != expected or data.get('groups') != expected):
            raise ValueError('incorrect post-hit ability draws, guards, order or resulting status')
    if path.parent.name == 'secondary-chance':
        release = json.loads(secondary_chance.REFERENCE.read_text())
        if (release['source_commit'] != pin or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or data.get('source_commit') != pin or data.get('production_rom_sha256') != rom_hash):
            raise ValueError('incorrect source or production ROM for secondary-effect rolls')
        groups = list(secondary_chance.groups())
        expected = {name: secondary_chance.pack(name, [(key, secondary_chance.expected(t)) for key, t in rows])
                    for name, rows in groups}
        tri = {name: rows for name, rows in groups if name.startswith('tri_')}
        for trainer, side in enumerate(('player', 'trainer')):
            for outcome, chance in (('pass', 19), ('fail', 20)):
                rows = tri[f'tri_{side}_{outcome}']
                if [t.status_rolls[0] for _, t in rows if t.move.name == 'TRI_ATTACK'
                        and t.trainer == trainer and t.rolls == (chance,)] != list(range(256)):
                    raise ValueError(f'incomplete Tri Attack status bytes for {side} {outcome}')
        if (sum(len(rows) for _, rows in groups) != 3866 or len(tri['tri_controls']) != 102
                or any([t.rolls[0] for _, t in rows if t.move.chance == rate] != list(range(256))
                       for rate, (_, rows) in zip(secondary_chance.RATES, groups[:5], strict=True))
                or release['groups'] != expected or data.get('groups') != expected):
            raise ValueError('incorrect secondary-effect byte coverage, guards, dispatch or Tri Attack status')
    if path.parent.name == 'confusion-duration':
        release = json.loads(confusion_duration.REFERENCE.read_text())
        if (release['source_commit'] != pin or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or data.get('source_commit') != pin or data.get('production_rom_sha256') != rom_hash):
            raise ValueError('incorrect source or production ROM for move-inflicted confusion')
        groups = list(confusion_duration.groups())
        expected = {name: confusion_duration.pack(name, [(key, confusion_duration.expected(t)) for key, t in rows])
                    for name, rows in groups}
        if (len(groups) != 10 or sum(len(rows) for _, rows in groups) != 2828
                or any([t.byte for _, t in rows[:256] if t.move == name and t.setup == 'apply'] != list(range(256))
                       for name, rows in groups)
                or release['groups'] != expected or data.get('groups') != expected):
            raise ValueError('incorrect confusion duration, guard, message, animation or Attack boost')
    if path.parent.name == 'confusion-damage':
        catalog = json.loads(MOVE_IDENTITIES.read_text())
        records = catalog['records'][1:]
        if catalog['source_commit'] != pin or [row['source_id'] for row in records] != list(range(1, 256)):
            raise ValueError('incorrect confusion damage move catalog')
        confusion_damage.verify(data, [row['source_move'] for row in records], rom_hash, pin)
    if path.parent.name in ('sleep-presentation', 'freeze-turns', 'confusion-turns', 'attraction-paralysis', 'flinch-recharge'):
        if path.parent.name == 'flinch-recharge':
            suite = flinch_recharge_turns
            sizes = [('controls', 160), ('speed_stages', 52), ('recharge', 255), ('flinch', 255),
                     ('steadfast', 255), ('inner_focus', 255)]
        elif path.parent.name == 'attraction-paralysis':
            suite = attraction_paralysis
            sizes = [('attraction', 255), ('disable', 255), ('paralysis', 255),
                     ('attraction_bytes', 256), ('paralysis_bytes', 256), ('controls', 176)]
        elif path.parent.name == 'confusion-turns':
            suite = confusion_turns
            sizes = [('self_hit', 255), ('continue', 255), ('expire', 255), ('confusion_bytes', 256), ('controls', 144)]
        elif path.parent.name == 'freeze-turns':
            suite = freeze_turns
            sizes = [('frozen_scenes_off', 255), ('frozen_scenes_on', 255), ('thaw_boundary', 255),
                     ('thaw_bytes', 256), ('controls', 176)]
        else:
            suite = sleep_turns
            sizes = [('asleep_scenes_off', 255), ('asleep_scenes_on', 255), ('wake_ordinary', 255),
                     ('wake_early_bird', 255), ('controls', 120)]
        release = json.loads(suite.REFERENCE.read_text())
        catalog = json.loads(MOVE_IDENTITIES.read_text())
        records = catalog['records'][1:]
        if (catalog['source_commit'] != pin or [r['source_id'] for r in records] != list(range(1, 256))
                or release['source_commit'] != pin or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or data.get('source_commit') != pin or data.get('production_rom_sha256') != rom_hash):
            raise ValueError(f'wrong cartridge, move catalog or GBA build for {path.parent.name}')
        groups = list(suite.groups([r['source_move'] for r in records]))
        expected = {name: suite.pack(name, [(key, suite.expected_turn(trial)) for key, trial in rows])
                    for name, rows in groups}
        if ([(name, len(rows)) for name, rows in groups] != sizes
                or release['groups'] != expected or data.get('groups') != expected):
            raise ValueError(f'incorrect battle status, event order or completed turn for {path.parent.name}')
    if path.parent.name == 'action-interrupts':
        release = json.loads(interrupts.REFERENCE.read_text())
        catalog = json.loads(MOVE_IDENTITIES.read_text())
        records = catalog['records'][1:]
        if (catalog['source_commit'] != pin or [r['source_id'] for r in records] != list(range(1, 256))
                or release['source_commit'] != pin or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or data.get('source_commit') != pin or data.get('production_rom_sha256') != rom_hash):
            raise ValueError('incomplete cartridge or production evidence for status-interrupted actions')
        groups = list(interrupts.groups([r['source_move'] for r in records]))
        expected = {name: interrupts.pack_group(name, [(key, interrupts.expected(trial)) for key, trial in rows])
                    for name, rows in groups}
        if (set(expected) != {'moves_confusion', 'bytes_confusion', 'moves_attraction', 'bytes_attraction',
                              'moves_paralysis', 'bytes_paralysis', 'sleep_talk', 'moves_asleep'}
                or [len(rows) for _, rows in groups] != [255, 256, 255, 256, 255, 256, 56, 255]
                or release['groups'] != expected or data['groups'] != expected):
            raise ValueError('incorrect status roll, interruption, PP, HP or move history')
    if path.parent.name == 'four-move-sleep-talk':
        release = json.loads(full_talk.REFERENCE.read_text())
        records = json.loads(MOVE_IDENTITIES.read_text())['records'][1:]
        if ([row['source_id'] for row in records] != list(range(1, 256)) or release['source_commit'] != pin
                or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or data.get('source_commit') != pin or data.get('production_rom_sha256') != rom_hash):
            raise ValueError('wrong cartridge, move catalog or GBA build for four-move Sleep Talk')
        groups = full_talk.expected_groups([row['source_move'] for row in records])
        contexts = {triples.name(trial, enemy, first): full_talk.expected_turn(trial, enemy)
                    for trial, enemy, first in full_talk.BATTLES}
        if len(groups) != 39 or release['groups'] != groups or data['groups'] != groups:
            raise ValueError('incorrect four-move Sleep Talk slot or random draw count')
        if len(contexts) != 76 or release['contexts'] != contexts or data['contexts'] != contexts:
            raise ValueError('incorrect called move or battle outcome for four-move Sleep Talk')
    if path.parent.name in ('trainer-skill-swap-packs', 'trainer-late-skill-swap-packs', 'trainer-called-skill-swap-packs'):
        late = path.parent.name == 'trainer-late-skill-swap-packs'
        called = path.parent.name == 'trainer-called-skill-swap-packs'
        if called:
            reference, trigger, immune = called_swap.REFERENCE, 'ResetTurn', 'immune'
            roles = [f'{side}_{caller}' for side in ('player', 'trainer') for caller in ('sleep_talk', 'metronome', 'wake_metronome')]
        else:
            trigger = 'BattleCommand_skillswap'
            reference, immune = (skill_swap.LATE_REFERENCE, 'own_tempo') if late else (skill_swap.REFERENCE, 'inner_focus')
            roles = ('player_wakes', 'trainer_wakes', 'player_recovered') if late else ('player', 'trainer')
        release = json.loads(reference.read_text())
        identities = json.loads(MOVE_IDENTITIES.read_text())
        moves = {r['source_move'] for r in identities['records'] if r['source_id']}
        both_charts = moves | {'inverse_' + m for m in moves}
        contexts = {f'{role}_{order}_{scene}' for role in roles for order in ('first', 'second') for scene in ('off', 'on')}
        if (identities['source_commit'] != pin or len(moves) != 255 or release['source_commit'] != pin
                or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or (release['trigger'], release['routine'], release['deferred_switch']) != (trigger, 'GetSwitchScores', 0x45)
                or data.get('production_rom_sha256') != rom_hash or data.get('source_commit') != pin
                or set(data['pivots']) != contexts or set(release['contexts']) != contexts
                or set(release['choices']) != {c['choices_sha256'] for c in release['contexts'].values()}):
            raise ValueError('missing release or production evidence for Skill Swap Eject Pack')
        controls = {immune: dict(pack='retained', trainer_attack_delta=0),
                    'no_reserve': dict(pack='retained', trainer_attack_delta=-1)}
        for context in contexts:
            recorded = release['contexts'][context]
            choices = release['choices'][recorded['choices_sha256']]
            if called:
                talk = 'sleep_talk' in context
                caller = 'SLEEP_TALK' if talk else 'METRONOME'
                known = [caller, 'SKILL_SWAP']
                if context.startswith('trainer_'):
                    known = ['SEISMIC_TOSS'] if '_second_' in context else []
                woke = context.startswith('player_wake_metronome') and context.endswith('_off')
                state = dict(base_species='STANTLER' if talk else 'JYNX' if woke else 'SNUBBULL',
                             caller=caller, known_moves=known, caller_pp=9, sleep_turns=2 if talk else 0)
                sent = {key.removeprefix('inverse_') for key, (slot, _) in choices.items()
                        if slot == 2 or key.removeprefix('inverse_') == 'BITE'}
                if (set(choices) != both_charts or sent != moves
                        or recorded != dict(**state, choices_sha256=choices_digest(choices), controls=controls)
                        or data['pivots'][context] != dict(**state, choices=choices, controls=controls, moves_sent=len(moves))):
                    raise ValueError(f'incorrect called Skill Swap reserve, PP, sleep, move history or controls for {context}')
                continue
            known = skill_swap.known_moves(context.rsplit('_', 1)[0])
            base = 'SLOWBRO' if context.startswith('player_wakes') and context.endswith('_off') else 'STANTLER'
            turns = dict(wake_turn=2, swap_turn=3 if 'recovered' in context else 2) if late else {}
            if (recorded != dict(base_species=base, known_moves=known, choices_sha256=choices_digest(choices), controls=controls, **turns)
                    or set(choices) != both_charts or data['pivots'][context] != dict(choices=choices, controls=controls, known_moves=known, **turns)):
                raise ValueError(f'incorrect Skill Swap reserve, revealed moves or controls for {context}')
    if path.parent.name == 'trainer-hazard-packs':
        release = json.loads(HAZARD_PACK_REFERENCE.read_text())
        entry = json.loads(ENTRY_PACK_REFERENCE.read_text())
        choices = entry['choices']['GEODUDE']
        identities = json.loads(MOVE_IDENTITIES.read_text())
        moves = {row['source_move'] for row in identities['records'] if row['source_id']}
        groups = {kind + '_' + scene for kind in HAZARD_PACKS for scene in ('off', 'on')}
        controls = {name + '_' + scene for name in HAZARD_CONTROLS for scene in ('off', 'on')}
        if (len(moves) != 255 or identities['source_commit'] != pin or entry['source_commit'] != pin
                or set(choices) != moves | {'inverse_' + move for move in moves}
                or release['source_commit'] != pin or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
                or (release['routine'], release['deferred_switch']) != ('GetSwitchScores', 0x45)
                or release['choice_table'] != 'trainer_entry_pack_reserves.json#choices.GEODUDE'
                or data.get('source_commit') != pin or data.get('production_rom_sha256') != rom_hash
                or len(groups) != 6 or set(release['contexts']) != groups or set(data['pivots']) != groups
                or len(controls) != 28 or set(release['controls']) != controls):
            raise ValueError('missing release or production evidence for entry hazards and trainer Eject Pack')
        for context in groups:
            recorded = release['contexts'][context]
            kind, scene = context.rsplit('_', 1)
            expected_controls = {name + '_' + scene: field_observation(release['controls'][name + '_' + scene])
                                 for name, hazard in HAZARD_CONTROLS.items() if hazard_group(hazard) == kind}
            if (recorded['base_species'] != 'GEODUDE' or recorded['choices_sha256'] != choices_digest(choices)
                    or data['pivots'][context] != dict(choices=choices, state=field_observation(recorded), controls=expected_controls)):
                raise ValueError(f'incorrect hazard Pack reserve choices, field state or controls for {context}')
    if path.parent.name == 'suite3-contexts':
        smart = data['smart_field_ai']
        reference = json.loads((coverage.ROOT / 'tools/polished_port/fixtures/battle_logic/trainer_replacements.json').read_text())
        identities = json.loads(MOVE_IDENTITIES.read_text())
        moves = {row['source_move'] for row in identities['records'] if row['source_id']}
        if identities['source_commit'] != pin or len(moves) != 255 or not moves.issubset(reference['choices']):
            raise ValueError('missing release moves in trainer replacement coverage')
        if reference['source_commit'] != pin or len(reference['choices']) != 329 or smart['replacements'] != reference['choices']:
            raise ValueError('trainer replacement slots or scores differ from the pinned ROM')
        pivots = json.loads(RESERVE_REFERENCE.read_text())
        struggle_cases = {'struggle_' + rule for rule in ('plain', 'grass', 'goggles', 'overcoat', 'soundproof', 'bulletproof')}
        attacks, statuses = reserve_move_catalog()
        reversed_ties = {'reverse_' + name for name in ('EXPLOSION', 'HYPER_FANG', 'SUPER_FANG', 'GIGA_IMPACT',
                                                         'FACADE', 'HYPER_VOICE', 'MACH_PUNCH', 'DRAGONBREATH')}
        inverse_cases = {'inverse_' + name for name in (*list(attacks)[96:], *statuses)}
        expected_pivots = moves | inverse_cases | reversed_ties | struggle_cases
        if (pivots['source_commit'] != pin or pivots['routine'] != 'GetEnemySwitchTarget'
                or set(pivots['choices']) != expected_pivots
                or pivots['struggle_only_by_base'] != {'PSYDUCK': [2, 10], 'TANGELA': [2, 12], 'GENGAR': [2, 10]}
                or smart['baton_pass_reserves'] != pivots['choices']):
            raise ValueError('trainer Baton Pass slots or scores differ from the pinned ROM')
        for name in statuses:
            if smart['baton_pass_reserves'][name] != [3, 10] or smart['baton_pass_reserves']['inverse_' + name] != [2, 11]:
                raise ValueError(f'wrong ordinary or inverse status-move reserve choice for {name}')
        teleport = json.loads(TELEPORT_REFERENCE.read_text())
        if (teleport['source_commit'] != pin or teleport['rom_sha256'] != ROM_DIGEST or teleport['symbols_sha256'] != SYM_DIGEST
                or teleport['routine'] != 'GetUserSwitchTarget' or teleport['pivot_move'] != 'TELEPORT'
                or set(teleport['choices']) != moves | {'inverse_' + name for name in moves}
                or smart.get('teleport_reserves') != teleport['choices']):
            raise ValueError('trainer Teleport slots or scores differ from the pinned ROM')
        if smart['sleep_talk_reveals'] != list(CALLED_MOVES):
            raise ValueError('missing trainer observations of Sleep Talk and its called moves')
        copied = [row['source_move'] for row in identities['records'] if row['source_id']]
        if (smart['baton_pass_knowledge'] != copied
                or smart['baton_pass_followups'] != ['METRONOME', 'TRANSFORM', 'SPLASH', 'CONVERSION',
                                                     'BATON_PASS', 'RAIN_DANCE', 'STRUGGLE']):
            raise ValueError('missing trainer move history across opposing and player Baton Pass')
        transform = dict(moves=copied, blocked_by_armor=True)
        if smart['transform_reveals'] != dict(player_transform=transform, player_imposter=transform,
                                              enemy_imposter=dict(transform, announced_moves=copied,
                                                                 followups=['METRONOME', 'TRANSFORM', 'CONVERSION', 'SLEEP_TALK', 'STRUGGLE'])):
            raise ValueError('missing trainer observations of Transform, Imposter or Armored Mewtwo')
        expected = {
            'low': ([102, 99], 'Recover'), 'full': ([88, 101], 'Rain Dance'),
            'low_control': ([100, 100], None), 'full_control': ([90, 100], 'Rain Dance'),
            'sun': ([103, 100], 'HealingLight'), 'sun_umbrella': ([102, 100], 'HealingLight'),
            'faster': ([80, 100], 'Splash'), 'player_scarf': ([103, 100], 'Trick Room'),
            'room_active': ([80, 100], 'Splash'), 'player_reserve': ([97, 99], 'Pain Split'),
            'fainted_reserve': ([100, 99], 'Explosion'), 'egg_reserve': ([100, 99], 'Explosion'),
            'both_reserves': ([100, 99], 'Explosion'),
            'asleep': ([110, 100], 'Sleep Talk'), 'early_bird': ([90, 100], 'Splash'),
            'gas': ([110, 100], 'Sleep Talk'), 'frozen': ([105, 102], 'Sacred Fire'),
            'thawed': ([100, 102], 'Recover'),
        }
        if smart['cases'] != 5395 or smart['battles'].keys() != (expected.keys() | tactics_cases.BATTLE_OUTCOMES.keys()
                                                          | matchup_cases.BATTLES | reactive_cases.BATTLES | basic_cases.BATTLES):
            raise ValueError('missing Smart trainer scoring cases or battles')
        basic_cases.check_battles(smart['battles'])
        tactics_cases.check_battles(smart['battles'])
        matchup_cases.check_battles(smart['battles'])
        reactive_cases.check_battles(smart['battles'])
        for name, (scores, move) in expected.items():
            battle = smart['battles'][name]
            if battle['scores'] != scores or (move is not None and battle['move'] != move):
                raise ValueError(f'incorrect Smart trainer scores or move in {name}')
        if (not all(row['link_records_reloaded'] for row in data['outcomes'].values())
                or data['trainer_type_cases'] != 12773 or data['trainer_risky_cases'] != 2290
                or data['trainer_aggressive_cases'] != 30346 or data['trainer_setup_cases'] != 640
                or data['legendary_blocked'] != ['Run', 'Teleport', 'Roar']):
            raise ValueError('missing Pay Day, link standings, trainer scoring or legendary exit evidence')
        if (data['seeded_reward_cases'] < 127 or data['wild_factory_cases'] < 96
                or data['roamer_movement_cases'] < 280 or data['roamer_encounter_bytes'] != 256
                or data['simultaneous_beasts'] != 2 or data['wild_gender_cases'] != 576 or data['trainer_tie_cases'] != 192 or data['trainer_policy_cases'] != 256
                or data['trainer_medicine_cases'] < 15 or data['flash_reloads'] != 4 or data['payout_cases'] != 70
                or {name: row['wallet_after_reset'] for name, row in data['outcomes'].items()}
                   != {'win': 1200923, 'capture': 1200923, 'escape': 1200123, 'loss': 1188243}
                or {name: row['outcome'] for name, row in data['outcomes'].items()}
                   != {'win': 1, 'capture': 7, 'escape': 4, 'loss': 2}):
            raise ValueError('missing wild generation, medicine, outcome or Flash results')
    if path.name == 'shift-switch-validation.json':
        profile = path.parent.name.removeprefix('shift-')
        if data['profile'] != profile or bool(data['fixture_source_rules']) != (profile == 'source'):
            raise ValueError('incorrect Shift battle profile')
        default = 'set' if profile == 'source' else 'shift'
        required = {'set', 'switch', 'predict'} if profile == 'source' else {'set', 'shift'}
        options = [check['setup']['options'] for check in data['checks'] if 'options' in check['setup']]
        if {o['selected'] for o in options if o['flash_reload'] and o['default'] == default} != required:
            raise ValueError('missing battle style menu and Flash reload evidence')
        if profile == 'native':
            if data['production_rom'] != 'pokeemerald.gba' or not data['checks']:
                raise ValueError('missing native Shift control')
            return
    if data.get('production_rom_sha256', data.get('rom_sha256', rom_hash)) != rom_hash:
        raise ValueError('different production ROM')
    if path.parent.name == 'new-bark' and path.name == 'validation.json':
        if not data['warps'] or not any('continue' in check.lower() for check in data['checks']):
            raise ValueError('campaign Save/Continue evidence missing')


def collect(inputs, jobs, target):
    inventory = json.loads(coverage.MANIFEST.read_text())
    completion = json.loads(plan.MANIFEST.read_text())
    owned = next(s['domains'] for s in completion['suites'] if s['id'] == 3)
    if len(owned) != len(DOMAIN_CHECKS) or set(owned) != set(DOMAIN_CHECKS):
        raise ValueError('Missing or unexpected Suite 3 domain in evidence mapping')
    domains = {row['id']: row for row in inventory['domains']}
    errors = []
    for name in ('build-emerald', 'test'):
        if jobs.get(name) != 'success':
            errors.append(f"{name} job was {jobs.get(name, 'missing')}")

    passed, counts = check_catalog(inputs / 'polished-battle-suite', inventory, target, errors)
    production = inputs / ('polished-johto-demo-' + target)
    rom_hash = None
    try:
        rom, = production.rglob('pokeemerald-johto-demo.gba')
        rom_hash = hashlib.sha256(rom.read_bytes()).hexdigest()
    except (ValueError, OSError) as error:
        errors.append(f'Expected one production Johto ROM in this run: {error}')

    trainer_coverage = json.loads(trainers.MANIFEST.read_text())['party_coverage']
    missing_trainers = sum(map(len, trainer_coverage['unbound_by_class'].values()))
    if trainer_coverage['bound_parties'] + missing_trainers != trainer_coverage['source_parties']:
        errors.append('trainer bindings and unbound parties do not reconcile')
    if missing_trainers and (inventory['complete_behavior_parity'] or domains['setup']['status'] == 'complete'):
        errors.append('battle setup was marked complete with unbound trainer parties')
    rows = []
    for key in owned:
        paths, cases = DOMAIN_CHECKS[key]
        checks = {case: 'passed' if case in passed else 'missing pass' for case in cases}
        for name in paths:
            try:
                if not rom_hash:
                    raise ValueError('production ROM unavailable')
                check_probe(production / 'tmp/johto-validation' / name, rom_hash, inventory['source_commit'])
                checks[name] = 'passed'
            except EVIDENCE_ERRORS as error:
                checks[name] = str(error)
        if key == 'rewards':
            for name in EVOLUTION_REPORTS:
                try:
                    data = json.loads((inputs / 'battle-evolution-evidence' / name).read_text())
                    if {row['result'] for row in data} != {'completed', 'cancelled'}:
                        raise ValueError('missing evolution completion or cancellation')
                    checks[name] = 'passed'
                except EVIDENCE_ERRORS as error:
                    checks[name] = str(error)
        if key == 'ai':
            checks['AI frame budgets'] = 'passed' if 'ai' in counts else 'missing pass'
        failed = [name for name, status in checks.items() if status != 'passed']
        if failed:
            errors.append(f"{key} has incomplete evidence for {', '.join(failed)}")
        rows.append({**domains[key], 'checks': checks, 'execution': 'incomplete' if failed else 'passed'})

    return dict(suite_id=3, target_commit=target, source_commit=inventory['source_commit'],
                run_id=os.getenv('GITHUB_RUN_ID'), run_attempt=os.getenv('GITHUB_RUN_ATTEMPT'),
                execution='failed' if errors else 'passed', jobs=jobs, production_rom_sha256=rom_hash,
                catalog_counts=counts, trainer_party_coverage=trainer_coverage, domains=rows, shared_open_obligations=inventory['shared_open_obligations'],
                complete_behavior_parity=inventory['complete_behavior_parity'], errors=errors)


def markdown(report):
    parity = 'verified' if report['complete_behavior_parity'] else 'open'
    lines = ['## Suite 3 battle contexts and integration', '',
             f"Commit `{report['target_commit'][:12]}`. Validation **{report['execution']}**. "
             f"Whole-battle parity **{parity}**.", '']
    lines += ['| Area | Checks in this run | Reviewed parity |', '| --- | --- | --- |']
    for row in report['domains']:
        lines.append(f"| {row['title']} | {row['execution']} | {row['status']} |")
    trainers = report['trainer_party_coverage']
    lines += ['', f"Trainer party bindings cover **{trainers['bound_parties']} of {trainers['source_parties']}** "
                  "default-source parties, including rematches. The JSON report lists unbound parties by source class."]
    lines += ['', '### Battle catalogs', '', '| Catalog | Passed | Registered |', '| --- | ---: | ---: |']
    titles = {'native': 'Native', 'source': 'Polished Crystal', 'ai': 'AI frame budgets'}
    titles.update({test['label']: test['name'] for test in battle.REVIEWED_SHARED_TESTS})
    for label, counts in report['catalog_counts'].items():
        lines.append(f"| {titles[label]} | {counts['PASSED']:,} | {counts['TOTAL']:,} |")
    if report['shared_open_obligations']:
        lines += ['', '### Remaining work', '']
        lines += ['- ' + item.removeprefix('Suite 3: ') for item in report['shared_open_obligations']]
    if report['errors']:
        lines += ['', '### Execution failures', ''] + ['- ' + error for error in report['errors']]
    lines += ['', 'The `polished-suite-3` artifact identifies the individual tests and emulator reports for each area.', '']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    target = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=coverage.ROOT, text=True).strip()
    jobs = {name: value['result'] for name, value in json.loads(os.environ['SUITE3_JOBS']).items()}
    report = collect(args.inputs, jobs, target)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'suite-3.json').write_text(json.dumps(report, indent=2) + '\n')
    summary = markdown(report)
    (args.output / 'suite-3.md').write_text(summary)
    if path := os.getenv('GITHUB_STEP_SUMMARY'):
        with open(path, 'a') as stream:
            stream.write(summary)
    print(summary)
    return int(report['execution'] != 'passed')


if __name__ == '__main__':
    raise SystemExit(main())
