"""Controlled damage inputs shared by the release and Johto strike replays."""
import json

from action_interrupt_cases import digest
from build_pokemon_learnsets import PIN, default_lines, sources
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from critical_rolls import HIGH, MULTI, REFERENCE as CRITICAL, Trial

REFERENCE = CRITICAL.with_name('damage_rolls.json')
FIXED = {'SONIC_BOOM': 20, 'DRAGON_RAGE': 40, 'SEISMIC_TOSS': 50, 'NIGHT_SHADE': 50, 'SUPER_FANG': 75}
# The last and first HP values on each side of the five power transitions at 150 HP.
REVERSAL_HP = (1, 6, 7, 15, 16, 31, 32, 53, 54, 103, 104, 150)
WIDE = {'wide_254': (255, 76), 'wide_256': (254, 75), 'wide_258': (255, 75)}
POWER = {line[5:].split(',')[0]: int(line.split(',')[2]) for line in
         default_lines(sources()['data/moves/moves.asm'].split('Moves::', 1)[1]) if line.startswith('move ')}
assert len(POWER) == 255


def groups():
    for trainer in (False, True):
        side = 'trainer' if trainer else 'player'
        controls = [('double_retry', Trial('SCRATCH', trainer, 'double_retry', 252, variation=255))]
        for setup, move in (
                ('protect', 'SCRATCH'), ('immune', 'SCRATCH'), ('flinch', 'SCRATCH'), ('accuracy', 'STONE_EDGE'),
                ('flying', 'SCRATCH'), ('underground', 'SCRATCH'), ('soundproof', 'HYPER_VOICE'),
                ('armor_tail', 'QUICK_ATTACK'), ('armor', 'SCRATCH'), ('substitute', 'SCRATCH'),
                ('one', 'CRABHAMMER'), ('protect', 'CRABHAMMER'), ('two', 'SCRATCH'), ('resist', 'CRABHAMMER'),
                ('flying', 'GUST'), ('underground', 'EARTHQUAKE'), ('boost', 'ACROBATICS'), ('weak', 'DRAGON_PULSE'),
                ('zero_power', 'RETURN'), ('protect', 'REVERSAL'), ('protect_immune', 'SCRATCH')):
            for byte, roll in ((12, 0), (0, 255)):
                controls.append((f'{move}_{setup}_{byte}', Trial(move, trainer, setup, byte, variation=roll)))
        for setup in WIDE:
            for roll in (0, 15):
                controls.append((f'{setup}_{roll}', Trial('DRAGON_PULSE', trainer, setup, 12, variation=roll)))
        for move in FIXED:
            controls.append((move, Trial(move, trainer, 'fixed', 0, variation=255)))
        for hp in REVERSAL_HP:
            for byte in (0, 12):
                controls.append((f'REVERSAL_{hp}_{byte}', Trial('REVERSAL', trainer, f'hp_{hp}', byte, variation=0)))
        yield side + '_controls', controls
        yield side + '_strikes', [(f'{move}_{phase}_{roll}', Trial(move, trainer, 'multi', phase, variation=roll))
                                  for move in MULTI for phase in (0, 1) for roll in (0, 239, 240, 255)]
        for move in ('SCRATCH', 'DRAGON_PULSE'):
            for byte, label in ((12, 'normal'), (0, 'critical')):
                yield f'{side}_{move}_{label}', [(str(b), Trial(move, trainer, 'sweep', byte, variation=b))
                                                 for b in range(256)]


def parameters(t):
    # Set both raw offenses and both raw defenses at the turn boundary.
    if t.setup in WIDE:
        return *WIDE[t.setup], 'POISON', 'DRAGON', 150
    attack = 139 if t.setup == 'sweep' else 83
    if t.setup in ('one', 'two') or (t.move == 'CRABHAMMER' and t.setup == 'protect'):
        attack = 1
    actor_type = {'SCRATCH': 'NORMAL', 'DRAGON_PULSE': 'DRAGON'}[t.move] if t.setup == 'sweep' else 'POISON'
    target_type = {'immune': 'GHOST', 'protect_immune': 'GHOST', 'weak': 'DRAGON'}.get(t.setup, 'WATER')
    hp = int(t.setup[3:]) if t.setup.startswith('hp_') else 150
    return attack, 101, actor_type, target_type, hp


def target_hp(t):
    return 500 if t.setup in WIDE else 150


