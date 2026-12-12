"""Shared accuracy, type matchup and healing checks for cartridge absorption replays."""
import json

import accuracy_rolls
import critical_rolls
import ground_accuracy as accuracy
import ground_matchups as matchups
from action_interrupt_cases import digest
from build_pokemon_learnsets import PIN
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from ground_matchups import parameters
from type_ai_cases import matchup

MOVES = {name: (kind, int(power)) for name, _, power, kind, _, _, _, category in accuracy_rolls.ROWS
         if category != 'STATUS'}
ALWAYS_HIT = {row[0] for row in accuracy_rolls.ROWS if row[1] == 'EFFECT_ALWAYS_HIT'}
HP_FULL = 'HP is full'
HEALED = 'regained health'
FAILED = 'but it failed'
FIRE_POWERED = 'Fire-type moves were powered up'
ATTACK_ROSE = 'Attack rose'
GROUND_MESSAGES = {**accuracy.GROUND_MESSAGES, 11: HP_FULL, 12: HEALED, 13: FAILED,
                   14: FIRE_POWERED, 15: ATTACK_ROSE}


def target_hp(t):
    return 503


def initial_hp(t):
    if t.setup.startswith('sub') or t.setup == 'wounded':
        return 200
    return 502 if t.setup == 'nearly_full' else target_hp(t)


def turns(trainer, inverse, key, move, ability, *, defense='NORMAL', second_type=None, actor='STEADFAST',
          setup='open', outcomes=('hit', 'miss', 'dodge')):
    threshold = accuracy_rolls.BASE[move] * 3 // 4
    for outcome in outcomes:
        roll = (threshold if outcome == 'miss' else threshold - 1,)
        evade = 0 if outcome == 'dodge' else None
        yield key + '_' + outcome, accuracy.Trial(trainer, inverse, move, (defense, second_type or defense),
              'NONE', ability, actor, roll, evade=evade, setup=setup)


