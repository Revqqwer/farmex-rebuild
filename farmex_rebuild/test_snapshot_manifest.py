import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from verify_snapshot_manifest import audit_snapshot, MANIFEST_NAME


class SnapshotManifestTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def entry(self, path, data):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return {'path': path, 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}

    def manifest(self, entries):
        (self.root / MANIFEST_NAME).write_text(
            json.dumps({'description': 'fixture', 'files': entries}), encoding='utf-8')

    def test_valid_snapshot_and_tracked_allowlist(self):
        entry = self.entry('analysis/evidence.txt', b'owned evidence')
        self.manifest([entry])
        result = audit_snapshot(self.root, tracked_paths={entry['path'], MANIFEST_NAME, 'README.md'})
        self.assertTrue(result.complete)
        self.assertEqual((result.listed, result.verified), (1, 1))

    def test_changed_and_missing_files_are_reported(self):
        changed = self.entry('changed.txt', b'one')
        missing = self.entry('missing.txt', b'two')
        (self.root / changed['path']).write_bytes(b'ONE')
        (self.root / missing['path']).unlink()
        self.manifest([changed, missing])
        result = audit_snapshot(self.root)
        self.assertFalse(result.complete)
        self.assertEqual(result.verified, 0)
        self.assertEqual(len(result.errors), 2)

    def test_duplicate_paths_and_escape_are_rejected(self):
        entry = self.entry('Evidence.txt', b'one')
        self.manifest([entry, dict(entry, path='evidence.txt'), dict(entry, path='../outside.txt')])
        result = audit_snapshot(self.root)
        self.assertFalse(result.complete)
        self.assertEqual(result.verified, 1)
        self.assertTrue(any('case-colliding' in error for error in result.errors))
        self.assertTrue(any('canonical and relative' in error for error in result.errors))

    def test_tracked_inventory_mismatches_are_reported(self):
        entry = self.entry('evidence.txt', b'one')
        self.manifest([entry])
        result = audit_snapshot(self.root, tracked_paths={'other.txt'})
        self.assertFalse(result.complete)
        self.assertEqual(result.verified, 1)
        self.assertTrue(any('not tracked' in error for error in result.errors))
        self.assertTrue(any('missing from the manifest' in error for error in result.errors))

    def test_invalid_digest_size_and_duplicate_json_are_rejected(self):
        entry = self.entry('evidence.txt', b'one')
        self.manifest([dict(entry, size=True), dict(entry, path='other.txt', sha256='invalid')])
        self.assertEqual(audit_snapshot(self.root).verified, 0)
        (self.root / MANIFEST_NAME).write_text(
            '{"description":"first","description":"second","files":[]}', encoding='utf-8')
        self.assertFalse(audit_snapshot(self.root).complete)


if __name__ == '__main__':
    unittest.main()
