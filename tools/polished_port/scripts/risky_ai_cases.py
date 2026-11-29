"""Knockout score boundaries from the default release's AI_Risky and AIDamageCalc."""
from collections import Counter
from itertools import product
import re

from build_battle_suite import ROOT, attacks, authenticated_sources, source
from type_ai_cases import read_chart, matchup


def cases(draws):
    files = source.sources()
    mapped = source.move_targets(files) | {'NONE': 'MOVE_NONE'}
    chart = read_chart(files['data/types/type_matchups.asm'])
    battle = authenticated_sources()
    effects = re.findall(r'^\s*db (EFFECT_\w+)', battle['data/battle/ai/risky_effects.asm']['text'], re.M)
    assert effects == ['EFFECT_EXPLOSION']
    groups = {'EFFECT_NORMAL_HIT': 32, 'EFFECT_PRIORITY_HIT': 6, 'EFFECT_HYPER_BEAM': 2, 'EFFECT_EXPLOSION': 1}
    hit_effects = {
        'EFFECT_FLINCH_HIT': 12, 'EFFECT_SP_DEF_DOWN_HIT': 8, 'EFFECT_PARALYZE_HIT': 7,
        'EFFECT_CONFUSE_HIT': 6, 'EFFECT_LEECH_HIT': 6, 'EFFECT_BURN_HIT': 5, 'EFFECT_POISON_HIT': 4,
        'EFFECT_ALWAYS_HIT': 5, 'EFFECT_FREEZE_HIT': 3, 'EFFECT_SWITCH_HIT': 2, 'EFFECT_TRAP': 3,
        'EFFECT_RAMPAGE': 3, 'EFFECT_SPEED_DOWN_HIT': 3, 'EFFECT_ATTACK_DOWN_HIT': 2,
        'EFFECT_ACCURACY_DOWN_HIT': 2, 'EFFECT_DEFENSE_DOWN_HIT': 2, 'EFFECT_FLY': 2, 'EFFECT_DOUBLE_HIT': 2,
        'EFFECT_PAY_DAY': 1, 'EFFECT_SUCKER_PUNCH': 1, 'EFFECT_STOMP': 1, 'EFFECT_BODY_SLAM': 1,
        'EFFECT_CLOSE_COMBAT': 1, 'EFFECT_SOLAR_BEAM': 1, 'EFFECT_THUNDER': 1, 'EFFECT_MAGNITUDE': 1,
        'EFFECT_DREAM_EATER': 1, 'EFFECT_TRI_ATTACK': 1, 'EFFECT_THIEF': 1, 'EFFECT_SPEED_UP_HIT': 1,
        'EFFECT_FALSE_SWIPE': 1, 'EFFECT_BUG_BITE': 1, 'EFFECT_DEFENSE_UP_HIT': 1, 'EFFECT_SACRED_FIRE': 1,
        'EFFECT_ATTACK_UP_HIT': 1, 'EFFECT_ALL_UP_HIT': 1, 'EFFECT_SP_ATK_DOWN_HIT': 1,
    }
    groups.update(hit_effects)
    _, _, scripts = attacks.inventory()
    counts = Counter()
    hit_moves = []
    sheer_force = set()
    moves = {}
    categories = {}
    for line in source.default_lines(files['data/moves/moves.asm']):
        if line.startswith('move '):
            name, effect, power, kind, _, _, _, category = map(str.strip, line[5:].split(','))
            categories[name] = category
            if effect in groups:
                moves[name] = kind, int(power), category
                counts[effect] += 1
                if effect in hit_effects:
                    hit_moves.append(name)
                if 'effectchance' in scripts[effect]['commands'] or 'selfeffectchance' in scripts[effect]['commands']:
                    sheer_force.add(name)
    assert counts == groups
    lists = {key: set(re.findall(r'^\s*db (\w+)$', battle[f'data/moves/{key}_moves.asm']['text'], re.M))
             for key in ('punching', 'launcher', 'slicing')}
    exceptions = set(re.findall(r'^\s*db (\w+)$', files['data/moves/abnormal_contact_moves.asm'], re.M))
    contact = {name for name, category in categories.items()
               if category == ('SPECIAL' if name in exceptions else 'PHYSICAL')}
    suppressed = set(re.findall(r'^\s*db (\w+)$', battle['data/abilities/mold_breaker_suppressed_abilities.asm']['text'], re.M))
    sounds = set(re.findall(r'^\s*db (\w+)$', files['data/moves/sound_moves.asm'], re.M))

    bullet_list = (ROOT / 'tools/polished_port/fixtures/battle_logic/bullet_moves.asm').read_text()
    bullets = set(re.findall(r'^\s*db (\w+)$', bullet_list, re.M))
    absorbs = dict(re.findall(r'^\s*db (\w+),\s*(\w+)$',
                             battle['data/abilities/type_nullification_abilities.asm']['text'], re.M))

    def damage(move, user_type, target_type, attacker, defender, previous, held, forced):
        kind, power, category = moves[move]
        if attacker == 'NEUTRALIZING_GAS' or (attacker == 'MOLD_BREAKER' and defender in suppressed):
            defender = 'NONE'
        if defender == 'NEUTRALIZING_GAS':
            attacker = 'NONE'
        double_hit = move in ('DOUBLE_KICK', 'BONEMERANG')
        if double_hit:
            power *= 2
        elif move == 'MAGNITUDE':
            power = 70
        physical = category == 'PHYSICAL'
        value = 22 * power * (100 if physical else 120)
        if attacker == 'TECHNICIAN' and power <= 60:
            value = value * 3 // 2
        if attacker == 'SHEER_FORCE' and move in sheer_force:
            value = value * 13 // 10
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
        if (not forced and absorbs.get(defender) == kind
                or kind == 'GROUND' and (defender == 'LEVITATE' or target_type == 'FLYING')
                or move == 'EXPLOSION' and defender == 'DAMP'
                or defender == 'SOUNDPROOF' and previous in sounds
                or defender == 'BULLETPROOF' and previous in bullets):
            return 0
        effectiveness = matchup(chart[kind], (target_type,), False, False)
        if not effectiveness:
            return 0
        value = value // (100 if physical else 80) // 50 + 2
        modifier = 16 * effectiveness // 10
        if kind == user_type:
            modifier += modifier // 2
        damage = max(1, value * modifier // 16)
        if attacker == 'PARENTAL_BOND' and not double_hit:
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

    # Sheer Force reads the candidate's effect script, even on the first turn.
    # Draining HP is part of the hit and spends no secondary-effect draw.
    for move in hit_moves:
        target_type = 'PSYCHIC' if moves[move][0] == 'GHOST' else 'NORMAL'
        for defender, previous in (('SHIELD_DUST', 'ABSORB'), ('NEUTRALIZING_GAS', 'FIRE_PUNCH')):
            expected = damage(move, 'MYSTERY', target_type, 'SHEER_FORCE', defender, previous, 'NONE', False)
            for hp in (expected - 1, expected):
                yield row((move, 'GIGA_DRAIN', 'FIRE_PUNCH', 'NONE'), hp, target_type=target_type,
                          attacker='SHEER_FORCE', defender=defender, previous=previous)

    for slots, defender, previous in (
            (('FOCUS_BLAST', 'ZAP_CANNON', 'SLUDGE_BOMB', 'BITE'), 'BULLETPROOF', 'SHADOW_BALL'),
            (('BUG_BUZZ', 'ROCK_SLIDE', 'HURRICANE', 'DARK_PULSE'), 'SOUNDPROOF', 'GROWL'),
            (('EARTH_POWER', 'ACID', 'PSYCHIC_M', 'GUNK_SHOT'), 'LEVITATE', 'NONE'),
            (('WATERFALL', 'SCALD', 'WATER_PULSE', 'GIGA_DRAIN'), 'WATER_ABSORB', 'NONE'),
            (('FIRE_PUNCH', 'EMBER', 'FLAMETHROWER', 'FIRE_BLAST'), 'FLASH_FIRE', 'NONE'),
            (('THUNDERPUNCH', 'SPARK', 'THUNDERBOLT', 'THUNDERSHOCK'), 'MOTOR_DRIVE', 'NONE'),
            (('GIGA_DRAIN', 'DRAINING_KISS', 'LEECH_LIFE', 'DRAIN_PUNCH'), 'LIQUID_OOZE', 'NONE')):
        for attacker, prior, mask in product(('NONE', 'MOLD_BREAKER'), sorted({previous, 'NONE'}), (0, 5, 10)):
            yield row(slots, 1, mask=mask, attacker=attacker, defender=defender, previous=prior)

    # The preview scores combined power for a two-strike move and uses 70 for Magnitude.
    # Against a neutral target these boundaries distinguish Technician and Parental Bond.
    for move, ability in product(('DOUBLE_KICK', 'BONEMERANG', 'MAGNITUDE'),
                                 ('NONE', 'TECHNICIAN', 'PARENTAL_BOND', 'SKILL_LINK')):
        expected = damage(move, 'MYSTERY', 'WATER', ability, 'NONE', 'NONE', 'NONE', False)
        for hp in (expected - 1, expected, expected + 1):
            yield row((move, 'FALSE_SWIPE', move, 'NONE'), hp, mask=4, attacker=ability, target_type='WATER')
