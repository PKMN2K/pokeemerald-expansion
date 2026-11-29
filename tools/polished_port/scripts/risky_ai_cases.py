"""Knockout score boundaries from the default release's AI_Risky and AIDamageCalc."""
from collections import Counter
from itertools import product
import re

from build_battle_suite import authenticated_sources, source
from type_ai_cases import read_chart, matchup


def cases(draws):
    files = source.sources()
    mapped = source.move_targets(files) | {'NONE': 'MOVE_NONE'}
    chart = read_chart(files['data/types/type_matchups.asm'])
    battle = authenticated_sources()
    effects = re.findall(r'^\s*db (EFFECT_\w+)', battle['data/battle/ai/risky_effects.asm']['text'], re.M)
    assert effects == ['EFFECT_EXPLOSION']
    groups = {'EFFECT_NORMAL_HIT': 32, 'EFFECT_PRIORITY_HIT': 6, 'EFFECT_HYPER_BEAM': 2, 'EFFECT_EXPLOSION': 1}
    counts = Counter()
    moves = {}
    categories = {}
    for line in source.default_lines(files['data/moves/moves.asm']):
        if line.startswith('move '):
            name, effect, power, kind, _, _, _, category = map(str.strip, line[5:].split(','))
            categories[name] = category
            if effect in groups:
                moves[name] = kind, int(power), category
                counts[effect] += 1
    assert counts == groups
    lists = {key: set(re.findall(r'^\s*db (\w+)$', battle[f'data/moves/{key}_moves.asm']['text'], re.M))
             for key in ('punching', 'launcher', 'slicing')}
    exceptions = set(re.findall(r'^\s*db (\w+)$', files['data/moves/abnormal_contact_moves.asm'], re.M))
    contact = {name for name, category in categories.items()
               if category == ('SPECIAL' if name in exceptions else 'PHYSICAL')}
    suppressed = set(re.findall(r'^\s*db (\w+)$', battle['data/abilities/mold_breaker_suppressed_abilities.asm']['text'], re.M))
    sounds = set(re.findall(r'^\s*db (\w+)$', files['data/moves/sound_moves.asm'], re.M))

    def damage(move, user_type, target_type, attacker, defender, previous, held, forced):
        kind, power, category = moves[move]
        if attacker == 'NEUTRALIZING_GAS' or (attacker == 'MOLD_BREAKER' and defender in suppressed):
            defender = 'NONE'
        if defender == 'NEUTRALIZING_GAS':
            attacker = 'NONE'
        physical = category == 'PHYSICAL'
        value = 22 * power * (100 if physical else 120)
        if attacker == 'TECHNICIAN' and power <= 60:
            value = value * 3 // 2
        if kind == 'NORMAL' and attacker in ('PIXILATE', 'GALVANIZE'):
            kind = 'FAIRY' if attacker == 'PIXILATE' else 'ELECTRIC'
            value = value * 6 // 5
        if ((attacker == 'SHARPNESS' and previous in lists['slicing'])
                or (attacker == 'MEGA_LAUNCHER' and previous in lists['launcher'])):
            value = value * 3 // 2
        if attacker == 'IRON_FIST' and previous in lists['punching']:
            value = value * 6 // 5
        if (attacker == 'TOUGH_CLAWS' and previous in contact and held != 'PROTECTIVE_PADS'
                and not (held == 'PUNCHING_GLOVE' and previous in lists['punching'])):
            value = value * 13 // 10
        if held == 'PUNCHING_GLOVE' and previous in lists['punching']:
            value = value * 11 // 10
        if ((not forced and (kind, defender) in (('WATER','WATER_ABSORB'), ('GRASS','SAP_SIPPER'), ('ELECTRIC','LIGHTNING_ROD')))
                or move == 'EXPLOSION' and defender == 'DAMP' or defender == 'SOUNDPROOF' and previous in sounds):
            return 0
        effectiveness = matchup(chart[kind], (target_type,), False, False)
        if not effectiveness:
            return 0
        value = value // (100 if physical else 80) // 50 + 2
        modifier = 16 * effectiveness // 10
        if kind == user_type:
            modifier += modifier // 2
        damage = max(1, value * modifier // 16)
        if attacker == 'PARENTAL_BOND':
            damage += max(1, value * modifier // 64)
        return damage

    def row(slots, target_hp, user_hp=100, seed=7, mask=0, user_type='MYSTERY', target_type='NORMAL',
            attacker='NONE', defender='NONE', previous='NONE', held='NONE', forced=False):
        rng = draws(seed)
        scores = [100] * 4
        for i, move in enumerate(slots):
            if mask & (1 << i) or move not in moves:
                continue
            if move == 'EXPLOSION' and (2 * user_hp > 100 or next(rng) & 255 < 200):
                continue
            scores[i] += 5 * (damage(move, user_type, target_type, attacker, defender, previous, held, forced) > target_hp)
        return ('{{' + ', '.join(mapped[m] for m in slots) + '}, {' + ', '.join(map(str, scores)) + '}, '
                + f'{target_hp}, {user_hp}, {seed}, {next(rng)}, {mask}, TYPE_{user_type}, TYPE_{target_type}, '
                + f'ABILITY_{attacker}, ABILITY_{defender}, {mapped[previous]}, ITEM_{held}, {int(forced)}' + '},')

    seeds = {b: next(s for s in range(65536) if next(draws(s)) & 255 == b) for b in (199, 200)}
    for move, (kind, _, _) in moves.items():
        for user_type, target_type, ability in ((kind, 'NORMAL', 'NONE'), ('MYSTERY', 'GHOST', 'TECHNICIAN'),
                                                ('MYSTERY', 'NORMAL', 'PARENTAL_BOND')):
            expected = damage(move, user_type, target_type, ability, 'NONE', 'NONE', 'NONE', False)
            for diff in (-1, 0, 1):
                yield row((move, 'SPLASH', move, 'NONE'), max(1, expected + diff), 50, seeds[200], 4,
                          user_type, target_type, ability)
    for slots, hp, seed, mask in product((('EXPLOSION', 'SURF', 'EXPLOSION', 'NONE'), ('SURF', 'EXPLOSION', 'SCRATCH', 'EXPLOSION')),
                                         (49, 50, 51), seeds.values(), (0, 1, 2, 5, 15)):
        yield row(slots, 20, hp, seed, mask)
    for move, attack, defense, held, prev, forced in (
            ('HYPER_VOICE', 'NONE', 'SOUNDPROOF', 'NONE', 'GROWL', False),
            ('HYPER_VOICE', 'NONE', 'SOUNDPROOF', 'NONE', 'NONE', False),
            ('SURF', 'NONE', 'WATER_ABSORB', 'NONE', 'NONE', False),
            ('SURF', 'NONE', 'WATER_ABSORB', 'NONE', 'NONE', True),
            ('SURF', 'MOLD_BREAKER', 'WATER_ABSORB', 'NONE', 'NONE', False),
            ('EXPLOSION', 'NONE', 'DAMP', 'NONE', 'NONE', True),
            ('SCRATCH', 'GALVANIZE', 'LIGHTNING_ROD', 'NONE', 'NONE', False),
            ('SCRATCH', 'PIXILATE', 'NONE', 'NONE', 'NONE', False),
            ('DRAGON_CLAW', 'SHARPNESS', 'NONE', 'NONE', 'CUT', False),
            ('DRAGON_PULSE', 'MEGA_LAUNCHER', 'NONE', 'NONE', 'DRAGON_PULSE', False),
            ('TACKLE', 'IRON_FIST', 'NONE', 'PUNCHING_GLOVE', 'MACH_PUNCH', False),
            ('TACKLE', 'TOUGH_CLAWS', 'NONE', 'NONE', 'SCRATCH', False),
            ('TACKLE', 'TOUGH_CLAWS', 'NONE', 'PROTECTIVE_PADS', 'SCRATCH', False)):
        for prev_move in (prev, 'NONE'):
            value = damage(move, 'FAIRY', 'NORMAL', attack, defense, prev_move, held, forced)
            for diff in (-1, 0):
                yield row((move, 'SPLASH', 'NONE', 'NONE'), max(1, value + diff), 50, seeds[200], 0,
                          'FAIRY', 'NORMAL', attack, defense, prev_move, held, forced)
