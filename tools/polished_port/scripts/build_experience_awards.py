#!/usr/bin/env python3
"""Record the pinned cartridge's scaled EXP base for every mapped Johto species/form."""
import argparse
import hashlib
import io
import json
import re
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

from build_pokemon_base_data import MANIFEST, ROOT
from build_pokemon_forms import form_constants
from build_pokemon_learnsets import PIN, sources
from build_wild_gender import ROM_DIGEST, SYM_DIGEST

FIXTURE = ROOT / 'tools/polished_port/fixtures/battle_logic/scaled_experience.json'
EXPERIENCE_DIGEST = 'e0849d091d164b43a5c43a34421120ac332c230c972a1f28e7a4b5c179e57e6b'
HEADER = ROOT / 'src/data/polished_scaled_experience.h'


def identities():
    rows = json.loads(MANIFEST.read_text())['records']
    constants = sources()['constants/pokemon_constants.asm']
    forms = form_constants(constants)
    forms.update({k: int(v) for k, v in re.findall(r'DEF (\w+_FORM) EQU (\d+)', constants)})
    species = {r['source_species']: r['source_table_index'] for r in rows if r['source_form'] == 'PLAIN_FORM'}
    for row in rows:
        index = species[row['source_species']]
        yield row['target_species'], index & 255, forms[row['source_form']] | ((index >> 8) << 5)


class Award(NamedTuple):
    species: str
    mode: int              # Original, scaled, or disabled.
    defeated: int
    recipient: int
    sent: int              # Party masks before removing fainted recipients.
    shares: int
    fainted: int
    trainer: bool
    traded: bool
    traded_as_ot: bool
    lucky: bool


def award_cases():
    for index, (species, _, _) in enumerate(identities()):
        for mode in (0, 1):
            yield Award(species, mode, 1 + index % 100, 1 + (17 * index) % 99,
                        3, 6, 0, index % 2 == 1, index % 3 == 0, False, index % 5 == 0)
    # Include every living overlap configuration for the selected first slot,
    # empty groups, reserves, fainted shares and the source level boundaries.
    groups = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (3, 5, 0), (3, 2, 0),
              (6, 3, 0), (6, 6, 0), (63, 63, 0), (63, 63, 62), (1, 1, 1)]
    for species in ('SPECIES_CHANSEY', 'SPECIES_BLISSEY', 'SPECIES_HAPPINY', 'SPECIES_RATTATA_ALOLA'):
        for mode in (0, 1, 2):
            for enemy, own in ((1, 99), (7, 7), (37, 50), (100, 1), (100, 100)):
                for sent, shares, fainted in groups:
                    for traded_as_ot in (False, True):
                        yield Award(species, mode, enemy, own, sent, shares, fainted, True, True,
                                    traded_as_ot, not (shares & 1))
    for mode in (0, 1, 2):
        yield from elm_awards(mode)


def elm_awards(mode):
    # Team 1 at one badge. The recorded first slot holds Exp. Share and the
    # other living participant is the active battler.
    for species, level in (('HOOTHOOT', 11), ('JIGGLYPUFF', 12), ('CYNDAQUIL', 13),
                           ('CHIKORITA', 13), ('TOTODILE', 13)):
        yield Award('SPECIES_' + species, mode, level, 50, 2, 1, 0, True, False, False, False)


class Effort(NamedTuple):
    species: str
    mode: int              # Source EV_OPTMASK: 0 No, 1 All, 2 510.
    item: str              # Held by the active battler. The reserve holds Exp. Share.
    pokerus: int
    before: tuple