def inputs(t):
    if t.setup == 'double_retry':
        return [[255, 255, 2]]
    rows = []
    for i in range(MULTI.get(t.move, 1)):
        b = (t.variation + i * 7) & 255
        # The retry deliberately selects a different residue from the rejected byte.
        rows.append([b, 255 - b] if b >= 240 else [b])
    return rows


def expected(t):
    # Independent integer arithmetic for the controlled level-50 turns.
    # All stat stages are neutral. Damage is nonlethal, including through Substitute.
    attack, defense, _, foe_type, hp = parameters(t)
    blocked = t.setup in ('flinch', 'soundproof', 'armor_tail')
    immune = foe_type == 'GHOST'
    missed = blocked or immune or t.setup in ('protect', 'accuracy') or (
        t.setup in ('flying', 'underground') and t.move == 'SCRATCH')
    threshold = 3 if t.move in HIGH else 1
    critical = [] if blocked or t.setup == 'armor' or t.move in FIXED else [
        [threshold, seq, seq[-1] % 24 < threshold] for seq in t.inputs]
    damage, variation = [], []
    for n, seq in enumerate(inputs(t)):
        if blocked or immune:
            break
        if t.move in FIXED:
            damage.append(FIXED[t.move])
            break
        power = POWER[t.move]
        if t.move == 'REVERSAL':
            fraction = hp * 48 // 150
            power = next(p for limit, p in ((1, 200), (4, 150), (9, 100), (16, 80), (32, 40), (48, 20))
                         if fraction <= limit)
        value = 22 * power * attack
        if critical and critical[n][2]:
            value = value * 3 // 2
        value = value // defense // 50 + 2
        if t.setup == 'sweep':
            value = value * 3 // 2  # Same-type bonus.
        if t.move in ('CRABHAMMER', 'ICICLE_SPEAR'):
            value //= 2
        if foe_type == 'DRAGON' or t.move == 'ACROBATICS':
            value *= 2
        if t.setup == 'zero_power':
            value = 1
        if t.move != 'REVERSAL' and value >= 2:
            after = value * (85 + seq[-1] % 16) // 100
            variation.append([n + 1 if critical else 0, value, seq, after])
            value = after
        if not missed:
            damage.append(value * (2 if t.move in ('GUST', 'EARTHQUAKE') else 1))
    messages = 0 if missed or t.move == 'REVERSAL' else sum(event[2] for event in critical)
    sub = t.setup == 'substitute'
    return dict(critical=critical, variation=variation, damage=damage, messages=messages,
                counter=0 if t.trainer else messages, target=0 if sub else sum(damage),
                substitute=sum(damage) if sub else 0, pp=[10 if t.setup == 'flinch' else 9, 9])


def check(t, row):
    reference = expected(t)
    assert row == reference, (t, row, reference)


def pack(name, rows):
    # Keep the compact digest of every turn, plus readable rounding and retry boundaries.
    samples = {'0', '15', '16', '239', '240', '255', 'double_retry', 'SCRATCH_protect_0', 'SCRATCH_immune_0',
               'CRABHAMMER_one_0', 'RETURN_zero_power_0', 'wide_256_15', 'REVERSAL_1_0', 'DOUBLE_KICK_0_239', 'FURY_STRIKES_1_240'}
    return dict(turns=len(rows), sha256=digest(rows), samples={key: row for key, row in rows if key in samples})


def verify(report, rom_hash):
    release = json.loads(REFERENCE.read_text())
    if (release['source_commit'] != PIN or release['rom_sha256'] != ROM_DIGEST or release['symbols_sha256'] != SYM_DIGEST
            or report.get('source_commit') != PIN or report.get('production_rom_sha256') != rom_hash):
        raise ValueError('incorrect source or production ROM for damage variation')
    groups_by_name = dict(groups())
    results = release['groups']
    if len(groups_by_name) != 12 or set(results) != set(groups_by_name) or report.get('groups') != results:
        raise ValueError('incorrect damage rolls, strike order or HP results')
    for name, trials in groups_by_name.items():
        if results[name] != pack(name, [(key, expected(t)) for key, t in trials]):
            raise ValueError(f'incomplete damage comparison for {name}')
        if name.endswith('_controls'):
            if len(trials) != 78 or not FIXED.keys() <= {t.move for _, t in trials}:
                raise ValueError(f'incomplete damage controls for {name}')
        elif name.endswith('_strikes'):
            if len(trials) != 56 or {t.move for _, t in trials} != set(MULTI):
                raise ValueError(f'incomplete multi-hit attacks for {name}')
        elif [t.variation for _, t in trials] != list(range(256)):
            raise ValueError(f'incomplete damage byte sweep for {name}')
