"""Trainer Types and Status scores from the pinned move data, abilities and matchup tables."""
from collections import Counter
from itertools import product
import re

from build_battle_suite import ROOT, authenticated_sources, source


SCORED_TYPES = {'ICE': 11, 'DARK': 11, 'FIGHTING': 17, 'GHOST': 10, 'PSYCHIC': 21,
                'FLYING': 12, 'BUG': 8, 'STEEL': 8, 'ROCK': 8, 'POISON': 9, 'UNKNOWN_T': 3, 'DRAGON': 6, 'FAIRY': 7,
                'NORMAL': 70, 'GROUND': 8, 'FIRE': 10, 'ELECTRIC': 9, 'GRASS': 14, 'WATER': 13}


def read_chart(text):
    entries = {}
    after_foresight = False
    for line in source.default_lines(text):
        if line == 'db $fe':
            after_foresight = True
        elif match := re.fullmatch(r'db (\w+),\s*(\w+),\s*(\w+)', line):
            entries.setdefault(match[1], []).append((match[2], match[3], after_foresight))
    return entries


def matchup(entries, defenses, bypass_ghost, ring):
    value = 10  # EFFECTIVE in the source.
    for defense, multiplier, after_foresight in entries:
        if after_foresight and bypass_ghost:
            break
        if defense not in defenses:
            continue
        if multiplier == 'SUPER_EFFECTIVE':
            value *= 2
        elif multiplier == 'NOT_VERY_EFFECTIVE':
            value //= 2
        elif multiplier == 'NO_EFFECT':
            if not ring:
                return 0
        else:
            raise ValueError(multiplier)
    return value