def effort_cases():
    items = ('NONE', 'MACHO_BRACE', 'POWER_WEIGHT', 'POWER_BRACER', 'POWER_BELT',
             'POWER_ANKLET', 'POWER_LENS', 'POWER_BAND')
    near_cap = ((0, 0, 0, 0, 0, 0), (250, 250, 2, 2, 2, 2),
                (252, 251, 3, 2, 1, 1), (84, 84, 84, 84, 84, 84),
                (253, 250, 1, 1, 1, 1), (255, 255, 0, 0, 0, 0))
    for mode in range(3):
        for index, (species, _, _) in enumerate(identities()):
            yield Effort(species, mode, items[index % len(items)], (0, 0x22, 0x20)[index % 3],
                         near_cap[index % len(near_cap)])
        for item in items:
            for infection in (0, 0x22, 0x20):
                for before in near_cap + (((251,) * 6,) if mode != 2 else ()):
                    yield Effort('SPECIES_VENUSAUR', mode, item, infection, before)


def normalization_cases():
    spreads = (
        (0, 0, 0, 0, 0, 0), (252, 251, 3, 2, 1, 1), (252, 252, 3, 2, 1, 1),
        (252, 252, 4, 4, 0, 0), (0, 252, 252, 0, 4, 8), (255, 255, 2, 2, 2, 2),
        (252, 252, 252, 252, 252, 252))
    for mode in range(3):
        for hp in (0, 1, 100):
            for values in spreads:
                yield mode, hp, values


def record_normalization(rom_path, sym_path):
    ids = {name: (lo, form) for name, lo, form in identities()}
    results = []
    with pinned_cartridge(rom_path, sym_path) as (emu, labels, put, value, call):
        mem, regs = emu.memory, emu.register_file
        lo, form = ids['SPECIES_BULBASAUR']
        evs = labels['wPartyMon1EVs'][1]
        stats = labels['wPartyMon1MaxHP'][1]
        health = labels['wPartyMon1HP'][1]
        put('wPartyCount', 1)
        put('wPartyMon1Species', lo)
        put('wPartyMon1Form', form)
        put('wPartyMon1Level', 100)
        for mode, hp, before in normalization_cases():
            put('wInitialOptions2', mode)
            put('wCurSpecies', lo)
            put('wCurForm', form)
            put('wCurPartyLevel', 100)
            call('GetBaseData')
            mem[evs:evs + 6] = list(before)
            regs.HL = evs - 1
            regs.D, regs.E = divmod(stats, 256)
            regs.B = 1
            call('CalcPkmnStats')
            mem[health:health + 2] = [0, hp]
            call('FixPlayerEVsAndStats')
            results.append([*mem[evs:evs + 6], value('wPartyMon1HP', 2)])
    return results


def record_effort(rom_path, sym_path):
    from record_trainer_replacements import source_tables
    ids = {name: (lo, form) for name, lo, form in identities()}
    items = source_tables()[-1]
    results = []
    with pinned_cartridge(rom_path, sym_path) as (emu, labels, put, value, call):
        mem, registers = emu.memory, emu.register_file
        base = labels['wPartyMon1Species'][1]
        evs = labels['wPartyMon1EVs'][1]
        stats = labels['wPartyMon1MaxHP'][1]
        put('wPartyCount', 1)
        put('wBattleMode', 2)
        put('wOTPartyCount', 1)
        put('wPartyMon1Item', items['EXP_SHARE'])
        put('wCurPartyLevel', 100)

        def calculate(values):
            put('wCurSpecies', ids['SPECIES_BULBASAUR'][0])
            put('wCurForm', ids['SPECIES_BULBASAUR'][1])
            call('GetBaseData')
            mem[evs:evs + 6] = list(values)
            registers.HL = evs - 1
            registers.D, registers.E = divmod(stats, 256)
            registers.B = 1
            call('CalcPkmnStats')
            return [int.from_bytes(mem[i:i + 2], 'big') for i in range(stats, stats + 12, 2)]

        baseline = calculate((0,) * 6)
        bonuses = {}
        for case in effort_cases():
            put('wInitialOptions2', case.mode)
            put('wOTPartyMon1Species', ids[case.species][0])
            put('wOTPartyMon1Form', ids[case.species][1])
            put('wBattleMonItem', items[case.item])
            put('wPartyMon1PokerusStatus', case.pokerus)
            mem[evs:evs + 6] = list(case.before)
            registers.B, registers.C = divmod(base, 256)
            call('GiveBattleEVs')
            after = tuple(mem[evs:evs + 6])
            key = (case.mode, after)
            if key not in bonuses:
                bonuses[key] = [v - b for v, b in zip(calculate(after), baseline, strict=True)]
            results.append(list(after) + bonuses[key])
    return results


