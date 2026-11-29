"""Trainer scoring fixtures measured with AI_Risky and AI_Aggressive in Polished Crystal v3.2.3."""
from itertools import product


# A level-50 Staryu (100 Attack, 120 Sp. Atk) faces a Water-type Smeargle
# (100 Defense, 80 Sp. Def). Columns are no ability, Technician and Parental Bond.
DAMAGE = {
    "ACROBATICS": (52, 76, 64),
    "DOUBLE_SLAP": (21, 31, 21),
    "GUST": (28, 41, 35),
    "FLARE_BLITZ": (27, 27, 33),
    "HEX": (44, 44, 55),
    "TAKE_DOWN": (41, 41, 51),
    "DOUBLE_EDGE": (54, 54, 67),
    "PIN_MISSILE": (35, 35, 35),
    "SONIC_BOOM": (20, 20, 40),
    "LOW_KICK": (37, 37, 46),
    "COUNTER": (2, 2, 3),
    "SEISMIC_TOSS": (50, 50, 100),
    "DRAGON_RAGE": (40, 40, 80),
    "EARTHQUAKE": (46, 46, 57),
    "AVALANCHE": (14, 20, 17),
    "RAGE": (10, 15, 12),
    "NIGHT_SHADE": (50, 50, 100),
    "ROCK_BLAST": (35, 35, 35),
    "VENOSHOCK": (44, 44, 55),
    "ICICLE_SPEAR": (17, 17, 17),
    "HI_JUMP_KICK": (59, 59, 73),
    "BRAVE_BIRD": (54, 54, 67),
    "POLISHED_FURY_STRIKES": (28, 41, 28),
    "SUPER_FANG": (50, 50, 100),
    "FACADE": (32, 32, 40),
    "GYRO_BALL": (5, 7, 6),
    "REVERSAL": (10, 15, 12),
    "WILD_CHARGE": (82, 82, 102),
    "ROLLOUT": (15, 21, 18),
    "RETURN": (29, 29, 36),
    "PSYSTRIKE": (54, 54, 67),
    "PURSUIT": (19, 28, 23),
    "RAPID_SPIN": (24, 35, 30),
    "KNOCK_OFF": (30, 30, 37),
    "HIDDEN_POWER": (48, 48, 60),
    "MIRROR_COAT": (2, 2, 3),
    "FUTURE_SIGHT": (81, 81, 101),
    "BRICK_BREAK": (35, 35, 43),
    "STRUGGLE": (24, 35, 48),
}

MULTI_HIT = {"DOUBLE_SLAP": 28, "PIN_MISSILE": 46, "ROCK_BLAST": 46,
             "ICICLE_SPEAR": 23, "POLISHED_FURY_STRIKES": 37}


def row(draws, slots, scores, hp, *, ability='NONE', defender='NONE', target='WATER',
        previous='NONE', item='NONE', seed=7, mask=0, charged=False, aggressive=False):
    rng = draws(seed)
    for i, move in enumerate(slots):
        if move in MULTI_HIT and not mask & (1 << i) and ability != 'SKILL_LINK':
            if item == 'LOADED_DICE':
                next(rng)
            else:
                while next(rng) & 255 >= 252:
                    pass
    return ('{{' + ', '.join('MOVE_' + m for m in slots) + '}, {' + ', '.join(map(str, scores))
            + f'}}, {hp}, {3 if charged else 100}, {seed}, {next(rng)}, {mask}, TYPE_MYSTERY, TYPE_{target}, '
            + f'ABILITY_{ability}, ABILITY_{defender}, MOVE_{previous}, ITEM_{item}, FALSE, '
            + f'{int(charged)}, {int(aggressive)}' + '},')