def expected(t, *, move_immunity=None, blocks_at_priority=False):
    checks = []
    kind, power = MOVES[t.move]
    protected = t.setup in ('protect', 'sub_protect')
    binding_sub = t.move in ('WHIRLPOOL', 'FIRE_SPIN') and t.setup.startswith('sub')
    # Protect precedes Substitute; a binding move behind Substitute skips Fly/Dig and accuracy.
    airborne = t.setup in ('flying', 'sub_flying')
    out_of_reach = t.setup == 'underground' or (airborne and t.move != 'THUNDER')
    no_guard = t.actor_ability == 'NO_GUARD'
    skip_accuracy = no_guard or t.move in ALWAYS_HIT
    forced = protected or (out_of_reach and not binding_sub and not no_guard)
    dodged = t.evade == 0 and not skip_accuracy
    if t.affection and not forced and not binding_sub and not skip_accuracy:
        checks.append([10, 1, t.sequence(10), dodged])
    missed = forced or binding_sub or dodged
    if not missed and not skip_accuracy:
        threshold = accuracy_rolls.accuracy(t)
        passed = t.roll[-1] % 100 < threshold
        checks.append([100, threshold, t.sequence(100), passed])
        missed = not passed
    chart = matchups.type_chart(t.inverse)[kind]
    scale = 16
    for defense in dict.fromkeys(t.defenses):
        scale = scale * matchup(chart, (defense,), t.actor_ability == 'SCRAPPY', False) // 10
    # The ordinary chart leaves Ground versus Flying to the airborne check.
    if kind == 'GROUND' and 'FLYING' in t.defenses and not t.inverse and t.target_item not in ('IRON_BALL', 'RING_TARGET'):
        scale = 0
    elemental = not forced and accuracy.ABSORBERS.get(t.target_ability) == kind and t.actor_ability != 'MOLD_BREAKER'
    absorbed = not missed if blocks_at_priority else bool(scale) and (move_immunity is not None or elemental)
    policy = t.item == 'BLUNDER_POLICY' and missed and not (forced or binding_sub or absorbed)
    hp = initial_hp(t)
    stages = [6, 6] if t.setup == 'capped' else [0, 0]
    flash_fire = t.setup == 'powered'
    attack_stage = {'attack_plus_five': 5, 'attack_capped': 6}.get(t.setup, 0)
    damage = []
    variation = []
    if absorbed:
        messages = [accuracy.ABSORBED]
        if move_immunity:
            messages = [move_immunity, matchups.IMMUNE_MESSAGE]
        elif t.target_ability in ('VOLT_ABSORB', 'WATER_ABSORB', 'DRY_SKIN'):
            messages.append(HP_FULL if hp == target_hp(t) else HEALED)
            hp = min(hp + target_hp(t) // 4, target_hp(t))
        elif t.target_ability == 'FLASH_FIRE':
            messages.append(matchups.IMMUNE_MESSAGE if flash_fire else FIRE_POWERED)
            flash_fire = True
        elif t.target_ability == 'SAP_SIPPER':
            messages.append(matchups.IMMUNE_MESSAGE if attack_stage == 6 else ATTACK_ROSE)
            attack_stage = min(6, attack_stage + 1)
        else:
            index = int(t.target_ability == 'LIGHTNING_ROD')  # Speed, Special Attack
            if stages[index] == 6:
                messages.append(matchups.IMMUNE_MESSAGE)
            else:
                stages[index] += 1
    else:
        attack, defense, user_type, _, _ = parameters(t)
        damage_scale = scale + scale // 2 if kind == user_type else scale
        amount = (22 * power * attack // defense // 50 + 2) * damage_scale // 16
        if amount > 1 and not blocks_at_priority:
            variation = [[1, amount, [t.variation], amount]]
        if missed:
            message = accuracy.MISS
            if protected:
                message = accuracy.PROTECTED
            elif binding_sub:
                message = FAILED
            elif dodged:
                message = accuracy.PLAYER_EVADED if t.trainer else accuracy.TRAINER_EVADED
            messages = [message, accuracy.POLICY] if policy else [message]
        elif not scale:
            messages = [matchups.IMMUNE_MESSAGE]
        else:
            damage = [amount]
            hp -= amount
            messages = [matchups.MESSAGES[scale]] if scale in matchups.MESSAGES else []
    critical = critical_rolls.CORE['rules']['critical_numerators'][int(t.move in critical_rolls.HIGH)]
    row = dict(checks=checks, critical=[] if blocks_at_priority else [[critical, [12], False]], variation=variation, hits=damage, target_hp=hp,
               target_stages=stages, messages=messages, pp=[9, 9], user_item='NONE' if policy or t.item == 'POWER_HERB' else t.item,
               target_item=t.target_item, speed=2 if policy else 0)
    if t.target_ability in ('FLASH_FIRE', 'SAP_SIPPER'):
        row.update(flash_fire=flash_fire, attack_stage=attack_stage)
    return row


def apply_substitute_and_trap(t, row):
    substitute_hp = 100 if t.setup.startswith('sub') else 0
    if substitute_hp and row['hits']:
        damage = sum(row['hits'])
        substitute_hp = max(0, substitute_hp - damage)
        row['target_hp'] += damage
    trapped = t.move in ('WHIRLPOOL', 'FIRE_SPIN') and bool(row['hits'])
    if trapped:
        row['target_hp'] -= target_hp(t) // 8
    row.update(substitute_hp=substitute_hp, trapped=trapped)
    return row


def pack(name, rows, trials, samples):
    if [key for key, _ in rows] != [key for key, _ in trials]:
        raise ValueError(f'Missing or reordered absorption turns in {name}')
    return dict(turns=len(rows), inputs_sha256=digest(trials), sha256=digest(rows),
                samples={key: row for key, row in rows if key in samples})


def verify(reference, report, rom_hash, groups, expected_row, samples):
    release = json.loads(reference.read_text())
    if (release['source_commit'] != PIN or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
            or report.get('source_commit') != PIN or report.get('production_rom_sha256') != rom_hash):
        raise ValueError(f'Incorrect source or production ROM for {reference.stem}')
    results = {name: pack(name, [(key, expected_row(t)) for key, t in trials], trials, samples)
               for name, trials in groups()}
    if release['groups'] != results or report.get('groups') != results:
        raise ValueError(f'Incomplete or inconsistent cartridge comparison for {reference.stem}')