@contextmanager
def pinned_cartridge(rom_path, sym_path):
    from pyboy import PyBoy
    rom, symbols = rom_path.read_bytes(), sym_path.read_bytes()
    if hashlib.sha256(rom).hexdigest() != ROM_DIGEST or hashlib.sha256(symbols).hexdigest() != SYM_DIGEST:
        raise ValueError('Expected the pinned v3.2.3 default ROM and symbols.')
    labels = {name: (int(bank, 16), int(address, 16)) for bank, address, name in
              re.findall(r'^([0-9a-f]+):([0-9a-f]+) (\S+)$', symbols.decode(), re.M | re.I)}
    emu = PyBoy(io.BytesIO(rom), window='null', sound_emulated=False)
    mem = emu.memory

    def put(label, value):
        mem[labels[label][1]] = value

    def call(routine, stop=None):
        bank, address = labels[routine]
        # Fixed-bank GetBaseData also makes far calls and must restore a valid bank.
        bank = bank or 1
        mem[0x2000] = bank
        put('hROMBank', bank)
        mem[0xc0f0:0xc0f2] = [0x80, 0xc0]
        emu.register_file.SP = 0xc0f0
        emu.register_file.PC = address
        for _ in range(30):
            emu.tick(1, False)
            if stop is None:
                if emu.register_file.PC == 0xc080 and emu.register_file.SP == 0xc0f2:
                    return
            elif emu.register_file.PC == stop:
                return
        raise RuntimeError(f'Cartridge failed to return from {routine}')

    def value(label, length):
        start = labels[label][1]
        return int.from_bytes(mem[start:start + length], 'big')

    try:
        emu.set_emulation_speed(0)
        mem[0xff50] = 1
        mem[0xffff] = 0
        mem[0xff70] = 1
        mem[0xc000:0xe000] = bytes(0x2000)
        mem[0xc080:0xc082] = [0x18, 0xfe]
        yield emu, labels, put, value, call
    finally:
        emu.stop(save=False)


