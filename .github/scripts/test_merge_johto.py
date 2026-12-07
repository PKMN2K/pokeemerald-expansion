#!/usr/bin/env python3
"""Check the Johto artifact contract without running the emulator."""
import json
from pathlib import Path
import tempfile
import unittest

from merge_johto import FILENAMES, REPORTS, merge


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.inputs = Path(tmp.name) / 'inputs'
        self.output = Path(tmp.name) / 'output'
        self.hashes = {'johto': 'a' * 64, 'native': 'b' * 64}
        self.jobs = {job: {'result': 'success'} for job in ('emerald-roms', *REPORTS)}
        self.files = {}
        for job, folders in REPORTS.items():
            for folder in folders:
                path = self.inputs / f'evidence-{job}' / folder / FILENAMES.get(folder, 'report.json')
                path.parent.mkdir(parents=True, exist_ok=True)
                if folder.endswith('-display'):
                    report = {'results': [{'profile': name, 'production_rom_sha256': digest}
                                          for name, digest in self.hashes.items()]}
                else:
                    profile = 'native' if folder == 'shift-native' else 'johto'
                    report = {'production_rom_sha256': self.hashes[profile]}
                path.write_text(json.dumps(report))
                self.files[folder] = path

    def collect(self):
        merge(self.inputs, self.output, self.jobs, self.hashes)

    def test_preserves_all_reports_and_screenshots(self):
        self.files['new-bark'].with_name('continue.png').write_bytes(b'image')
        self.collect()
        self.assertEqual((self.output / 'new-bark/continue.png').read_bytes(), b'image')
        for folder, path in self.files.items():
            self.assertTrue((self.output / folder / path.name).is_file())

    def test_requires_every_job_even_with_complete_reports(self):
        self.jobs['emerald-roms']['result'] = 'failure'
        self.jobs['johto-actions']['result'] = 'skipped'
        del self.jobs['johto-effects']
        with self.assertRaises(ValueError) as error:
            self.collect()
        for message in ('emerald-roms was failure', 'johto-actions was skipped', 'johto-effects was missing'):
            self.assertIn(message, str(error.exception))

    def test_missing_artifact(self):
        (self.inputs / 'evidence-johto-pivots').rename(self.inputs / 'unrelated')
        with self.assertRaisesRegex(ValueError, 'Missing artifact for johto-pivots'):
            self.collect()

    def test_report_must_come_from_its_assigned_job(self):
        self.files['multihit-counts'].parent.rename(self.inputs / 'evidence-johto-sleep/multihit-counts')
        with self.assertRaisesRegex(ValueError, 'johto-strikes/multihit-counts failed verification'):
            self.collect()
        self.assertTrue((self.output / 'validation.json').is_file())

    def test_rejects_wrong_rom(self):
        self.files['shift-native'].write_text(json.dumps({'production_rom_sha256': self.hashes['johto']}))
        with self.assertRaisesRegex(ValueError, 'wrong or missing native ROM'):
            self.collect()

    def test_requires_both_display_profiles(self):
        path = self.files['fixed-damage-display']
        report = json.loads(path.read_text())
        report['results'].pop()
        path.write_text(json.dumps(report))
        with self.assertRaisesRegex(ValueError, 'expected both original ROMs'):
            self.collect()

    def test_duplicate_cannot_overwrite_evidence(self):
        original = self.files['.'].read_bytes()
        (self.inputs / 'evidence-johto-actions/validation.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'Duplicate evidence path validation.json'):
            self.collect()
        self.assertEqual((self.output / 'validation.json').read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