def cases():
    files = source.sources()
    mapped = source.move_targets(files)
    mapped['NONE'] = 'MOVE_NONE'
    moves = {}
    by_effect = {}
    explosions = set()
    for line in source.default_lines(files['data/moves/moves.asm']):
        if line.startswith('move '):
            name, effect, power, kind, _, _, _, category = (x.strip() for x in line[5:].split(','))
            moves[name] = (kind, int(power))
            if effect == 'EFFECT_EXPLOSION':
                explosions.add(name)
            assert (category == 'STATUS') == (int(power) == 0)
            if category == 'STATUS':
                by_effect.setdefault(effect.removeprefix('EFFECT_'), set()).add(name)
    assert Counter(kind for kind, _ in moves.values()) == SCORED_TYPES and len(moves) == 255
    sleep, confusion = by_effect['SLEEP'], by_effect['CONFUSE']
    poison = by_effect['POISON'] | by_effect['TOXIC']
    paralyze = by_effect['PARALYZE']
    burn, attract = by_effect['BURN'], by_effect['ATTRACT']
    status_moves = sleep | confusion | poison | paralyze | burn | attract
    battle = authenticated_sources()
    status_asm = battle['engine/battle/ai/scoring.asm']['text'].split('AI_Status:', 1)[1].split('AI_Risky:', 1)[0]
    routed = set(re.findall(r'^\s*cp EFFECT_(\w+)', status_asm, re.M))
    assert status_moves == set().union(*(by_effect.get(effect, set()) for effect in routed)) and len(status_moves) == 14
    assert poison == {'POISONPOWDER', 'TOXIC'} and paralyze == {'GLARE', 'STUN_SPORE', 'THUNDER_WAVE'}
    assert burn == {'WILL_O_WISP'} and attract == {'ATTRACT'}
    assert not any('HELD_PREVENT_' in line for line in source.default_lines(files['data/items/attributes.asm']))
    fixtures = ROOT / 'tools/polished_port/fixtures/battle_logic'
    charts = (read_chart(files['data/types/type_matchups.asm']), read_chart((fixtures / 'inverse_type_matchups.asm').read_text()))
    types = sorted(charts[0])
    assert len(types) == 18 and set(types) == charts[1].keys()
    assert [sum(map(len, chart.values())) for chart in charts] == [119, 120]
    sounds = set(re.findall(r'^\s*db (\w+)$', files['data/moves/sound_moves.asm'], re.M))
    powders = set(re.findall(r'^\s*db (\w+)$', files['data/moves/powder_moves.asm'], re.M))
    bullets = set(re.findall(r'^\s*db (\w+)$', (fixtures / 'bullet_moves.asm').read_text(), re.M))
    entries = battle['data/abilities/type_nullification_abilities.asm']['text']
    absorbs = dict(re.findall(r'^\s*db (\w+),\s*(\w+)$', entries, re.M))
    assert len(absorbs) == 7
    mold_breaker = battle['data/abilities/mold_breaker_suppressed_abilities.asm']['text']
    suppressed = set(re.findall(r'^\s*db (\w+)$', mold_breaker, re.M))

    def row(slots, defenses, inverse=False, mask=0, previous='NONE', attacker='NONE', defender='NONE',
            item='NONE', identified=False, layers=('TYPES',), sun=False, substitute=False, forced=False):
        bypass_ghost = identified or (defender != 'NEUTRALIZING_GAS' and attacker in ('SCRAPPY', 'MINDS_EYE'))
        active = defender
        if attacker == 'NEUTRALIZING_GAS' or (attacker == 'MOLD_BREAKER' and defender in suppressed):
            active = 'NONE'
        nullified = ((active == 'SOUNDPROOF' and previous in sounds) or (active == 'BULLETPROOF' and previous in bullets))
        powder_immune = 'GRASS' in defenses or item == 'SAFETY_GOGGLES' or active == 'OVERCOAT'
        airborne = item != 'IRON_BALL' and (active == 'LEVITATE' or item == 'AIR_BALLOON'
                   or ('FLYING' in defenses and not inverse and item != 'RING_TARGET'))
        attacks = {moves[move][0] for j, move in enumerate(slots) if move in moves and moves[move][1] and not mask & (1 << j)}
        deltas = []
        for i, move in enumerate(slots):
            kind, power = moves.get(move, (None, 0))
            delta = 0
            if move in moves and not mask & (1 << i):
                value = matchup(charts[inverse].get(kind, ()), defenses, bypass_ghost, item == 'RING_TARGET')
                absorbs_move = absorbs.get(active) == kind and (power or active in ('FLASH_FIRE', 'LIGHTNING_ROD'))
                if (nullified or (kind == 'GROUND' and airborne) or (move in powders and powder_immune)
                        or (active == 'DAMP' and move in explosions) or (absorbs_move and not forced)):
                    value = 0
                if 'TYPES' in layers:
                    if value == 0:
                        delta -= 10
                    elif value > 10 and power:
                        delta += 1
                    elif value < 10 and attacks - {kind}:
                        delta -= 1
                if 'STATUS' in layers and move in status_moves:
                    blocked = (move in sleep and (not value or active in ('VITAL_SPIRIT', 'INSOMNIA'))
                               or move in confusion and active == 'OWN_TEMPO'
                               or move in poison and (not value or 'POISON' in defenses or active == 'IMMUNITY')
                               or move in paralyze and (not value or 'ELECTRIC' in defenses or active == 'LIMBER')
                               or move in burn and ('FIRE' in defenses or active == 'WATER_VEIL')
                               or move in attract and active == 'OBLIVIOUS'
                               or active == 'LEAF_GUARD' and sun and item != 'UTILITY_UMBRELLA' and attacker != 'CLOUD_NINE'
                               or substitute and move not in sounds and not (attacker == 'INFILTRATOR' and defender != 'NEUTRALIZING_GAS'))
                    if blocked:
                        delta -= 10
            deltas.append(str(delta))
        ids = ', '.join(mapped[m] for m in slots)
        flags = ' | '.join('POLISHED_AI_' + layer for layer in layers)
        return ('{{' + ids + '}, {' + ', '.join(deltas) + '}, '
                + f'TYPE_{defenses[0]}, TYPE_{defenses[1]}, {int(inverse)}, {mask}, {mapped[previous]}, '
                + f'ABILITY_{attacker}, ABILITY_{defender}, ITEM_{item}, {int(identified)}, {flags}, '
                + f'{int(sun)}, {int(substitute)}, {int(forced)}' + '},')

    for name, defense, inverse in product(moves, types, (False, True)):
        alternative = 'ICE_BEAM' if moves[name][0] == 'NORMAL' else 'TACKLE'
        yield row((name, alternative, 'NONE', 'NONE'), (defense, defense), inverse)
    for defenses, mask, inverse in product((('WATER', 'PSYCHIC'), ('DRAGON', 'FLYING'), ('FIRE', 'STEEL')),
                                           (0, 2, 4, 6, 8, 14, 15), (False, True)):
        for slots in (('ICE_BEAM', 'NONE', 'CRUNCH', 'HAZE'), ('NASTY_PLOT', 'ICE_PUNCH', 'BITE', 'HAIL'),
                      ('ICY_WIND', 'HAZE', 'HAIL', 'ICE_BEAM'), ('BULK_UP', 'COUNTER', 'MIRROR_COAT', 'NIGHT_SHADE'),
                      ('CURSE', 'CALM_MIND', 'SEISMIC_TOSS', 'FUTURE_SIGHT')):
            yield row(slots, defenses, inverse, mask)
    for pair in (('GHOST', 'ICE'), ('NORMAL', 'PSYCHIC'), ('DARK', 'FIGHTING')):
        for defenses, inverse, item, identified, abilities in product(
                (pair, pair[::-1]), (False, True), ('NONE', 'RING_TARGET'), (False, True),
                (('NONE', 'NONE'), ('SCRAPPY', 'NONE'), ('MINDS_EYE', 'NONE'), ('SCRAPPY', 'NEUTRALIZING_GAS'),
                 ('MINDS_EYE', 'NEUTRALIZING_GAS'))):
            yield row(('BRICK_BREAK', 'SHADOW_BALL', 'PSYCHIC_M', 'BULK_UP'), defenses, inverse,
                      item=item, identified=identified, attacker=abilities[0], defender=abilities[1])
    for previous, defender, attacker in product(('NONE', 'GROWL', 'SHADOW_BALL', 'AURA_SPHERE', 'FOCUS_BLAST'),
                                               ('SOUNDPROOF', 'BULLETPROOF'), ('NONE', 'MOLD_BREAKER', 'NEUTRALIZING_GAS')):
        for slots in (('ICE_BEAM', 'HAZE', 'DARK_PULSE', 'HONE_CLAWS'), ('AURA_SPHERE', 'HEX', 'FOCUS_BLAST', 'TRICK')):
            yield row(slots, ('GRASS', 'GHOST'), previous=previous, attacker=attacker, defender=defender)
    # AI_Types calls the matchup routine directly, including for a trainer with Corrosion.
    for defenses, item, attacker, defender, inverse in product(
            (('DARK', 'DARK'), ('GRASS', 'FAIRY'), ('STEEL', 'GRASS'), ('FAIRY', 'STEEL')),
            ('NONE', 'RING_TARGET', 'SAFETY_GOGGLES'), ('NONE', 'CORROSION', 'MOLD_BREAKER', 'NEUTRALIZING_GAS'),
            ('NONE', 'OVERCOAT'), (False, True)):
        yield row(('POISONPOWDER', 'TOXIC', 'SLUDGE_BOMB', 'HIDDEN_POWER'), defenses, inverse,
                  attacker=attacker, defender=defender, item=item)
    for previous, defender in product(('NONE', 'BUG_BUZZ', 'ROCK_BLAST'), ('NONE', 'SOUNDPROOF', 'BULLETPROOF')):
        yield row(('BUG_BUZZ', 'ROCK_BLAST', 'STRUGGLE', 'METRONOME'), ('PSYCHIC', 'FLYING'),
                  previous=previous, defender=defender)
    for defenses, mask, inverse in product((('BUG', 'FIGHTING'), ('ROCK', 'STEEL'), ('FAIRY', 'ICE')),
                                           (0, 1, 2, 4, 6, 8, 12, 15), (False, True)):
        for slots in (('CUT', 'AIR_SLASH', 'X_SCISSOR', 'HIDDEN_POWER'), ('SANDSTORM', 'TOXIC_SPIKES', 'ROOST', 'STRUGGLE')):
            yield row(slots, defenses, inverse, mask)

    # Damp reads the candidate effect. Soundproof and Bulletproof read the previous selection.
    for defender, previous, attacker, mask in product(
            ('DAMP', 'SOUNDPROOF', 'BULLETPROOF'), ('NONE', 'EXPLOSION', 'HYPER_VOICE', 'SHADOW_BALL'),
            ('NONE', 'MOLD_BREAKER', 'NEUTRALIZING_GAS'), (0, 1, 2, 8)):
        yield row(('EXPLOSION', 'HYPER_VOICE', 'DISARM_VOICE', 'SUPER_FANG'), ('NORMAL', 'NORMAL'),
                  mask=mask, previous=previous, attacker=attacker, defender=defender)

    for defenses, item, inverse, attacker, identified in product(
            (('GHOST', 'ROCK'), ('GHOST', 'GHOST'), ('FAIRY', 'DRAGON'), ('STEEL', 'FAIRY')),
            ('NONE', 'RING_TARGET'), (False, True), ('NONE', 'SCRAPPY', 'MINDS_EYE', 'PIXILATE'), (False, True)):
        yield row(('SONIC_BOOM', 'DRAGON_RAGE', 'DRAGON_DANCE', 'MOONBLAST'), defenses, inverse,
                  item=item, attacker=attacker, identified=identified)

    for defenses, defender, item, attacker in product(
            (('GRASS', 'WATER'), ('WATER', 'WATER'), ('FIRE', 'FLYING')),
            ('NONE', 'OVERCOAT', 'SAP_SIPPER'), ('NONE', 'SAFETY_GOGGLES'), ('NONE', 'MOLD_BREAKER')):
        yield row(('LEECH_SEED', 'STUN_SPORE', 'SLEEP_POWDER', 'SPORE'), defenses,
                  item=item, attacker=attacker, defender=defender)
    for defenses, mask, inverse in product((('STEEL', 'STEEL'), ('FAIRY', 'GHOST'), ('DRAGON', 'DARK')),
                                           (0, 2, 4, 6, 8, 12, 14, 15), (False, True)):
        yield row(('RETURN', 'EXTREMESPEED', 'SWEET_KISS', 'DRAGON_CLAW'), defenses, inverse, mask)
        yield row(('LEECH_SEED', 'DRAGONBREATH', 'DAZZLINGLEAM', 'CHARM'), defenses, inverse, mask)

    for defenses, item, defender, attacker, inverse in product(
            (('FLYING', 'FLYING'), ('ELECTRIC', 'FLYING'), ('FLYING', 'ELECTRIC'), ('GRASS', 'FLYING'), ('FIRE', 'FIRE')),
            ('NONE', 'IRON_BALL', 'AIR_BALLOON', 'RING_TARGET'), ('NONE', 'LEVITATE'), ('NONE', 'MOLD_BREAKER', 'NEUTRALIZING_GAS'),
            (False, True)):
        yield row(('EARTHQUAKE', 'EARTH_POWER', 'SPIKES', 'TACKLE'), defenses, inverse,
                  attacker=attacker, defender=defender, item=item)
    for defenses, inverse, mask in product((('GHOST', 'STEEL'), ('GROUND', 'ROCK'), ('WATER', 'DRAGON')),
                                           (False, True), (0, 1, 2, 4, 8, 12, 15)):
        yield row(('RECOVER', 'SWORDS_DANCE', 'RAIN_DANCE', 'MUD_SLAP'), defenses, inverse, mask)
    for previous, attacker, defender in product(('NONE', 'HEAL_BELL', 'PERISH_SONG', 'SHADOW_BALL'),
                                                ('NONE', 'MOLD_BREAKER'), ('SOUNDPROOF', 'BULLETPROOF', 'WATER_ABSORB', 'DRY_SKIN')):
        yield row(('HEAL_BELL', 'RAIN_DANCE', 'SPLASH', 'PROTECT'), ('WATER', 'WATER'),
                  previous=previous, attacker=attacker, defender=defender)

    # Check every move of each absorbed type against each corresponding source ability,
    # including status moves and the two forced misses that take precedence over absorption.
    for ability, kind in absorbs.items():
        for name, (move_type, _) in moves.items():
            if move_type != kind:
                continue
            for forced, attacker in product((False, True), ('NONE', 'MOLD_BREAKER', 'NEUTRALIZING_GAS')):
                yield row((name, 'ROCK_SLIDE', 'RAIN_DANCE', 'NONE'), ('WATER', 'GROUND'),
                          defender=ability, attacker=attacker, forced=forced)
                yield row((name, 'THUNDER_WAVE', 'SUNNY_DAY', 'LEECH_SEED'), ('NORMAL', 'NORMAL'),
                          defender=ability, attacker=attacker, forced=forced)

    for layers in (('STATUS',), ('TYPES', 'STATUS')):
        for slots in (('SING', 'HYPNOSIS', 'SPORE', 'SLEEP_POWDER'),
                      ('CONFUSE_RAY', 'SWEET_KISS', 'SUPERSONIC', 'SWAGGER')):
            for defense, mask, inverse, item in product(('GRASS', 'GHOST', 'DARK'), (0, 5), (False, True),
                                                       ('NONE', 'RING_TARGET', 'SAFETY_GOGGLES', 'CHESTO_BERRY', 'PERSIM_BERRY')):
                yield row(slots, (defense, defense), inverse, mask, item=item, layers=layers)
            for defender, attacker, sub in product(('INSOMNIA', 'VITAL_SPIRIT', 'OWN_TEMPO', 'OVERCOAT', 'NEUTRALIZING_GAS'),
                                                  ('NONE', 'MOLD_BREAKER', 'NEUTRALIZING_GAS', 'INFILTRATOR'), (False, True)):
                yield row(slots, ('NORMAL', 'NORMAL'), defender=defender, attacker=attacker, substitute=sub, layers=layers)
            for sun, attacker, item in product((False, True), ('NONE', 'CLOUD_NINE', 'MOLD_BREAKER', 'NEUTRALIZING_GAS'),
                                              ('NONE', 'UTILITY_UMBRELLA')):
                yield row(slots, ('NORMAL', 'NORMAL'), sun=sun, defender='LEAF_GUARD', attacker=attacker, item=item, layers=layers)
            for previous, defender in product(('NONE', 'GROWL', 'SHADOW_BALL'), ('SOUNDPROOF', 'BULLETPROOF')):
                yield row(slots, ('NORMAL', 'NORMAL'), previous=previous, defender=defender, layers=layers)

        for slots in (('TOXIC', 'POISONPOWDER', 'WILL_O_WISP', 'ATTRACT'),
                      ('THUNDER_WAVE', 'STUN_SPORE', 'GLARE', 'THUNDERBOLT')):
            for defense, item, attacker, inverse in product(('POISON', 'STEEL', 'ELECTRIC', 'GROUND', 'GRASS', 'FIRE', 'GHOST'),
                                                          ('NONE', 'RING_TARGET', 'SAFETY_GOGGLES', 'LUM_BERRY'),
                                                          ('NONE', 'CORROSION'), (False, True)):
                yield row(slots, ('NORMAL', defense), inverse, layers=layers, attacker=attacker, item=item)
            for defender, attacker, sub in product(('IMMUNITY', 'LIMBER', 'WATER_VEIL', 'OBLIVIOUS', 'FLASH_FIRE', 'LIGHTNING_ROD'),
                                                  ('NONE', 'MOLD_BREAKER', 'NEUTRALIZING_GAS', 'INFILTRATOR'), (False, True)):
                yield row(slots, ('NORMAL', 'NORMAL'), layers=layers, defender=defender, attacker=attacker, substitute=sub)
            for sun, item in product((False, True), ('NONE', 'UTILITY_UMBRELLA')):
                yield row(slots, ('NORMAL', 'NORMAL'), layers=layers, defender='LEAF_GUARD', sun=sun, item=item)