def record(rom_path, sym_path):
    from record_trainer_replacements import source_tables
    yields = {}
    outcomes = []
    growth_groups = {}
    growth_curves = []
    ids = {name: (low, form) for name, low, form in identities()}
    old_base = {r['target_species']: r['base_exp'] for r in json.loads(MANIFEST.read_text())['records']}
    items = source_tables()[-1]
    with pinned_cartridge(rom_path, sym_path) as (emu, labels, put, value, call):
        mem = emu.memory
        put('wBattleMode', 2)
        put('wOTPartyCount', 1)
        put('wCurOTMon', 0)
        for name, low, form in identities():
            put('wCurSpecies', low)
            put('wCurForm', form)
            put('wOTPartyMon1Species', low)
            put('wOTPartyMon1Form', form)
            call('GetBaseData')
            growth_groups[name] = value('wBaseGrowthRate', 1)
            call('GetNewBaseExp')
            address = labels['hMultiplicand'][1]
            yields[name] = int.from_bytes(mem[address:address + 3], 'big')
        assert set(growth_groups.values()) == set(range(4))
        for growth in range(4):
            put('wBaseGrowthRate', growth)
            curve = []
            for level in range(1, 101):
                emu.register_file.D = level
                call('CalcExpAtLevel')
                curve.append(value('hProduct', 4) & 0xffffff)
            growth_curves.append(curve)
        # Stop before the EXP textbox or the skip to the next recipient.
        # Both stops occur after GiveBattleEVs on eligible level-100/no-EXP slots.
        routine = 'GiveExperiencePointsAfterCatch'
        bank, entry = labels[routine]
        _, granted = labels['GiveExperiencePoints.exp_ok']
        _, skipped = labels['GiveExperiencePoints.next_mon']
        for address in (granted, skipped):
            mem[bank, address:address + 2] = [0x18, 0xfe]
        for case in award_cases():
            low, form = ids[case.species]
            put('wCurOTMon', 0)
            put('wPartyCount', 6)
            put('wBattleMode', 2 if case.trainer else 1)
            put('wInitialOptions', (int(case.traded_as_ot) << 4) | (int(case.mode == 1) << 6))
            put('wInitialOptions2', 2 | (int(case.mode == 2) << 2))
            put('wEnemyMonBaseExp', old_base[case.species])
            put('wEnemyMonLevel', case.defeated)
            put('wOTPartyMon1Species', low)
            put('wOTPartyMon1Form', form)
            put('wPartyParticipants', case.sent)
            put('wPartyMon1Level', case.recipient)
            put('wPartyMon1ID', int(case.traded))
            for i in range(6):
                hp = labels[f'wPartyMon{i + 1}HP'][1]
                mem[hp:hp + 2] = [0, int(not (case.fainted & (1 << i)))]
                item = items['EXP_SHARE'] if case.shares & (1 << i) else 0
                put(f'wPartyMon{i + 1}Item', items['LUCKY_EGG'] if i == 0 and case.lucky else item)
            addr = labels['wPartyMon1HPEV'][1]
            mem[addr:addr + 6] = bytes(6)
            put('wBattleMonItem', mem[labels['wPartyMon1Item'][1]])
            mem[0x2000] = bank
            put('hROMBank', bank)
            emu.register_file.PC, emu.register_file.SP = entry, 0xc0f0
            for _ in range(30):
                emu.tick(1, False)
                if emu.register_file.PC in (granted, skipped):
                    break
            else:
                raise RuntimeError(f'No experience decision for {case}')
            amount = value('hQuotient', 3) if emu.register_file.PC == granted else 0
            boost = mem[labels['wStringBuffer2'][1] + 3] if amount else 0
            # Experience is 24-bit, the six EV awards fit in two bits each.
            evs = sum(mem[addr + i] << (2 * i) for i in range(6))
            outcomes.append([amount, boost, evs])
    return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST, yields=yields,
                awards=outcomes, growth_groups=growth_groups, growth_curves=growth_curves,
                effort=record_effort(rom_path, sym_path), normalization=record_normalization(rom_path, sym_path))


def render(data):
    names = [name for name, _, _ in identities()]
    if (data['source_commit'], data['rom_sha256'], data['symbols_sha256']) != (PIN, ROM_DIGEST, SYM_DIGEST):
        raise ValueError('Invalid experience fixture provenance')
    if len(data['awards']) != 1997 or len(data['effort']) != 1653 or hashlib.sha256(FIXTURE.read_bytes()).hexdigest() != EXPERIENCE_DIGEST:
        raise ValueError('Incorrect pinned experience outcomes')
    if len(data['normalization']) != 63:
        raise ValueError('Incomplete imported party EV and HP outcomes')
    if len(names) != 391 or set(names) != set(data['yields']):
        raise ValueError('Incomplete experience species/forms')
    lines = ['/* Generated by build_experience_awards.py from GetNewBaseExp in the v3.2.3 release. */',
             'static const u16 sPolishedScaledBaseExp[NUM_SPECIES] = {']
    for name in names:
        value = data['yields'][name]
        if not 0 < value < 65536:
            raise ValueError((name, value))
        lines.append(f'    [{name}] = {value},')
    return '\n'.join(lines + ['};', ''])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', nargs=2, type=Path, metavar=('ROM', 'SYMBOLS'))
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.reference:
        data = record(*args.reference)
        recorded = json.dumps(data, separators=(',', ':')) + '\n'
        if args.check:
            assert recorded == FIXTURE.read_text(), 'The original cartridge disagrees with the fixture'
        else:
            FIXTURE.write_text(recorded)
    content = render(json.loads(FIXTURE.read_text()))
    if args.check:
        assert content == HEADER.read_text(), f'Regenerate {HEADER}'
    else:
        HEADER.write_text(content)


if __name__ == '__main__':
    main()
