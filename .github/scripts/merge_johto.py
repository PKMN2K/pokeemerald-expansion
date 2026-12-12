#!/usr/bin/env python3
"""Reassemble the Johto artifact only from this run's required emulator jobs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil


# One primary report per invocation, including both Shift profiles and both
# map scripts. Suite 3 consumes a subset and checks the game-specific results.
REPORTS = {
    'johto-campaign': (
        '. new-bark mon-pictures trainer-roster tower-parties factory-rentals factory-points battle-systems experience-awards violet-shrine '
        'link-conversion battle-art conversion-selection shift-source shift-native capture-storage escape-storage '
        'friendship-storage rocks moves-machines fixed-damage-display retaliation-display self-move-accuracy-display '
        'typeless-moves-display metronome-pool flash tm70 source-tms protect-rolls anticipation-entries'
    ).split(),
    'johto-trainers': (
        'suite3-contexts accuracy-rolls trainer-entry-packs trainer-hazard-packs trainer-trace-packs trainer-skill-swap-packs '
        'trainer-delayed-trace trainer-late-skill-swap-packs trainer-called-skill-swap-packs'
    ).split(),
    'johto-pivots': ['trainer-hit-pivots', 'trainer-item-pivots', 'magnitude-rolls', 'forewarn-rolls', 'ground-accuracy'],
    'johto-sleep': ['short-sleep-talk', 'three-move-sleep-talk', 'four-move-sleep-talk',
                    'action-interrupts', 'sleep-duration', 'sleep-presentation', 'survival-rolls', 'substitute-attacks'],
    'johto-actions': ['freeze-turns', 'attraction-paralysis', 'flinch-recharge', 'rampage', 'binding-rolls', 'direct-attacks'],
    'johto-confusion': ['confusion-turns', 'confusion-damage', 'confusion-duration', 'critical-rolls', 'screen-attacks'],
    'johto-effects': ['secondary-chance', 'hit-abilities', 'recovery-rolls', 'stat-rolls',
                      'electric-absorption', 'water-absorption', 'fire-grass-absorption'],
    'johto-strikes': ['post-hit-flinch', 'multihit-counts', 'damage-rolls', 'ground-matchups', 'bulletproof', 'soundproof'],
}
FILENAMES = {
    '.': 'validation.json', 'new-bark': 'validation.json', 'moves-machines': 'moves-machines.json',
    'shift-source': 'shift-switch-validation.json', 'shift-native': 'shift-switch-validation.json',
}


def verify_report(root, folder, hashes):
    path = root / folder / FILENAMES.get(folder, 'report.json')
    data = json.loads(path.read_text())
    if folder.endswith('-display'):
        rows = data['results']
        if len(rows) != 2 or {row['profile']: row['production_rom_sha256'] for row in rows} != hashes:
            raise ValueError('expected both original ROMs in display results')
    else:
        profile = 'native' if folder == 'shift-native' else 'johto'
        digest = data.get('production_rom_sha256', data.get('production_sha256', data.get('rom_sha256')))
        if digest != hashes[profile]:
            raise ValueError(f'wrong or missing {profile} ROM checksum')


def merge(inputs, output, jobs, hashes):
    required = {'emerald-roms', *REPORTS}
    errors = []
    for job in sorted(required | jobs.keys()):
        result = jobs.get(job, {}).get('result', 'missing')
        if result != 'success':
            errors.append(f'{job} was {result}')

    # Preserve partial evidence for failure diagnostics. Never let one
    # runner overwrite another runner's files or satisfy its missing checks.
    output.mkdir(parents=True, exist_ok=True)
    for job, folders in REPORTS.items():
        root = inputs / f'evidence-{job}'
        if not root.is_dir():
            errors.append(f'Missing artifact for {job}')
            continue
        for folder in folders:
            try:
                verify_report(root, folder, hashes)
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
                errors.append(f'{job}/{folder} failed verification: {exc}')
        for source in root.iterdir():
            dest = output / source.name
            if dest.exists():
                errors.append(f'Duplicate evidence path {source.name} from {job}')
                continue
            shutil.move(source, dest)
    if errors:
        raise ValueError('\n'.join(errors))
    print(f'Verified {sum(map(len, REPORTS.values()))} emulator reports from {len(REPORTS)} jobs.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    roms = {'johto': 'pokeemerald-johto-demo.gba', 'native': 'pokeemerald.gba'}
    merge(args.inputs, args.output, json.loads(os.environ['JOHTO_JOBS']),
          {key: hashlib.sha256(Path(name).read_bytes()).hexdigest() for key, name in roms.items()})
