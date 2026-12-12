#!/usr/bin/env python3
"""Record trainer prizes and whiteout debits from the default v3.2.3 cartridge."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

from build_experience_awards import PIN, ROOT, ROM_DIGEST, SYM_DIGEST, pinned_cartridge
from build_trainer_roster import roster

FIXTURE = ROOT / 'tools/polished_port/fixtures/battle_logic/battle_settlements.json'
SETTLEMENT_DIGEST = '845c719bf1f10a5b034f3d7f7bea031e347dc7d5590b467b06655674efbeb4ca'
BATCH = 128
CAP = 9_999_999
# Each badge level and trainer rotate through prize doubling, saving and both account caps.
# The four fields are the opening wallet, Mom's balance, Amulet Coin and saving choice.
ACCOUNTS = ((0, 0, 0, 0), (1000, 750, 1, 1), (CAP - 1, CAP - 1, 1, 1),
            (CAP, CAP, 0, 1), (CAP - 1, 0, 0, 1), (10, CAP, 1, 1),
            (500, CAP - 1, 0, 0), (0, 0, 1, 0))
# Level of the lead, level of the second (Egg) slot, wallet before the loss.
def losses():
    for badges in range(17):
        for first, egg in ((1, 0), (7, 100), (91, 5), (100, 100)):
            fee = (8, 16, 24, 36, 48, 64, 80, 100, 120)[min(8, badges)] * max(first, egg)
            for wallet in (0, 1, fee - 1, fee, CAP):
                yield badges, first, egg, wallet


def teams():
    classes, records = roster()
    class_ids = {name: i for i, name in enumerate(classes, 1)}
    return [(r['key'], class_ids[r['cls']], r['mons'][-1]['level']) for r in records if r['mons']]


def chunks(receipts):
    return [hashlib.sha256(receipts[i:i + 16 * BATCH]).hexdigest()
            for i in range(0, len(receipts), 16 * BATCH)]


def record_boss_classes(rom_path, sym_path):
    results = []
    classes, _ = roster()
    with pinned_cartridge(rom_path, sym_path) as (emu, labels, put, value, call):
        for class_id in range(1, len(classes) + 1):
            put('wOtherTrainerClass', class_id)
            call('IsBossTrainer')
            results.append(int(bool(emu.register_file.F & 0x10)))
    return results


def record_trainer_effort(rom_path, sym_path):
    classes, trainers = roster()
    class_ids = {cls: i for i, cls in enumerate(classes, 1)}
    digests = []
    with pinned_cartridge(rom_path, sym_path) as (emu, labels, put, value, call):
        put('wBattleMode', 2)
        for mode in (0, 1):
            put('wInitialOptions2', mode)
            rows = bytearray()
            for trainer in trainers:
                # Inver selects six of seven with a separate map special.
                if trainer['cls'] == 'INVER' or not trainer['mons']:
                    continue
                put('wOtherTrainerClass', class_ids[trainer['cls']])
                put('wOtherTrainerID', trainer['ordinal'])
                call('ReadTrainerParty')
                count = value('wOTPartyCount', 1)
                assert count == len(trainer['mons']), trainer['key']
                for slot in range(count):
                    start = labels[f'wOTPartyMon{slot + 1}EVs'][1]
                    rows.extend(emu.memory[start:start + 6])
            assert len(rows) == 6 * 2652
            digests.append(hashlib.sha256(rows).hexdigest())
    return digests


def record(rom_path, sym_path):
    trainers = teams()
    receipts = bytearray()
    with pinned_cartridge(rom_path, sym_path) as (emu, labels, put, value, call):
        mem = emu.memory
        def store(label, amount, size=3):
            pos = labels[label][1]
            mem[pos:pos + size] = amount.to_bytes(size, 'big')

        bank, stop = labels['StdBattleTextbox']
        mem[bank, stop:stop + 2] = [0x18, 0xfe]
        got = labels['GotMoneyForWinningText'][1]
        sent = labels['SentSomeToMomText'][1]
        put('wMonStatusFlags', 1)
        for badges in range(17):
            store('wBadges', (1 << badges) - 1, 2)
            call('SetBadgeBaseLevel')
            last_class = None
            for team, (_, cls, raw_level) in enumerate(trainers):
                if cls != last_class:
                    put('wTrainerClass', cls)
                    call('GetTrainerAttributes')
                    last_class = cls
                emu.register_file.A = raw_level
                call('AdjustLevelForBadges')
                put('wCurPartyLevel', emu.register_file.A)
                call('ComputeTrainerReward')
                wallet, mom, coin, saving = ACCOUNTS[(badges * len(trainers) + team) % len(ACCOUNTS)]
                store('wMoney', wallet)
                store('wMomsMoney', mom)
                put('wAmuletCoin', coin)
                put('wMomSavingMoney', saving)
                call('WinTrainerBattle.skip_heal', stop)
                message = emu.register_file.HL
                if message not in (got, sent):
                    raise ValueError(('unexpected trainer prize message', team, badges, hex(message)))
                receipts.extend(struct.pack('<4I', value('wBattleReward', 3), value('wMoney', 3),
                                            value('wMomsMoney', 3), int(message == sent)))
        for badges, first, egg, wallet in losses():
            store('wBadges', (1 << badges) - 1, 2)
            store('wMoney', wallet)
            put('wPartyCount', 1 + int(egg > 0))
            put('wPartyMon1Level', first)
            put('wPartyMon2Level', egg)
            call('LoseMoney')
            left = value('wMoney', 3)
            assert value('hScriptVar', 1) == int(wallet != 0)
            if wallet:
                assert value('hMoneyTemp', 3) == wallet - left
            receipts.extend(struct.pack('<4I', wallet - left, left, 0, 0))
    return receipts


def metadata():
    return dict(source_commit=PIN, rom_sha256=ROM_DIGEST, symbols_sha256=SYM_DIGEST,
                trainer_teams=len(teams()), badge_counts=17, trainer_prizes=len(teams()) * 17,
                whiteouts=sum(1 for _ in losses()), receipts_per_chunk=BATCH)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', nargs=2, type=Path, metavar=('ROM', 'SYMBOLS'))
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data = metadata()
    if args.reference:
        data['sha256'] = chunks(record(*args.reference))
        data['boss_classes'] = record_boss_classes(*args.reference)
        data['trainer_effort_sha256'] = record_trainer_effort(*args.reference)
        text = json.dumps(data, indent=2) + '\n'
        if args.check:
            assert text == FIXTURE.read_text(), 'Original cartridge settlements drifted'
        else:
            FIXTURE.write_text(text)
    else:
        assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() == SETTLEMENT_DIGEST
        saved = json.loads(FIXTURE.read_text())
        assert all(saved[k] == v for k, v in data.items())
        assert len(saved['sha256']) == (data['trainer_prizes'] + data['whiteouts'] + BATCH - 1) // BATCH


if __name__ == '__main__':
    main()