def remaining_risky_cases(draws):
    def boundary(move, damage, **state):
        # A disabled copy must neither score nor consume RNG.
        for hp in sorted({max(1, damage - 1), max(1, damage), damage + 1}):
            yield row(draws, (move, 'SPLASH', move, 'NONE'), (100 + 5 * (damage > hp), 100, 100, 100),
                      hp, mask=4, **state)

    for move, values in DAMAGE.items():
        for ability, damage in zip(('NONE', 'TECHNICIAN', 'PARENTAL_BOND'), values):
            if move == 'SUPER_FANG':
                for hp in (1, 2, 3, 100, 299):
                    predicted = max(1, hp // 2) * (2 if ability == 'PARENTAL_BOND' else 1)
                    yield row(draws, (move, 'NONE', 'NONE', 'NONE'), (100 + 5 * (predicted > hp), 100, 100, 100),
                              hp, ability=ability)
            else:
                yield from boundary(move, damage, ability=ability)

    # Poison on both battlers, Light Screen, an item on each side, a pending switch,
    # Defense Curl, max friendship, all odd DVs, low user HP and a faster defender.
    for move, damage in {'ACROBATICS': 26, 'HEX': 46, 'FACADE': 64, 'VENOSHOCK': 46, 'RETURN': 46,
                         'PURSUIT': 38, 'KNOCK_OFF': 45, 'HIDDEN_POWER': 25, 'GYRO_BALL': 34,
                         'REVERSAL': 90, 'LOW_KICK': 37, 'BRICK_BREAK': 35, 'ROLLOUT': 15,
                         'PSYSTRIKE': 28, 'AVALANCHE': 14}.items():
        yield from boundary(move, damage, charged=True, item='POTION', defender='LIGHT_METAL')

    rejection = next(s for s in range(65536) if next(draws(s)) & 255 >= 252)
    for move, four_hits in MULTI_HIT.items():
        for ability, item in product(('NONE', 'SKILL_LINK'), ('NONE', 'LOADED_DICE')):
            yield from boundary(move, four_hits if item == 'LOADED_DICE' else DAMAGE[move][0],
                                ability=ability, item=item, seed=rejection)

    for move, target, damage in (('SEISMIC_TOSS', 'GHOST', 0), ('SONIC_BOOM', 'GHOST', 0),
                                 ('NIGHT_SHADE', 'NORMAL', 0), ('DRAGON_RAGE', 'FAIRY', 0),
                                 ('STRUGGLE', 'GHOST', 48), ('DOUBLE_SLAP', 'GHOST', 0),
                                 ('HIDDEN_POWER', 'GHOST', 0)):
        yield from boundary(move, damage, target=target, ability='PARENTAL_BOND', seed=rejection)


def aggressive_cases(draws):
    # AIDamageCalc results against the Water-type target in the shared damage fixture.
    damage = {
        'ACROBATICS': 52, 'KARATE_CHOP': 24, 'DOUBLE_SLAP': 21, 'AERIAL_ACE': 28, 'DRAGON_CLAW': 37,
        'PAY_DAY': 19, 'FIRE_PUNCH': 17, 'ICE_PUNCH': 17, 'THUNDERPUNCH': 70, 'SCRATCH': 19, 'X_SCISSOR': 37,
        'NIGHT_SLASH': 32, 'AIR_SLASH': 51, 'CUT': 14, 'GUST': 28, 'WING_ATTACK': 28, 'SUCKER_PUNCH': 32,
        'FLY': 41, 'DAZZLING_GLEAM': 54, 'VOLT_SWITCH': 96, 'VINE_WHIP': 42, 'STOMP': 30, 'DOUBLE_KICK': 28,
        'FLARE_BLITZ': 27, 'STONE_EDGE': 46, 'FOCUS_BLAST': 81, 'HEADBUTT': 32, 'HORN_ATTACK': 30, 'HEX': 44,
        'TACKLE': 19, 'BODY_SLAM': 39, 'WRAP': 8, 'TAKE_DOWN': 41, 'THRASH': 54, 'DOUBLE_EDGE': 54,
        'POISON_STING': 8, 'U_TURN': 32, 'PIN_MISSILE': 35, 'BITE': 28, 'SONIC_BOOM': 20, 'ACID': 28,
        'EMBER': 14, 'FLAMETHROWER': 30, 'WATER_GUN': 14, 'HYDRO_PUMP': 37, 'SURF': 30, 'ICE_BEAM': 30,
        'BLIZZARD': 37, 'PSYBEAM': 44, 'BUBBLE_BEAM': 22, 'AURORA_BEAM': 22, 'HYPER_BEAM': 101, 'PECK': 17,
        'DRILL_PECK': 37, 'CLOSE_COMBAT': 54, 'LOW_KICK': 37, 'SEISMIC_TOSS': 50, 'STRENGTH': 37, 'ABSORB':
        30, 'MEGA_DRAIN': 56, 'RAZOR_LEAF': 52, 'SOLAR_BEAM': 162, 'PETAL_DANCE': 162, 'DRAGON_RAGE': 40,
        'FIRE_SPIN': 14, 'THUNDERSHOCK': 56, 'THUNDERBOLT': 122, 'THUNDER': 148, 'ROCK_THROW': 24,
        'EARTHQUAKE': 46, 'AVALANCHE': 14, 'DIG': 41, 'CONFUSION': 35, 'PSYCHIC': 61, 'QUICK_ATTACK': 19,
        'RAGE': 10, 'NIGHT_SHADE': 50, 'DRAGON_PULSE': 58, 'ROCK_BLAST': 35, 'AQUA_TAIL': 20, 'FLASH_CANNON':
        27, 'SCALD': 24, 'LICK': 15, 'GUNK_SHOT': 54, 'VENOSHOCK': 44, 'EARTH_POWER': 61, 'FIRE_BLAST': 37,
        'WATERFALL': 18, 'ICICLE_CRASH': 19, 'SWIFT': 41, 'IRON_HEAD': 18, 'ICICLE_SPEAR': 17, 'BULLDOZE':
        28, 'HI_JUMP_KICK': 59, 'DREAM_EATER': 68, 'POISON_JAB': 37, 'BULLET_PUNCH': 9, 'LEECH_LIFE': 37,
        'DRAINING_KISS': 35, 'BRAVE_BIRD': 54, 'WATER_PULSE': 20, 'DIZZY_PUNCH': 32, 'EXTRASENSORY': 54,
        'CRABHAMMER': 23, 'EXPLOSION': 112, 'POLISHED_FURY_STRIKES': 28, 'BONEMERANG': 46, 'ROCK_SLIDE': 35,
        'HYPER_FANG': 37, 'TRI_ATTACK': 54, 'SUPER_FANG': 50, 'SLASH': 32, 'GIGA_IMPACT': 68, 'DRAIN_PUNCH':
        35, 'THIEF': 28, 'ZEN_HEADBUTT': 37, 'FACADE': 32, 'FLAME_CHARGE': 12, 'HYPER_VOICE': 61,
        'GYRO_BALL': 5, 'ENERGY_BALL': 122, 'AEROBLAST': 68, 'SEED_BOMB': 74, 'REVERSAL': 10, 'ASTONISH': 15,
        'ICE_SHARD': 9, 'MACH_PUNCH': 19, 'FEINT_ATTACK': 28, 'SLUDGE_BOMB': 61, 'MUD_SLAP': 15, 'OCTAZOOKA':
        25, 'ZAP_CANNON': 162, 'ICY_WIND': 19, 'POWER_GEM': 54, 'WILD_CHARGE': 82, 'POWER_WHIP': 108,
        'OUTRAGE': 54, 'GIGA_DRAIN': 102, 'ROLLOUT': 15, 'FALSE_SWIPE': 19, 'SPARK': 60, 'BUG_BITE': 28,
        'STEEL_WING': 16, 'RETURN': 29, 'PSYSTRIKE': 54, 'BUG_BUZZ': 61, 'SACRED_FIRE': 23, 'MAGNITUDE': 32,
        'DYNAMICPUNCH': 46, 'MEGAHORN': 54, 'DRAGONBREATH': 41, 'PURSUIT': 19, 'RAPID_SPIN': 24,
        'SHADOW_CLAW': 32, 'IRON_TAIL': 23, 'METAL_CLAW': 12, 'AURA_SPHERE': 54, 'HURRICANE': 74,
        'KNOCK_OFF': 30, 'HIDDEN_POWER': 48, 'CROSS_CHOP': 46, 'AQUA_JET': 9, 'CRUNCH': 37, 'EXTREMESPEED':
        37, 'ANCIENTPOWER': 41, 'SHADOW_BALL': 54, 'FUTURE_SIGHT': 81, 'BRICK_BREAK': 35, 'WHIRLPOOL': 14,
        'DARK_PULSE': 54, 'MOONBLAST': 64, 'PLAY_ROUGH': 41, 'DISARMING_VOICE': 28, 'STRUGGLE': 24,
    }
    for first, second in product(damage, repeat=2):
        scores = (99, 100, 100, 100) if damage[first] <= damage[second] else (100, 100, 99, 100)
        # The fourth, disabled attack would otherwise participate in the comparison.
        yield row(draws, (first, 'SPLASH', second, 'EARTHQUAKE'), scores, 100, aggressive=True, mask=8)

    for slots, target, ability, defender, previous, scores in (
            ('TACKLE SCRATCH QUICK_ATTACK SPLASH', 'GHOST', 'NONE', 'NONE', 'NONE', (89, 89, 100, 100)),
            ('SURF WATER_GUN TACKLE BITE', 'WATER', 'NONE', 'WATER_ABSORB', 'NONE', (89, 89, 99, 100)),
            ('SCRATCH SURF EMBER THUNDERSHOCK', 'NORMAL', 'NONE', 'SOUNDPROOF', 'GROWL', (89, 89, 89, 100)),
            ('TACKLE SCRATCH EMBER VINE_WHIP', 'GHOST', 'PIXILATE', 'NONE', 'NONE', (89, 89, 100, 99)),
            ('COUNTER WATER_GUN MIRROR_COAT SURF', 'WATER', 'NONE', 'NONE', 'NONE', (100, 99, 100, 100)),
            ('THUNDERSHOCK BITE SURF EMBER', 'GROUND', 'NONE', 'NONE', 'NONE', (89, 99, 100, 99)),
            ('QUICK_ATTACK EMBER TACKLE SURF', 'GRASS', 'NONE', 'FLASH_FIRE', 'NONE', (99, 89, 99, 100)),
            ('TACKLE QUICK_ATTACK VINE_WHIP BITE', 'NORMAL', 'NONE', 'SAP_SIPPER', 'NONE', (99, 99, 89, 100))):
        yield row(draws, slots.split(), scores, 100, target=target, ability=ability, defender=defender,
                  previous=previous, aggressive=True)

    rejection = next(s for s in range(65536) if next(draws(s)) & 255 >= 252)
    for slots, state, scores in (
            ('ACROBATICS FLY SPLASH COUNTER', {}, (100, 99, 100, 100)),
            ('ACROBATICS FLY SPLASH COUNTER', {'item': 'POTION'}, (99, 100, 100, 100)),
            ('STONE_EDGE HEX MIRROR_COAT SPLASH', {}, (100, 99, 100, 100)),
            ('STONE_EDGE HEX MIRROR_COAT SPLASH', {'charged': True}, (99, 100, 100, 100)),
            ('SONIC_BOOM PAY_DAY QUICK_ATTACK SPLASH', {}, (100, 99, 99, 100)),
            ('SONIC_BOOM PAY_DAY QUICK_ATTACK SPLASH', {'ability': 'TECHNICIAN'}, (99, 99, 100, 100)),
            ('SONIC_BOOM PAY_DAY DOUBLE_SLAP SPLASH', {'target': 'GHOST', 'seed': rejection}, (89, 89, 100, 100)),
            ('VOLT_SWITCH THUNDERPUNCH HYDRO_PUMP BUBBLE_BEAM', {'target': 'GROUND'}, (89, 89, 100, 99)),
            ('FLAMETHROWER FIRE_PUNCH ICE_PUNCH DRAGON_CLAW', {'defender': 'FLASH_FIRE'}, (89, 89, 99, 100)),
            ('FLAMETHROWER FIRE_PUNCH ICE_PUNCH DRAGON_CLAW', {'defender': 'FLASH_FIRE', 'ability': 'MOLD_BREAKER'}, (99, 99, 99, 100)),
            ('SEISMIC_TOSS NIGHT_SHADE DRAGON_RAGE SONIC_BOOM', {}, (99, 100, 99, 99)),
            ('SEISMIC_TOSS NIGHT_SHADE DRAGON_RAGE SONIC_BOOM', {'target': 'GHOST'}, (89, 100, 99, 89)),
            ('SEISMIC_TOSS NIGHT_SHADE DRAGON_RAGE SONIC_BOOM', {'target': 'NORMAL'}, (100, 89, 99, 99)),
            ('SEISMIC_TOSS NIGHT_SHADE DRAGON_RAGE SONIC_BOOM', {'target': 'FAIRY', 'ability': 'PARENTAL_BOND'}, (99, 100, 89, 99)),
            ('EXPLOSION HYPER_BEAM DRAGON_PULSE AQUA_TAIL', {}, (100, 99, 99, 99)),
            ('EXPLOSION HYPER_BEAM DRAGON_PULSE AQUA_TAIL', {'defender': 'DAMP'}, (89, 100, 99, 99)),
            ('EXPLOSION HYPER_BEAM DRAGON_PULSE AQUA_TAIL', {'defender': 'DAMP', 'ability': 'MOLD_BREAKER'}, (100, 99, 99, 99)),
            ('EARTHQUAKE DIG EARTH_POWER BULLDOZE', {'defender': 'LEVITATE'}, (89, 89, 89, 100)),
            ('EARTHQUAKE DIG EARTH_POWER BULLDOZE', {'defender': 'LEVITATE', 'ability': 'MOLD_BREAKER'}, (99, 99, 100, 99)),
            ('EARTHQUAKE VENOSHOCK WATER_PULSE SCALD', {}, (100, 99, 99, 99)),
            ('EARTHQUAKE VENOSHOCK WATER_PULSE SCALD', {'charged': True}, (99, 100, 99, 99)),
            ('PETAL_DANCE SOLAR_BEAM MEGA_DRAIN CRABHAMMER', {'defender': 'SAP_SIPPER'}, (89, 89, 89, 100)),
            ('ROCK_BLAST ICICLE_SPEAR DRAGON_RAGE SEISMIC_TOSS', {'seed': rejection, 'target': 'GRASS'}, (99, 100, 99, 99)),
            ('ROCK_BLAST ICICLE_SPEAR DRAGON_RAGE SEISMIC_TOSS', {'seed': rejection, 'target': 'GRASS', 'ability': 'SKILL_LINK'}, (99, 100, 99, 99)),
            ('ROCK_BLAST ICICLE_SPEAR DRAGON_RAGE SEISMIC_TOSS', {'seed': rejection, 'target': 'GRASS', 'item': 'LOADED_DICE'}, (99, 100, 99, 99)),
            ('ROCK_BLAST ICICLE_SPEAR DRAGON_RAGE SEISMIC_TOSS', {'seed': rejection, 'item': 'LOADED_DICE', 'mask': 8}, (100, 99, 99, 100)),
            ('SHADOW_CLAW SHADOW_BALL STRUGGLE FUTURE_SIGHT', {'target': 'NORMAL'}, (89, 89, 99, 100)),
            ('DARK_PULSE DISARMING_VOICE AURA_SPHERE SHADOW_BALL', {'defender': 'SOUNDPROOF', 'previous': 'GROWL'}, (89, 89, 89, 100)),
            ('DARK_PULSE DISARMING_VOICE AURA_SPHERE SHADOW_BALL', {'defender': 'BULLETPROOF'}, (99, 99, 99, 100)),
            ('HIDDEN_POWER AURA_SPHERE STRUGGLE CROSS_CHOP', {'target': 'GHOST', 'charged': True}, (100, 89, 99, 89)),
            ('HIDDEN_POWER AURA_SPHERE STRUGGLE CROSS_CHOP', {'target': 'GHOST'}, (99, 89, 100, 89)),
            ('KNOCK_OFF ROCK_SLIDE STRUGGLE SHADOW_CLAW', {'charged': True}, (100, 99, 99, 99)),
            ('KNOCK_OFF ROCK_SLIDE STRUGGLE SHADOW_CLAW', {}, (99, 100, 99, 99)),
            ('REVERSAL RETURN PSYSTRIKE GYRO_BALL', {}, (99, 99, 100, 99)),
            ('REVERSAL RETURN PSYSTRIKE GYRO_BALL', {'charged': True}, (100, 99, 99, 99)),
            ('THIEF PURSUIT FACADE SLASH', {}, (99, 99, 99, 100)),
            ('THIEF PURSUIT FACADE SLASH', {'charged': True}, (99, 99, 100, 99)),
            ('GYRO_BALL ICICLE_SPEAR ICE_SHARD MACH_PUNCH', {}, (99, 99, 99, 100)),
            ('GYRO_BALL ICICLE_SPEAR ICE_SHARD MACH_PUNCH', {'charged': True}, (100, 99, 99, 99)),
            ('HYPER_VOICE BUG_BUZZ TRI_ATTACK SLUDGE_BOMB', {'defender': 'SOUNDPROOF', 'previous': 'GROWL'}, (89, 89, 89, 100)),
            ('HYPER_VOICE BUG_BUZZ TRI_ATTACK SLUDGE_BOMB', {'defender': 'SOUNDPROOF', 'previous': 'GROWL', 'ability': 'MOLD_BREAKER'}, (99, 99, 99, 100)),
            ('FOCUS_BLAST HYPER_BEAM PSYBEAM BLIZZARD', {'defender': 'BULLETPROOF', 'previous': 'SHADOW_BALL'}, (89, 89, 89, 100))):
        yield row(draws, slots.split(), scores, 100, aggressive=True, **state)

    # Rank both multi-hit attacks in slot order. Loaded Dice changes the winner,
    # while Skill Link and disabled slots change how many random bytes are used.
    slots = ('PIN_MISSILE', 'HYDRO_PUMP', 'DOUBLE_SLAP', 'SPLASH')
    for ability, item in product(('NONE', 'SKILL_LINK'), ('NONE', 'LOADED_DICE')):
        scores = (100, 99, 99, 100) if item == 'LOADED_DICE' else (99, 100, 99, 100)
        yield row(draws, slots, scores, 100, ability=ability, item=item, seed=rejection, aggressive=True)
    yield row(draws, slots, (100, 100, 100, 100), 100, mask=3, seed=rejection, aggressive=True)

    slots = ('POLISHED_FURY_STRIKES', 'BONEMERANG', 'ROCK_SLIDE', 'MAGNITUDE')
    for state in ({}, {'item': 'LOADED_DICE'}, {'ability': 'SKILL_LINK'}, {'ability': 'PARENTAL_BOND'}):
        yield row(draws, slots, (99, 100, 99, 99), 100, seed=rejection, aggressive=True, **state)
    yield row(draws, slots, (99, 89, 100, 89), 100, seed=rejection, aggressive=True, defender='LEVITATE')
    yield row(draws, slots, (89, 100, 100, 99), 100, seed=rejection, aggressive=True, target='GHOST', mask=2)

    # Seismic Toss deals 50. Super Fang halves current HP and wins a tie from slot two.
    slots = ('SEISMIC_TOSS', 'SUPER_FANG', 'DRAGON_RAGE', 'SONIC_BOOM')
    for hp in (1, 99, 100, 101, 102, 299):
        scores = (100, 99, 99, 99) if hp < 100 else (99, 100, 99, 99)
        yield row(draws, slots, scores, hp, aggressive=True)
    for hp, scores in ((99, (100, 99, 99, 99)), (101, (99, 100, 99, 99))):
        yield row(draws, slots, scores, hp, ability='PARENTAL_BOND', aggressive=True)
    yield row(draws, slots, (89, 89, 100, 89), 299, target='GHOST', aggressive=True)
