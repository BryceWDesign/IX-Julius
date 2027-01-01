"""Resolve the actual engine source trees shipped inside this distribution.

The included engines derive from the pinned commits, not recorded
predictions. Vincent documentation and diagnostic filenames are editorially normalized. Retain the original live coordinator and isolated worker protocol
so existing receipts and historical replay evidence remain valid.
"""
from contextlib import contextmanager
from hashlib import file_digest, sha256
from pathlib import Path
import json
from .core import require
from .live import SOURCES

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / 'vendor'
# Preserve the original source anchor used by existing cognitive receipts.
# The distribution manifest separately authenticates the edited publication tree.
MANIFEST_SHA256 = 'd7caa8f3cae30cfe77a64682c7ebed99d83c7e63177e6d93159200d90abd5e62'
DISTRIBUTION_MANIFEST_SHA256 = 'b938f5f95e99226c0765227e428722ac5cab29ae2e4650f9359a1f57f2c9b431'


def verify_tree(root, expected):
    require(root.is_dir() and not root.is_symlink(), 'bundled engine missing or unsafe')
    actual = {}
    for member in root.rglob('*'):
        require(not member.is_symlink(), 'bundled engine contains a symlink')
        if member.is_file():
            actual[member.relative_to(root).as_posix()] = member
    require(set(actual) == set(expected), 'bundled engine file inventory drift')
    for name, member in actual.items():
        with member.open('rb') as f:
            require(file_digest(f, 'sha256').hexdigest() == expected[name],
                    'bundled engine content drift: ' + name)


def verified_roots():
    """Check the complete pinned source snapshots before returning local roots."""
    require(VENDOR.is_dir() and not VENDOR.is_symlink(), 'unsafe vendor directory')
    manifest = VENDOR / 'SOURCES.json'
    require(not manifest.is_symlink(), 'unsafe source manifest')
    raw = manifest.read_bytes()
    require(sha256(raw).hexdigest() == DISTRIBUTION_MANIFEST_SHA256, 'bundled source manifest drift')
    records = json.loads(raw)
    require(set(records) == set(SOURCES), 'bundled source inventory')
    roots = {}
    for name, (folder, commit, digest) in SOURCES.items():
        record = records[name]
        require((record['folder'], record['commit'], record['archive_sha256']) ==
                (folder, commit, digest), 'pinned source identity')
        root = VENDOR / folder
        verify_tree(root, record['files'])
        roots[name] = root
    return roots


@contextmanager
def parents():
    """Use the included engines directly; no ZIP extraction or remote fetch."""
    yield verified_roots()


def infer(request):
    """Execute a real Julius batch without separately downloaded engines."""
    from run20 import process
    with parents() as roots:
        return process(request, roots)
