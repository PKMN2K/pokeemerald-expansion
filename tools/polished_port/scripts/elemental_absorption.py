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
         if kind in ('WATER', 'ELECTRIC') and category != 'STATUS'}
HP_FULL = 'HP is full'
HEALED = 'regained health'
FAILED = 'but it failed'
GROUND_MESSAGES = {**accuracy.GROUND_MESSAGES, 11: HP_FULL, 12: HEALED, 13: FAILED}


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


def expected(t):
    checks = []
    kind, power = MOVES[t.move]
    protected = t.setup in ('protect', 'sub_protect')
    binding_sub = t.move == 'WHIRLPOOL' and t.setup.startswith('sub')
    # Protect precedes Substitute; a binding move behind Substitute skips Fly/Dig and accuracy.
    airborne = t.setup in ('flying', 'sub_flying')
    out_of_reach = t.setup == 'underground' or (airborne and t.move != 'THUNDER')
    forced = protected or (out_of_reach and not binding_sub)
    dodged = t.evade == 0
    if t.affection and not forced and not binding_sub:
        checks.append([10, 1, t.sequence(10), dodged])
    missed = forced or binding_sub or dodged
    if not missed:
        threshold = accuracy_rolls.accuracy(t)
        passed = t.roll[-1] % 100 < threshold
        checks.append([100, threshold, t.sequence(100), passed])
        missed = not passed
    chart = matchups.type_chart(t.inverse)[kind]
    scale = 16
    for defense in dict.fromkeys(t.defenses):
        scale = scale * matchup(chart, (defense,), False, False) // 10
    absorbed = bool(scale) and not forced and accuracy.ABSORBERS.get(t.target_ability) == kind and t.actor_ability != 'MOLD_BREAKER'
    policy = missed and not (forced or binding_sub or absorbed)
    hp = initial_hp(t)
    stages = [6, 6] if t.setup == 'capped' else [0, 0]
    damage = []
    variation = []
    if absorbed:
        messages = [accuracy.ABSORBED]
        if t.target_ability in ('VOLT_ABSORB', 'WATER_ABSORB', 'DRY_SKIN'):
            messages.append(HP_FULL if hp == target_hp(t) else HEALED)
            hp = min(hp + target_hp(t) // 4, target_hp(t))
        else:
            index = int(t.target_ability == 'LIGHTNING_ROD')  # Speed, Special Attack
            if stages[index] == 6:
                messages.append(matchups.IMMUNE_MESSAGE)
            else:
                stages[index] += 1
    else:
        attack, defense, _, _, _ = parameters(t)
        amount = (22 * power * attack // defense // 50 + 2) * scale // 16
        if amount:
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
    return dict(checks=checks, critical=[[critical, [12], False]], variation=variation, hits=damage, target_hp=hp,
                target_stages=stages, messages=messages, pp=[9, 9], user_item='NONE' if policy else t.item,
                target_item=t.target_item, speed=2 if policy else 0)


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
