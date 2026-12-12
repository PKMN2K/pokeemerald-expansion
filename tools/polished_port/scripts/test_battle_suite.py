#!/usr/bin/env python3
"""Negative controls for omitted source code and false parity certification."""
import base64
import copy
import gzip
import json
import unittest

import build_battle_suite as suite
import accuracy_rolls
import protect_rolls
import survival_rolls
import damage_rolls
import fire_grass_absorption
import bulletproof_turns
import soundproof_turns
import direct_attack_turns
import substitute_attacks
import screen_attacks
import ground_accuracy
import ground_matchups
import water_absorption
import magnitude_rolls
import binding_rolls
import recovery_rolls
import stat_rolls
import forewarn_rolls
import anticipation_entries
import run_attack_suite as execution


class BattleSuiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = json.loads(gzip.decompress(base64.b64decode(suite.ARCHIVE.read_bytes())))
        cls.outputs = suite.build()
        cls.report = json.loads(cls.outputs[suite.MANIFEST])

    def test_all_battle_domains_and_dependencies_are_registered(self):
        self.assertEqual(len(self.report['domains']), 15)
        paths = {f['path'] for f in self.report['source_files']}
        for path in ['engine/battle/core.asm', 'engine/battle/endturn.asm', 'engine/battle/ai/scoring.asm',
                     'engine/items/poke_balls.asm', 'engine/pokemon/experience.asm', 'home/random.asm',
                     'engine/events/battle_tower/battle_tower.asm', 'data/trainers/parties.asm']:
            self.assertIn(path, paths)
        self.assertEqual(self.report['source_moves'], 255)
        self.assertEqual(self.report['source_effects'], 133)
        self.assertEqual(len(self.report['source_commands']), 129)

    def test_deleted_source_blob_cannot_silently_reduce_coverage(self):
        damaged = copy.deepcopy(self.archive)
        damaged['blobs'].pop(next(iter(damaged['blobs'])))
        with self.assertRaises(KeyError):
            suite.authenticated_sources(damaged)

    def test_changed_source_blob_fails_git_authentication(self):
        damaged = copy.deepcopy(self.archive)
        key = next(iter(damaged['blobs']))
        damaged['blobs'][key] = base64.b64encode(b'Wrong source code\n').decode()
        with self.assertRaises(AssertionError):
            suite.authenticated_sources(damaged)

    def test_changed_tree_or_commit_cannot_authorize_a_different_source(self):
        for kind in ('trees', 'commit'):
            damaged = copy.deepcopy(self.archive)
            if kind == 'trees':
                damaged['trees'][next(iter(damaged['trees']))] = base64.b64encode(b'').decode()
            else:
                damaged['commit'] = base64.b64encode(b'tree invalid\n').decode()
            with self.subTest(kind=kind), self.assertRaises(AssertionError):
                suite.authenticated_sources(damaged)

    def test_source_labels_and_conditional_branches_are_retained(self):
        blocks = suite.source_blocks('First::\n.local\n jr z, .local\nif DEF(FAITHFUL)\nSecond:\n ret\nelse\nThird:\n ret\nendc\n')
        self.assertEqual([b['label'] for b in blocks], ['First', 'Second', 'Third'])
        self.assertEqual(blocks[0]['branch_sites'], 1)
        self.assertTrue(all(b['behavior'] == 'unverified' for b in blocks))

    def test_all_existing_tests_are_retained_and_ai_is_not_source_choice_evidence(self):
        self.assertEqual(self.report['regression_tests'], execution.test_catalog())
        self.assertEqual(sum(t['name'].startswith('AI thinking time') for t in self.report['regression_tests']), 6)
        ai = next(d for d in self.report['domains'] if d['id'] == 'ai')
        self.assertEqual(ai['status'], 'open')
        self.assertIn('performance only', ai['obligations'][0])

    def test_ground_attacks_require_actual_damage_and_messages_on_both_charts(self):
        groups = json.loads(ground_matchups.REFERENCE.read_text())['groups']
        report = dict(source_commit=suite.source.PIN, production_rom_sha256='a' * 64, groups=groups)
        ground_matchups.verify(report, 'a' * 64)
        with self.assertRaises(ValueError):
            ground_matchups.verify(report, 'b' * 64)
        for side in ('player_', 'trainer_'):
            for chart, poison, bug in [('ordinary', 76, 19), ('inverse', 38, 152)]:
                group = groups[side + chart]
                self.assertEqual(group['turns'], 480)
                samples = group['samples']
                self.assertEqual(samples['POISON_FLYING_EARTHQUAKE_IRON_BALL']['hp_lost'], poison)
                self.assertEqual(samples['BUG_FLYING_EARTHQUAKE_IRON_BALL']['hp_lost'], bug)
                self.assertEqual(samples['WATER_FLYING_MAGNITUDE_AIR_BALLOON']['hits'], [])
            grounding = groups[side + 'levitate']
            self.assertEqual(grounding['turns'], 192)
            samples = grounding['samples']
            immune = ground_matchups.IMMUNE_MESSAGE
            self.assertEqual(samples['ordinary_POISON_FLYING_NONE_STEADFAST_EARTHQUAKE']['messages'], [immune])
            self.assertEqual(samples['inverse_POISON_FLYING_NONE_STEADFAST_EARTHQUAKE']['messages'], ['Levitate', immune])
            self.assertEqual(samples['ordinary_POISON_POISON_AIR_BALLOON_STEADFAST_EARTHQUAKE']['messages'], [immune])
            self.assertEqual(samples['inverse_POISON_FLYING_AIR_BALLOON_STEADFAST_EARTHQUAKE']['messages'], [immune])
        sample = 'POISON_FLYING_EARTHQUAKE_IRON_BALL'
        for field, stale in [('hits', [38]), ('hp_lost', 38), ('messages', []), ('target_item', 'NONE')]:
            changed = copy.deepcopy(report)
            changed['groups']['player_ordinary']['samples'][sample][field] = stale
            with self.assertRaises(ValueError):
                ground_matchups.verify(changed, 'a' * 64)
        changed = copy.deepcopy(report)
        changed['groups']['trainer_levitate']['samples']['inverse_POISON_FLYING_NONE_STEADFAST_EARTHQUAKE']['messages'].reverse()
        with self.assertRaises(ValueError):
            ground_matchups.verify(changed, 'a' * 64)

    def test_bulletproof_requires_the_cartridge_failure_order_and_chart(self):
        groups = json.loads(bulletproof_turns.REFERENCE.read_text())['groups']
        report = dict(source_commit=suite.source.PIN, production_rom_sha256='a' * 64, groups=groups)
        bulletproof_turns.verify(report, 'a' * 64)
        immunity = ground_matchups.IMMUNE_MESSAGE
        blocked = ['Bulletproof', immunity]
        for name, group in groups.items():
            self.assertEqual(group['turns'], 132)
            samples = group['samples']
            for key in ('open_AURA_SPHERE_dodge', 'protect_ROCK_BLAST_hit', 'flying_OCTAZOOKA_hit',
                        'underground_ZAP_CANNON_hit'):
                row = samples[key]
                self.assertEqual((row['checks'], row['critical'], row['hits'], row['messages']),
                                 ([], [[1, [12], False]], [], blocked))
            self.assertEqual(samples['sub_SEED_BOMB_hit']['substitute_hp'], 100)
            self.assertEqual(samples['mold_SHADOW_BALL_miss']['user_item'], 'BLUNDER_POLICY')
            self.assertTrue(samples['gas_hit']['hits'])
            self.assertTrue(samples['punch_hit']['hits'])
            inverse = name.endswith('inverse')
            self.assertEqual(samples['immune_SHADOW_BALL_hit']['messages'], blocked if inverse else [immunity])
            self.assertEqual(samples['immune_protect_hit']['messages'], blocked if inverse else [ground_accuracy.PROTECTED])
            self.assertEqual(samples['immune_FOCUS_BLAST_miss']['speed'], 0 if inverse else 2)
        for key, field, stale in [('protect_ROCK_BLAST_hit', 'critical', []), ('sub_SEED_BOMB_hit', 'substitute_hp', 70),
                                  ('mold_SHADOW_BALL_miss', 'messages', [ground_accuracy.MISS])]:
            changed = copy.deepcopy(report)
            changed['groups']['trainer_inverse']['samples'][key][field] = stale
            with self.subTest(key=key), self.assertRaises(ValueError):
                bulletproof_turns.verify(changed, 'a' * 64)

    def test_screen_attacks_require_category_critical_hits_and_ordered_brick_break(self):
        groups = json.loads(screen_attacks.REFERENCE.read_text())['groups']
        report = dict(source_commit=suite.source.PIN, production_rom_sha256='a' * 64, groups=groups)
        screen_attacks.verify(report, 'a' * 64)
        self.assertEqual(len(set(screen_attacks.ATTACKS)), 130)
        self.assertEqual(sorted(group['turns'] for group in groups.values()), [260] * 4 + [265] * 4)
        for name, trials in screen_attacks.groups():
            covered = {trial.move for _, trial in trials}
            self.assertEqual(covered, set(screen_attacks.ATTACKS))
            samples = groups[name]['samples']
            if name.endswith('_screens'):
                self.assertEqual(samples['reflect_PSYSTRIKE']['hits'], [23])
                self.assertEqual(samples['light_PSYSTRIKE']['hits'], [12])
                self.assertEqual(samples['miss_BRICK_BREAK']['target_screens'], [3, 5])
                self.assertEqual(samples['protect_BRICK_BREAK']['own_screens'], [1, 2])
                self.assertEqual(samples['ghost_BRICK_BREAK']['target_screens'], [0, 0] if '_inverse_' in name else [3, 5])
                self.assertEqual(samples['normal_critical_BRICK_BREAK']['messages'][:3],
                                 [screen_attacks.CRITICAL, screen_attacks.BROKE_REFLECT, screen_attacks.BROKE_LIGHT])
            else:
                self.assertEqual(samples['mixed_ICICLE_SPEAR']['landed_crits'], [2, 4])
                self.assertEqual(samples['critical_ROCK_BLAST']['landed_crits'], [1, 2, 3, 4, 5])
                self.assertEqual(samples['infiltrator_DOUBLE_KICK']['target_screens'], [3, 5])
        for group, key, field, stale in (
                ('trainer_inverse_screens', 'normal_critical_BRICK_BREAK', 'messages', []),
                ('player_ordinary_screens', 'light_PSYSTRIKE', 'hits', [23]),
                ('player_inverse_bypass', 'mixed_ICICLE_SPEAR', 'landed_crits', [1]),
                ('trainer_ordinary_screens', 'ghost_BRICK_BREAK', 'target_screens', [0, 0])):
            changed = copy.deepcopy(report)
            changed['groups'][group]['samples'][key][field] = stale
            with self.subTest(key=key), self.assertRaises(ValueError):
                screen_attacks.verify(changed, 'a' * 64)

    def test_substitute_attacks_require_per_strike_routing_and_applied_damage(self):
        groups = json.loads(substitute_attacks.REFERENCE.read_text())['groups']
        report = dict(source_commit=suite.source.PIN, production_rom_sha256='a' * 64, groups=groups)
        substitute_attacks.verify(report, 'a' * 64)
        self.assertEqual(len(set(substitute_attacks.ATTACKS)), 130)
        self.assertEqual(set(groups), {'player_ordinary', 'player_inverse', 'trainer_ordinary', 'trainer_inverse'})
        for name, group in groups.items():
            self.assertEqual(group['turns'], 415)
            samples = group['samples']
            blast = samples['middle_ROCK_BLAST']
            self.assertEqual((blast['hp_lost'], blast['sub_events']),
                             (33, [[1, 'took damage', 12], [2, 'took damage', 1], [2, 'faded', 0], [5, 'hit count', 5]]))
            self.assertEqual(samples['exact_DOUBLE_KICK']['sub_events'], [[1, 'took damage', 12], [1, 'faded', 0], [2, 'hit count', 2]])
            self.assertEqual(samples['fragile_DOUBLE_EDGE']['actor_hp'], 74)
            self.assertEqual(samples['fragile_DRAIN_PUNCH']['actor_hp'], 76)
            self.assertEqual(samples['intact_HYPER_VOICE']['hp_lost'], 0)
            self.assertEqual(samples['ghost_DOUBLE_KICK']['messages'],
                             ['super effective'] if name.endswith('inverse') else [ground_matchups.IMMUNE_MESSAGE])
            self.assertEqual(samples['miss_PIN_MISSILE']['policy_speed'], 2)
            self.assertFalse(samples['protect_DOUBLE_SLAP']['sub_events'])
        for key, field, stale in [('middle_ROCK_BLAST', 'sub_events', [[1, 'faded', 0]]),
                                  ('fragile_DOUBLE_EDGE', 'actor_hp', 60), ('exact_DOUBLE_KICK', 'hp_lost', 24)]:
            changed = copy.deepcopy(report)
            changed['groups']['trainer_inverse']['samples'][key][field] = stale
            with self.subTest(key=key), self.assertRaises(ValueError):
                substitute_attacks.verify(changed, 'a' * 64)

    def test_typed_direct_attacks_require_both_charts_and_record_discarded_damage(self):
        groups = json.loads(direct_attack_turns.REFERENCE.read_text())['groups']
        report = dict(source_commit=suite.source.PIN, production_rom_sha256='a' * 64, groups=groups)
        direct_attack_turns.verify(report, 'a' * 64)
        self.assertEqual(len(direct_attack_turns.ATTACKS), 123)
        self.assertEqual({direct_attack_turns.shared.MOVES[move][0] for move in direct_attack_turns.ATTACKS},
                         set(direct_attack_turns.DEFENSES))
        self.assertEqual(set(groups), {'player_ordinary', 'player_inverse', 'trainer_ordinary', 'trainer_inverse'})
        for name, group in groups.items():
            self.assertEqual(group['turns'], 425)
            samples = group['samples']
            inverse = name.endswith('inverse')
            self.assertEqual(samples['matchup_SCRATCH_hit']['messages'],
                             ['super effective'] if inverse else [ground_matchups.IMMUNE_MESSAGE])
            self.assertEqual(samples['matchup_ICE_BEAM_hit']['hp_lost'], 8 if inverse else 136)
            policy = next(row for key, row in samples.items() if key.startswith('matchup_DRAGON_CLAW_'))
            self.assertEqual((policy['hp_lost'], policy['user_item'], policy['policy_speed']), (0, 'NONE', 2))
            protected = samples['protect_STONE_EDGE_hit']
            self.assertEqual((protected['checks'], protected['critical'], protected['variation'], protected['hits']),
                             ([], [[3, [12], False]], [[1, 38, [15], 38]], []))
            self.assertEqual(samples['matchup_SWIFT_dodge']['checks'], [])
            self.assertEqual(samples['no_guard_FOCUS_BLAST_dodge']['hits'], [45])
        changed = copy.deepcopy(report)
        changed['groups']['player_ordinary']['samples']['protect_STONE_EDGE_hit']['variation'] = []
        with self.assertRaises(ValueError):
            direct_attack_turns.verify(changed, 'a' * 64)
        changed = dict(report, groups={k: v for k, v in groups.items() if k != 'trainer_inverse'})
        with self.assertRaises(ValueError):
            direct_attack_turns.verify(changed, 'a' * 64)

    def test_soundproof_distinguishes_priority_from_type_matchup(self):
        groups = json.loads(soundproof_turns.REFERENCE.read_text())['groups']
        report = dict(source_commit=suite.source.PIN, production_rom_sha256='a' * 64, groups=groups)
        soundproof_turns.verify(report, 'a' * 64)
        self.assertEqual(set(soundproof_turns.ATTACKS), {'BUG_BUZZ', 'DISARM_VOICE', 'HYPER_VOICE'})
        for name, group in groups.items():
            samples = group['samples']
            blocked = ['Soundproof', ground_matchups.IMMUNE_MESSAGE]
            self.assertEqual(samples['early_ghost_hit']['messages'], blocked)
            self.assertFalse(samples['early_ghost_hit']['critical'])
            self.assertTrue(samples['late_ghost_hit']['critical'])
            self.assertEqual(samples['late_ghost_hit']['messages'],
                             blocked if name.endswith('inverse') else [ground_matchups.IMMUNE_MESSAGE])
            self.assertEqual(samples['early_BUG_BUZZ_dodge']['user_item'], 'NONE')
            self.assertEqual(samples['late_BUG_BUZZ_miss']['user_item'], 'BLUNDER_POLICY')
            self.assertFalse(samples['early_DISARM_VOICE_dodge']['checks'])
            self.assertLess(samples['mold_sub_HYPER_VOICE_hit']['substitute_hp'], 100)
        changed = copy.deepcopy(report)
        changed['groups']['player_ordinary']['samples']['late_protect_HYPER_VOICE_hit']['critical'] = []
        with self.assertRaises(ValueError):
            soundproof_turns.verify(changed, 'a' * 64)

    def test_fire_and_grass_absorption_requires_both_boosts_and_their_limits(self):
        groups = json.loads(fire_grass_absorption.REFERENCE.read_text())['groups']
        report = dict(source_commit=suite.source.PIN, production_rom_sha256='a' * 64, groups=groups)
        fire_grass_absorption.verify(report, 'a' * 64)
        for name, group in groups.items():
            self.assertEqual(group['turns'], 148 if name.startswith('trainer') else 145)
            samples = group['samples']
            fresh, powered = samples['EMBER_open_miss'], samples['FLARE_BLITZ_powered_dodge']
            self.assertEqual((fresh['flash_fire'], fresh['messages'][-1]), (True, 'Fire-type moves were powered up'))
            self.assertEqual((powered['actor_hp'], powered['messages'][-1]), (75, ground_matchups.IMMUNE_MESSAGE))
            self.assertEqual((samples['near_cap_hit']['attack_stage'], samples['near_cap_hit']['messages'][-1]),
                             (6, 'Attack rose'))
            self.assertEqual(samples['RAZOR_LEAF_attack_capped_hit']['messages'][-1], ground_matchups.IMMUNE_MESSAGE)
            self.assertEqual(samples['SOLAR_BEAM_open_miss']['user_item'], 'NONE')
            self.assertEqual(samples['GIGA_DRAIN_open_dodge']['actor_hp'], 75)
            self.assertEqual(samples['sub_FIRE_SPIN_hit']['substitute_hp'], 100)
            grass_sub = samples['sub_grass_hit']
            self.assertEqual((grass_sub['attack_stage'], grass_sub['substitute_hp'], grass_sub['target_hp']), (1, 100, 200))
            self.assertLess(samples['sub_damage_hit']['substitute_hp'], 100)
            self.assertTrue(samples['mold_trap_hit']['trapped'])
            self.assertGreater(samples['mold_drain_hit']['actor_hp'], 75)
            self.assertLess(samples['mold_recoil_hit']['actor_hp'], 75)
            if name.startswith('trainer'):
                self.assertTrue(samples['mold_rampage_hit']['rampage'])
        for key, field, stale in [('EMBER_open_miss', 'critical', []), ('near_cap_hit', 'attack_stage', 5),
                                  ('sub_FIRE_SPIN_hit', 'trapped', True), ('sub_grass_hit', 'attack_stage', 0)]:
            changed = copy.deepcopy(report)
            changed['groups']['trainer_inverse']['samples'][key][field] = stale
            with self.subTest(key=key), self.assertRaises(ValueError):
                fire_grass_absorption.verify(changed, 'a' * 64)

    def test_water_absorption_requires_substitute_priority_and_healing_on_both_charts(self):
        groups = json.loads(water_absorption.REFERENCE.read_text())['groups']
        report = dict(source_commit=suite.source.PIN, production_rom_sha256='a' * 64, groups=groups)
        water_absorption.verify(report, 'a' * 64)
        for group in groups.values():
            self.assertEqual(group['turns'], 119)
            samples = group['samples']
            sub = samples['sub_WATER_ABSORB_hit']
            self.assertEqual((sub['checks'], sub['critical'], sub['target_hp'], sub['substitute_hp'], sub['trapped']),
                             ([], [[1, [12], False]], 325, 100, False))
            self.assertEqual(samples['sub_protect_WATER_ABSORB_hit']['messages'], [ground_accuracy.PROTECTED])
            self.assertEqual(samples['wounded_DRY_SKIN_miss']['user_item'], 'BLUNDER_POLICY')
            self.assertLess(samples['sub_mold_damage_hit']['substitute_hp'], 100)
            self.assertTrue(samples['mold_trap_hit']['trapped'])
        changed = copy.deepcopy(report)
        changed['groups']['trainer_inverse']['samples']['CRABHAMMER_WATER_ABSORB_miss']['critical'] = []
        with self.assertRaises(ValueError):
            water_absorption.verify(changed, 'a' * 64)

    def test_ground_accuracy_requires_the_cartridge_rolls_messages_and_policy(self):
        groups = json.loads(ground_accuracy.REFERENCE.read_text())['groups']
        report = dict(source_commit=suite.source.PIN, production_rom_sha256='a' * 64, groups=groups)
        ground_accuracy.verify(report, 'a' * 64)
        with self.assertRaises(ValueError):
            ground_accuracy.verify(report, 'b' * 64)
        for side in ('player_', 'trainer_'):
            for chart in ('ordinary', 'inverse'):
                self.assertEqual(groups[side + chart]['turns'], 118)
            normal = groups[side + 'ordinary']['samples']
            self.assertEqual(normal['levitate_EARTHQUAKE_miss']['user_item'], 'BLUNDER_POLICY')
            self.assertEqual(normal['flying_EARTHQUAKE_miss']['speed'], 2)
            self.assertEqual(normal['levitate_BONEMERANG_retry_miss']['checks'], [[100, 90, [200, 190], False]])
            self.assertEqual(normal['levitate_HIDDEN_POWER_hit']['hidden_type'], 'GROUND')
            self.assertEqual(normal['ghost_HIDDEN_POWER_affection_0']['hidden_type'], 'UNKNOWN_T')
            self.assertEqual(normal['ghost_HIDDEN_POWER_affection_0']['variation'], [[1, 27, [15], 27]])
            for chart in ('ordinary', 'inverse'):
                hidden = groups[side + 'hidden_' + chart]
                self.assertEqual(hidden['turns'], 166)
                sample = hidden['samples']
                self.assertEqual(sample['dv_63_hit']['hidden_type'], 'FAIRY')
                self.assertEqual(sample['dv_32_hit']['variation'][0][1], 54 if chart == 'ordinary' else 13)
                self.assertEqual(sample['dv_32_miss']['hidden_type'], 'UNKNOWN_T')
                self.assertEqual(sample['dv_32_miss']['variation'], [[1, 27, [15], 27]])
                self.assertEqual(sample['VOLT_ABSORB_hit']['messages'], [ground_accuracy.ABSORBED])
                self.assertEqual(sample['VOLT_ABSORB_miss']['messages'], [ground_accuracy.MISS, ground_accuracy.POLICY])
                for forced in ('protect', 'flying', 'underground'):
                    self.assertEqual(sample[forced]['checks'], [])
                    self.assertEqual(sample[forced]['user_item'], 'BLUNDER_POLICY')
                    self.assertEqual(sample[forced]['hidden_type'], 'UNKNOWN_T')
        missing = copy.deepcopy(report)
        missing['groups']['trainer_hidden_inverse']['samples']['WATER_ABSORB_hit']['critical'] = []
        with self.assertRaises(ValueError):
            ground_accuracy.verify(missing, 'a' * 64)
        for key, field, value in (
                ('levitate_EARTHQUAKE_miss', 'critical', []), ('levitate_BONEMERANG_retry_miss', 'checks', []),
                ('flying_EARTHQUAKE_miss', 'messages', [ground_accuracy.POLICY, ground_accuracy.MISS]),
                ('flying_EARTHQUAKE_miss', 'user_item', 'BLUNDER_POLICY'),
                ('levitate_HIDDEN_POWER_miss', 'hidden_type', 'GROUND')):
            damaged = copy.deepcopy(report)
            damaged['groups']['player_ordinary']['samples'][key][field] = value
            with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                ground_accuracy.verify(damaged, 'a' * 64)

    def test_anticipation_requires_both_charts_sides_and_grounding_items(self):
        groups = json.loads(anticipation_entries.REFERENCE.read_text())['groups']
        self.assertEqual(sum(g['battles'] for g in groups.values()), 1416)
        report = dict(source_commit=suite.source.PIN, production_rom_sha256='a' * 64, groups=groups)
        anticipation_entries.verify(report, 'a' * 64)
        with self.assertRaises(ValueError):
            anticipation_entries.verify(report, 'b' * 64)
        for side in ('player_', 'trainer_'):
            for chart in ('ordinary_', 'inverse_'):
                prefix = side + chart
                self.assertEqual(groups[prefix + 'catalog']['battles'], 255)
                missing = copy.deepcopy(report)
                del missing['groups'][prefix + 'catalog']
                with self.assertRaises(ValueError):
                    anticipation_entries.verify(missing, 'a' * 64)
            controls = groups[side + 'ordinary_controls']['shuddered']
            self.assertIn('ZUBAT_IRON_BALL_EARTHQUAKE', controls)
            self.assertNotIn('ZUBAT_NONE_EARTHQUAKE', controls)
            self.assertNotIn('EEVEE_gap', controls)
            self.assertIn('EEVEE_zero_pp', controls)
            changed = copy.deepcopy(report)
            changed['groups'][side + 'ordinary_controls']['shuddered'].remove('ZUBAT_IRON_BALL_EARTHQUAKE')
            with self.assertRaises(ValueError):
                anticipation_entries.verify(changed, 'a' * 64)

    def test_forewarn_requires_both_catalogs_and_each_tie_boundary(self):
        groups = json.loads(forewarn_rolls.REFERENCE.read_text())['groups']
        self.assertEqual(sum(g['battles'] for g in groups.values()), 2118)
        self.assertEqual(sum(g['draws'] for g in groups.values()), 3592)
        report = dict(source_commit=suite.source.PIN, production_rom_sha256='a' * 64, groups=groups)
        forewarn_rolls.verify(report, 'a' * 64)
        with self.assertRaises(ValueError):
            forewarn_rolls.verify(report, 'b' * 64)
        with self.assertRaises(ValueError):
            forewarn_rolls.verify(dict(report, source_commit='0' * 40), 'a' * 64)
        for prefix in ('player_', 'trainer_'):
            controls = groups[prefix + 'controls']['samples']
            self.assertEqual(controls['VULPIX'], dict(draws=[128, 130, 75], revealed='SCRATCH'))
            self.assertEqual(controls['retry_twice'], dict(draws=[255, 255, 2, 183, 21], revealed='GUST'))
            self.assertEqual(controls['overtaken_1'], dict(draws=[1, 89], revealed='HYPER_BEAM'))
            self.assertEqual(controls['reset_0'], dict(draws=[0, 143], revealed='ICE_PUNCH'))
            self.assertEqual(controls['empty_slot'], dict(draws=[], revealed='GUST'))
            self.assertEqual(controls['only_status'], dict(draws=[], revealed=None))
            self.assertEqual(controls['depleted'], dict(draws=[], revealed='HYPER_BEAM'))
            self.assertEqual(groups[prefix + 'catalog']['battles'], 255)
            for n, limit in ((2, 254), (3, 255), (4, 252)):
                samples = groups[prefix + f'tie_{n}']['samples']
                self.assertEqual(len(samples[str(limit - 1)]['draws']), n - 1)
                self.assertEqual(len(samples[str(limit)]['draws']), n)
            changed = copy.deepcopy(report)
            changed['groups'][prefix + 'controls']['samples']['retry_twice']['draws'].pop(0)
            with self.assertRaises(ValueError):
                forewarn_rolls.verify(changed, 'a' * 64)
            changed = copy.deepcopy(report)
            changed['groups'][prefix + 'controls']['samples']['VULPIX']['revealed'] = 'TACKLE'
            with self.assertRaises(ValueError):
                forewarn_rolls.verify(changed, 'a' * 64)
            changed = copy.deepcopy(report)
            del changed['groups'][prefix + 'catalog']
            with self.assertRaises(ValueError):
                forewarn_rolls.verify(changed, 'a' * 64)
        changed = copy.deepcopy(report)
        changed['groups']['player_tie_4'] = groups['trainer_tie_4']
        with self.assertRaises(ValueError):
            forewarn_rolls.verify(changed, 'a' * 64)

    def test_stat_selection_preserves_retries_masks_and_item_order_on_both_sides(self):
        groups = json.loads(stat_rolls.REFERENCE.read_text())['groups']
        self.assertEqual(sum(g['battles'] for g in groups.values()), 2240)
        self.assertEqual(sum(g['draws'] for g in groups.values()), 4098)
        report = dict(source_commit=stat_rolls.PIN, production_rom_sha256='a' * 64, groups=groups)
        stat_rolls.verify(report, 'a' * 64)
        with self.assertRaises(ValueError):
            stat_rolls.verify(report, 'b' * 64)
        for prefix in ('player_', 'trainer_'):
            controls = groups[prefix + 'controls']['samples']
            self.assertEqual(controls['double_retry']['picks'],
                             [['raise', 31, [255, 255, 2], 'SPEED'], ['lower', 27, [183], 'SPATK']])
            self.assertEqual(controls['exclude_0']['picks'], [['raise', 31, [0], 'ATK']])
            self.assertEqual(groups[prefix + 'lower']['samples']['0']['picks'][1], ['lower', 30, [0, 141], 'DEF'])
            self.assertEqual(controls['gas']['picks'], [])
            self.assertEqual(controls['berry_caps_30']['foe'], [1, 0, 0, 0, 0, 0, 0])
            self.assertEqual(controls['berry_caps_31']['picks'], [])
            self.assertEqual(controls['berry_caps_31']['items'], ['STARF_BERRY', 'MIRROR_HERB'])
            self.assertEqual(controls['combined']['stages'], [2, -1, 0, 2, 0, 2, 3])
            self.assertEqual(controls['combined']['foe'], [2, 0, 0, 2, 0, 0, 0])
            self.assertEqual(controls['combined_repeat']['foe'][0], 4)
            self.assertEqual(controls['contrary_min']['picks'],
                             [['berry', 31, [0], 'ATK'], ['berry', 31, [143], 'SPATK']])
            self.assertEqual(controls['contrary_min']['items'][0], 'NONE')
            self.assertEqual(controls['contrary_floor']['items'][0], 'STARF_BERRY')
            changed = copy.deepcopy(report)
            changed['groups'][prefix + 'controls']['samples']['double_retry']['picks'][0][2].pop(0)
            with self.assertRaises(ValueError):
                stat_rolls.verify(changed, 'a' * 64)
            changed = copy.deepcopy(report)
            del changed['groups'][prefix + 'berry']
            with self.assertRaises(ValueError):
                stat_rolls.verify(changed, 'a' * 64)

    def test_recovery_requires_both_sides_and_preserves_draw_order(self):
        groups = json.loads(recovery_rolls.REFERENCE.read_text())['groups']
        self.assertEqual(sum(group['battles'] for group in groups.values()), 1604)
        report = dict(source_commit=recovery_rolls.PIN, production_rom_sha256='a' * 64, groups=groups)
        recovery_rolls.verify(report, 'a' * 64)
        with self.assertRaises(ValueError):
            recovery_rolls.verify(report, 'b' * 64)
        for prefix in ('player_', 'trainer_'):
            shed = groups[prefix + 'shed_skin']['samples']
            self.assertEqual([shed[key]['hp'] for key in ('76', '77')], [160, 140])
            harvest = groups[prefix + 'harvest']['samples']
            self.assertEqual([harvest[key]['held'] for key in ('127', '128')], ['ORAN_BERRY', 'NONE'])
            controls = groups[prefix + 'controls']['samples']
            self.assertEqual(controls['healthy_76']['checks'], [['shed_skin', [76]]])
            self.assertEqual(controls['combined_1']['checks'], [['affection', [190]], ['shed_skin', [230]]])
            self.assertEqual(controls['retry_twice']['checks'], [['affection', [255, 255, 2]]])
            self.assertFalse(controls['sun_128']['checks'])
            self.assertEqual(controls['cloud_128']['checks'], [['harvest', [128]]])
            self.assertEqual(controls['occupied']['used'], 'ORAN_BERRY')
            changed = copy.deepcopy(report)
            changed['groups'][prefix + 'controls']['samples']['combined_1']['checks'].pop()
            with self.assertRaises(ValueError):
                recovery_rolls.verify(changed, 'a' * 64)
            changed = copy.deepcopy(report)
            del changed['groups'][prefix + 'affection']
            with self.assertRaises(ValueError):
                recovery_rolls.verify(changed, 'a' * 64)

    def test_binding_requires_both_sides_and_distinguishes_blocked_hits_from_paused_binds(self):
        groups = json.loads(binding_rolls.REFERENCE.read_text())['groups']
        self.assertEqual(sum(group['turns'] for group in groups.values()), 1804)
        report = dict(source_commit=binding_rolls.PIN, production_rom_sha256='a' * 64, groups=groups)
        binding_rolls.verify(report, 'a' * 64)
        with self.assertRaises(ValueError):
            binding_rolls.verify(report, 'b' * 64)
        for prefix in ('player_', 'trainer_'):
            for move in binding_rolls.MOVES:
                sweep = groups[prefix + move]
                self.assertEqual(sweep['draws'], 256)
                self.assertEqual([sweep['samples'][key]['before'][1] for key in ('0', '1', '254', '255')],
                                 [4, 5, 4, 5])
            controls = groups[prefix + 'controls']['samples']
            self.assertEqual(controls['WRAP_grip_claw_0']['before'][1], 7)
            self.assertFalse(controls['WRAP_grip_claw_0']['draws'])
            self.assertEqual(controls['WRAP_bond_255']['draws'], [[2, 255]])
            self.assertEqual(controls['WHIRLPOOL_fragile_0']['substitute'], 0)
            self.assertFalse(controls['WRAP_guard_sub_255']['checks'])
            self.assertEqual(controls['FIRE_SPIN_infiltrator_0']['after'], ['FIRE_SPIN', 4])
            self.assertEqual(controls['WHIRLPOOL_infiltrator_break_255']['after'], ['WHIRLPOOL', 4])
            self.assertEqual(controls['WHIRLPOOL_release_0']['after'], [None, 0])
            changed = copy.deepcopy(report)
            changed['groups'][prefix + 'controls']['samples']['WRAP_guard_sub_255']['substitute'] = 7
            with self.assertRaises(ValueError):
                binding_rolls.verify(changed, 'a' * 64)
            changed = copy.deepcopy(report)
            del changed['groups'][prefix + 'WHIRLPOOL']
            with self.assertRaises(ValueError):
                binding_rolls.verify(changed, 'a' * 64)

    def test_magnitude_requires_release_power_order_and_both_sides(self):
        groups = json.loads(magnitude_rolls.REFERENCE.read_text())['groups']
        self.assertEqual(sum(g['turns'] for g in groups.values()), 1152)
        self.assertEqual(sum(g['announcements'] for g in groups.values()), 1152)
        report = dict(source_commit=magnitude_rolls.PIN, production_rom_sha256='a' * 64, groups=groups)
        magnitude_rolls.verify(report, 'a' * 64)
        with self.assertRaises(ValueError):
            magnitude_rolls.verify(report, 'b' * 64)
        for prefix in ('player_', 'trainer_'):
            normal = groups[prefix + 'normal']['samples']
            self.assertEqual([normal[key]['magnitude'][0][3:] for key in ('13', '14', '242', '243')],
                             [[10, 4], [30, 5], [110, 9], [150, 10]])
            controls = groups[prefix + 'controls']['samples']
            self.assertEqual(controls['bond_0']['magnitude'], [[1, 1, 0, 10, 4], [1, 2, 255, 150, 10]])
            self.assertFalse(controls['flinch_255']['magnitude'])
            self.assertFalse(controls['miss_90']['damage'])
            self.assertEqual(controls['miss_90']['magnitude'], [[1, 1, 90, 70, 7]])
            changed = copy.deepcopy(report)
            changed['groups'][prefix + 'controls']['samples']['bond_0']['magnitude'].pop()
            with self.assertRaises(ValueError):
                magnitude_rolls.verify(changed, 'a' * 64)
            changed = copy.deepcopy(report)
            del changed['groups'][prefix + 'critical']
            with self.assertRaises(ValueError):
                magnitude_rolls.verify(changed, 'a' * 64)

    def test_survival_checks_require_both_sides_all_bytes_and_the_current_rom(self):
        groups = json.loads(survival_rolls.REFERENCE.read_text())['groups']
        self.assertEqual(sum(g['battles'] for g in groups.values()), 2686)
        self.assertEqual(sum(g['strikes'] for g in groups.values()), 2692)
        self.assertEqual(sum(g['knockouts'] for g in groups.values()), 476)
        report = dict(source_commit=survival_rolls.PIN, production_rom_sha256='a' * 64, groups=groups)
        survival_rolls.verify(report, 'a' * 64)
        with self.assertRaises(ValueError):
            survival_rolls.verify(report, 'b' * 64)
        for prefix in ('player_', 'trainer_'):
            controls = groups[prefix + 'controls']['samples']
            self.assertEqual(controls['two_retries_band']['strikes'], [[[253, 250, 218], 19, 'FOCUS_BAND']])
            self.assertEqual(controls['double_45']['strikes'], [[[7], 29, 'FOCUS_BAND'], [[20], None, 'AFFECTION']])
            self.assertEqual(controls['sub_45']['sub'], 2)
            self.assertEqual(controls['sub_sash']['item'], 'NONE')
            self.assertEqual(controls['false_swipe_45']['strikes'], [[[7], 29, None]])
            band = groups[prefix + 'band']['samples']
            self.assertEqual([band[key]['hp'] for key in ('29', '30')], [1, 0])
            changed = copy.deepcopy(report)
            del changed['groups'][prefix + '220']
            with self.assertRaises(ValueError):
                survival_rolls.verify(changed, 'a' * 64)
            changed = copy.deepcopy(report)
            changed['groups'][prefix + 'nonlethal']['samples']['255']['strikes'][0][0].pop()
            with self.assertRaises(ValueError):
                survival_rolls.verify(changed, 'a' * 64)

    def test_protect_requires_chains_rejections_and_the_current_rom(self):
        groups = json.loads(protect_rolls.REFERENCE.read_text())['groups']
        self.assertEqual(sum(g['battles'] for g in groups.values()), 2208)
        self.assertEqual(sum(g['turns'] for g in groups.values()), 2240)
        report = dict(source_commit=protect_rolls.PIN, production_rom_sha256='a' * 64, groups=groups)
        protect_rolls.verify(report, 'a' * 64)
        with self.assertRaises(ValueError):
            protect_rolls.verify(report, 'b' * 64)
        for move in ('PROTECT', 'ENDURE'):
            label = 'trainer_' + move + '_controls'
            samples = groups[label]['samples']
            self.assertEqual(samples['stage_6_pass_6'][0]['draws'][-2:], [255, 36])
            self.assertEqual(samples['stage_6_pass_5'][0]['draws'][-2:], [255, 115])
            self.assertEqual(samples['retry_twice'][0]['draws'], [255, 255, 2])
            self.assertEqual([r['counter'] for r in samples['chain']], [1, 2, 3, 4, 5, 6, 6, 0, 1])
            changed = copy.deepcopy(report)
            del changed['groups']['player_' + move + '_1']
            with self.assertRaises(ValueError):
                protect_rolls.verify(changed, 'a' * 64)
            changed = copy.deepcopy(report)
            changed['groups'][label]['samples']['chain'][7]['draws'].pop()
            with self.assertRaises(ValueError):
                protect_rolls.verify(changed, 'a' * 64)

    def test_accuracy_requires_release_bytes_both_sides_and_current_rom(self):
        groups = json.loads(accuracy_rolls.REFERENCE.read_text())['groups']
        self.assertEqual(sum(group['turns'] for group in groups.values()), 2508)
        report = dict(source_commit=accuracy_rolls.PIN, production_rom_sha256='a' * 64, groups=groups)
        accuracy_rolls.verify(report, 'a' * 64)
        with self.assertRaises(ValueError):
            accuracy_rolls.verify(report, 'b' * 64)
        for group, field, value in (('player_SCRATCH', 'turns', 255), ('trainer_boundaries', 'sha256', '0' * 64),
                                    ('trainer_affection', 'samples', {}), ('player_controls', 'turns', 53)):
            changed = copy.deepcopy(report)
            changed['groups'][group][field] = value
            with self.subTest(group=group), self.assertRaises(ValueError):
                accuracy_rolls.verify(changed, 'a' * 64)

    def test_damage_rolls_require_the_release_turns_and_current_rom(self):
        groups = json.loads(damage_rolls.REFERENCE.read_text())['groups']
        self.assertEqual(sum(group['turns'] for group in groups.values()), 2316)
        report = dict(source_commit=damage_rolls.PIN, production_rom_sha256='a' * 64, groups=groups)
        damage_rolls.verify(report, 'a' * 64)
        with self.assertRaises(ValueError):
            damage_rolls.verify(report, 'b' * 64)
        for group, field, value in (('player_SCRATCH_normal', 'turns', 255), ('trainer_strikes', 'sha256', '0' * 64),
                                    ('player_controls', 'samples', {})):
            changed = copy.deepcopy(report)
            changed['groups'][group][field] = value
            with self.subTest(group=group), self.assertRaises(ValueError):
                damage_rolls.verify(changed, 'a' * 64)

    def test_passing_regressions_do_not_close_unverified_behavior(self):
        candidate = copy.deepcopy(self.report)
        candidate.update(execution='passed', complete_behavior_parity=True)
        with self.assertRaises(AssertionError):
            suite.require_complete(candidate)
        # Even relabeling every domain cannot hide missing block/effect evidence.
        for domain in candidate['domains']:
            domain['status'] = 'verified'
        with self.assertRaises(AssertionError):
            suite.require_complete(candidate)

    def test_generated_inventory_cannot_drop_a_file_label_or_test(self):
        generated = self.outputs[suite.MANIFEST]
        for key in ('source_files', 'regression_tests'):
            altered = copy.deepcopy(self.report)
            altered[key].pop()
            self.assertNotEqual(json.dumps(altered, indent=2)+'\n', generated)
        altered = copy.deepcopy(self.report)
        next(f for f in altered['source_files'] if f['blocks'])['blocks'].pop()
        self.assertNotEqual(json.dumps(altered, indent=2)+'\n', generated)


if __name__ == '__main__':
    unittest.main()
