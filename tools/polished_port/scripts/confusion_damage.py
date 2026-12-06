"""Inputs and cartridge observations for confusion damage and the resulting HP write."""
import hashlib
import json
import struct
from typing import NamedTuple

from action_interrupt_cases import Trial, digest
from build_battle_core import confusion, confusion_inputs
from build_wild_gender import ROM_DIGEST, SYM_DIGEST
from build_pokemon_learnsets import ROOT

REFERENCE = ROOT / 'tools/polished_port/fixtures/battle_logic/confusion_damage.json'


class Profile(NamedTuple):
    level: int = 50
    attack: int = 255
    defense: int = 256
    attack_stage: int = 9
    defense_stage: int = 4
    hp: int = 300
    ability: str = 'HUGE_POWER'
    item: str = 'CHOICE_BAND'
    burn: bool = False
    endure: bool = False
    missing_hp: int = 0

    @property
    def max_hp(self):
        return self.hp + self.missing_hp


PROFILES = {
    'staged': Profile(),
    'odd_stats': Profile(37, 101, 73, 7, 8),
    'low_attack': Profile(1, 1, 1023, 0, 12),
    'halve_twice': Profile(100, 511, 512, 6, 6),
    'burn_and_guts': Profile(50, 101, 73, 8, 4, ability='GUTS', burn=True),
    'self_unaware': Profile(50, 101, 73, 8, 4, ability='UNAWARE'),
    'one_hp_left': Profile(50, 100, 100, 6, 6, 20),
    'exact_ko': Profile(50, 100, 100, 6, 6, 19),
    'sash': Profile(hp=1, item='FOCUS_SASH'),
    'band': Profile(hp=1, item='FOCUS_BAND'),
    'sturdy': Profile(hp=1, ability='STURDY', item='NONE'),
    'endure': Profile(hp=1, item='NONE', endure=True),
    'below_signed_limit': Profile(88, 253, 2, 9, 1, 300),
    'above_signed_limit': Profile(73, 151, 1, 9, 1, 200, missing_hp=100),
    'saturated': Profile(100, 65535, 1, 12, 0, 300),
}


def groups(moves):
    hit = Trial(confused=2, rolls=(84, 0, 0))
    yield 'moves', [(move, hit._replace(move=move)) for move in moves]
    yield 'self_hit_bytes', [(str(byte), hit._replace(rolls=(byte, 0, 0))) for byte in range(85)]
    yield 'controls', [
        (f"{name}_{setup}_{'trainer' if trainer else 'player'}_{'first' if first else 'second'}",
         hit._replace(damage_profile=name, setup=setup, trainer=trainer, first=first))
        for name in PROFILES for setup in ('ordinary', 'substitute')
        for trainer in (False, True) for first in (True, False)]


def vector_record(damages):
    checksum = hashlib.sha256()
    samples = {}
    for inputs, value in zip(confusion_inputs(), damages, strict=True):
        level, attack, defense, astage, dstage = inputs
        checksum.update(struct.pack('<BHHBBH', level, attack, defense, astage, dstage, value))
        if (level, attack, defense, astage, dstage) in (
                (1, 1, 1, 0, 12), (50, 255, 256, 9, 4), (100, 511, 512, 6, 6), (100, 65535, 1, 12, 0)):
            samples[','.join(map(str, inputs))] = value
    return dict(cases=len(damages), sha256=checksum.hexdigest(), samples=samples)


def expected_turn(trial, damage):
    profile = PROFILES[trial.damage_profile]
    return dict(damage=damage, hp_before=profile.hp, hp_after=max(0, profile.hp - damage),
                target_hp_lost=0, substitute_hp=30 if trial.setup == 'substitute' else 0,
                item=profile.item, pp=10, rolls=[trial.rolls[0]])


def pack(name, rows):
    keys = {'0', '84'} if name == 'self_hit_bytes' else {'SEISMIC_TOSS', 'SLEEP_TALK', 'STRUGGLE'}
    return dict(turns=len(rows), sha256=digest(rows), samples={
        k: v for k, v in rows if k in keys or k.endswith(('ordinary_player_first', 'substitute_trainer_second'))})


def verify(report, moves, rom_hash, pin):
    reference = json.loads(REFERENCE.read_text())
    if (reference['source_commit'] != pin or reference['rom_sha256'] != ROM_DIGEST or reference['symbols_sha256'] != SYM_DIGEST
            or report.get('source_commit') != pin or report.get('production_rom_sha256') != rom_hash):
        raise ValueError('incorrect confusion damage cartridge or production ROM')
    vector = vector_record([confusion(*inputs) for inputs in confusion_inputs()])
    matrices = {'player': vector, 'trainer': vector}
    if vector['cases'] != 8112 or reference['vectors'] != matrices or report.get('vectors') != matrices:
        raise ValueError('incorrect confusion damage matrix')
    trials = list(groups(moves))
    if [(name, len(rows)) for name, rows in trials] != [('moves', 255), ('self_hit_bytes', 85), ('controls', 120)]:
        raise ValueError('incomplete confusion damage turn catalog')
    measured = {}
    for name, rows in trials:
        expected = []
        for key, trial in rows:
            p = PROFILES[trial.damage_profile]
            damage = confusion(p.level, p.attack, p.defense, p.attack_stage, p.defense_stage)
            expected.append((key, expected_turn(trial, damage)))
        measured[name] = pack(name, expected)
    if reference['groups'] != measured or report.get('groups') != measured:
        raise ValueError('incorrect cartridge or GBA confusion damage or HP write')
