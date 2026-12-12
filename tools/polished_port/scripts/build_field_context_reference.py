#!/usr/bin/env python3
"""Record Johto landmark awards and Violet Outskirts badge levels on the pinned cartridge."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from build_experience_awards import pinned_cartridge
from build_new_bark import MAPS, ROOT, source_files
from build_pokemon_learnsets import PIN
from build_wild_gender import ROM_DIGEST

REFERENCE_SHA256 = '5c1d7fe0e66d5ef40237f7a3bb9b5b395e9ccdfa993e4194db039b1a1e9ea36d'
FIXTURE = ROOT/'tools/polished_port/fixtures/battle_logic/violet_field_contexts.json'


def reference():
    encoded = FIXTURE.read_bytes()
    if hashlib.sha256(encoded).hexdigest() != REFERENCE_SHA256:
        raise ValueError('Release field-context fixture checksum mismatch')
    return json.loads(encoded)


def field_maps(files):
    group = 0
    maps = {}
    for line in files['constants/map_constants.asm'].decode().splitlines():
        if re.match(r'^\s*newgroup\s*;', line):
            group += 1
            index = 0
        row = re.match(r'^\s*map_const (\w+),', line)
        if row:
            index += 1
            maps[row[1]] = (group, index)
    return {name: maps[name] for name in MAPS.values()}


def record(rom, symbols):
    files = source_files()
    maps = field_maps(files)
    grass = files['data/wild/johto_grass.asm'].decode().split(
        'def_grass_wildmons VIOLET_OUTSKIRTS\n')[1].split('end_grass_wildmons')[0]
    slots = re.findall(r'wildmon LEVEL_FROM_BADGES ([+-]) (\d+), (\w+)', grass)
    assert len(slots) == 21
    with pinned_cartridge(rom, symbols) as (emu, labels, put, value, call):
        bank, address = labels['GrassMonProbTable']
        limits = list(emu.memory[bank, address:address + 7])
        regs = emu.register_file
        origins = {}
        put('wPartyCount', 1)
        put('wCurPartyMon', 0)
        for name, (group, index) in maps.items():
            regs.B, regs.C = group, index
            call('GetWorldMapLocation')
            origins[name] = regs.A
        awards = {}
        for origin in sorted(set(origins.values())):
            put('wPartyMon1CaughtLocation', origin)
            row = []
            for group, index in maps.values():
                put('wPartyMon1Happiness', 90)
                put('wMapGroup', group)
                put('wMapNumber', index)
                call('LevelUpHappinessMod')
                row.append(value('wPartyMon1Happiness', 1))
            awards[origin] = row
        levels = []
        for badges in range(17):
            mask = (1 << badges) - 1
            put('wJohtoBadges', mask & 255)
            put('wKantoBadges', mask >> 8)
            call('SetBadgeBaseLevel')
            row = []
            for sign, n, _ in slots:
                regs.A = 178 + int(sign + n)
                call('AdjustLevelForBadges')
                row.append(regs.A)
            levels.append(row)
        put('wPartyCount', 1)
        put('wPartyMon1Happiness', 98)
        call('StepHappiness')
        walking = value('wPartyMon1Happiness', 1)
    return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, landmarks=origins, awards=awards,
                walking_from_98=walking, grass_limits=limits, species=[s for _, _, s in slots], levels=levels)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', nargs=2, type=Path, required=True, metavar=('ROM', 'SYMBOLS'))
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data = record(*args.reference)
    encoded = json.dumps(data, separators=(',', ':')) + '\n'
    if args.check:
        assert FIXTURE.read_text() == encoded, 'Violet field contexts differ from the cartridge'
    else:
        FIXTURE.write_text(encoded)
    print('PASS original landmark, walking and grass level routines', hashlib.sha256(encoded.encode()).hexdigest())


if __name__ == '__main__':
    main()
