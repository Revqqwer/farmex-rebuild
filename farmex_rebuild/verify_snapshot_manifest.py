"""Read-only verifier for the repository's published evidence manifest."""
import argparse
import hashlib
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from json_documents import load_unique_json


MANIFEST_NAME = 'SNAPSHOT_MANIFEST.json'
ROOT_EXCEPTIONS = {MANIFEST_NAME, 'README.md', '.gitignore', '.gitattributes'}


@dataclass(frozen=True)
class SnapshotAudit:
    listed: int
    verified: int
    errors: tuple

    @property
    def complete(self):
        return not self.errors and self.listed == self.verified


def audit_snapshot(root, *, tracked_paths=None):
    root = Path(root).resolve()
    try:
        manifest = load_unique_json((root / MANIFEST_NAME).read_text(encoding='utf-8'),
                                    'Snapshot manifest')
    except (OSError, ValueError) as error:
        return SnapshotAudit(0, 0, (str(error),))
    if (not isinstance(manifest, dict) or set(manifest) != {'description', 'files'}
            or type(manifest['description']) is not str or type(manifest['files']) is not list
            or not manifest['files']):
        return SnapshotAudit(0, 0, ('Invalid snapshot manifest structure',))

    entries = manifest['files']
    errors = []
    seen = set()
    listed_paths = set()
    verified = 0
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict) or set(entry) != {'path', 'size', 'sha256'}:
            errors.append(f'Entry {index}: invalid fields')
            continue
        path, size, expected = entry['path'], entry['size'], entry['sha256']
        if type(path) is not str or not path or any(c in path for c in ('\\', ':', '\0')):
            errors.append(f'Entry {index}: invalid relative path')
            continue
        relative = PurePosixPath(path)
        if relative.is_absolute() or '..' in relative.parts or relative.as_posix() != path:
            errors.append(f'{path}: path must be canonical and relative')
            continue
        key = path.casefold()
        if key in seen:
            errors.append(f'{path}: duplicate or case-colliding path')
            continue
        seen.add(key)
        listed_paths.add(path)
        if type(size) is not int or size < 0 or type(expected) is not str or not re.fullmatch('[0-9a-f]{64}', expected):
            errors.append(f'{path}: invalid size or SHA-256')
            continue
        try:
            target = (root / relative).resolve()
        except (OSError, RuntimeError) as error:
            errors.append(f'{path}: {error}')
            continue
        if not target.is_relative_to(root):
            errors.append(f'{path}: resolved path escapes the snapshot')
            continue
        digest = hashlib.sha256()
        actual_size = 0
        try:
            with target.open('rb') as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    actual_size += len(chunk)
                    digest.update(chunk)
        except OSError as error:
            errors.append(f'{path}: {error}')
            continue
        if actual_size != size or digest.hexdigest() != expected:
            errors.append(f'{path}: size or SHA-256 mismatch')
            continue
        verified += 1

    if tracked_paths is not None:
        tracked = set(tracked_paths)
        for path in sorted(listed_paths - tracked):
            errors.append(f'{path}: manifest member is not tracked by Git')
        for path in sorted(tracked - listed_paths - ROOT_EXCEPTIONS):
            errors.append(f'{path}: tracked file is missing from the manifest')
    return SnapshotAudit(len(entries), verified, tuple(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--check-git', action='store_true', help='Also compare the allowlist with Git-tracked paths')
    args = parser.parse_args()
    tracked = None
    if args.check_git:
        try:
            raw = subprocess.check_output(['git', '-C', str(args.root), 'ls-files', '-z'])
            tracked = [path for path in raw.decode('utf-8').split('\0') if path]
        except (OSError, subprocess.CalledProcessError, UnicodeError) as error:
            parser.exit(1, f'Git inventory unavailable: {error}\n')
    result = audit_snapshot(args.root, tracked_paths=tracked)
    print(f'{result.verified}/{result.listed} manifest entries verified')
    for error in result.errors:
        print(error)
    return 0 if result.complete else 1


if __name__ == '__main__':
    raise SystemExit(main())
