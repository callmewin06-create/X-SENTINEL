"""Reassemble the original saved pilot array; no model or experiment is run.

GitHub's per-file limit prevents distributing the original 190 MB array as one
Git blob. This utility restores its exact bytes from the distributed chunks.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import tempfile


DESTINATION = ('outputs/jstis_self_service_2026_11_26/independent_completion/'
               'pilot/EMBER2018/seed_17/selection_phi.npy')
EXPECTED_SHA256 = 'f019874e6e5c671cc2003ebeb65e45c23f064a87b1102905433368c203ee79fb'
EXPECTED_BYTES = 190480128
DEFAULT_MANIFEST = 'prerequisites/GATE_ARRAY_CHUNKS.json'
CHUNK_PREFIX = 'prerequisites/pilot_selection_phi/'
CHUNK_LIMIT = 64 * 1024 * 1024


def local_path(root, name):
    """Accept portable relative paths confined to the selected artifact root."""
    if not isinstance(name, str) or not name or '\\' in name:
        raise ValueError('Expected a nonempty portable relative path')
    pure = PurePosixPath(name)
    if pure.is_absolute() or PureWindowsPath(name).drive or '..' in pure.parts:
        raise ValueError('Artifact path must not escape its root')
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise ValueError('Artifact path resolves outside its root')
    return path


def file_hash(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def restore(root, manifest_name=DEFAULT_MANIFEST):
    root = root.resolve(strict=True)
    manifest_path = local_path(root, manifest_name)
    if not manifest_path.is_relative_to(root / 'prerequisites'):
        raise ValueError('Chunk manifest must be inside prerequisites/')
    manifest = json.loads(manifest_path.read_text(encoding='utf8'))
    if manifest.get('version') != 1 or len(manifest.get('artifacts', [])) != 1:
        raise ValueError('Unsupported pilot-array chunk manifest')
    artifact = manifest['artifacts'][0]
    if (artifact.get('destination') != DESTINATION or
            artifact.get('sha256') != EXPECTED_SHA256 or
            artifact.get('bytes') != EXPECTED_BYTES):
        raise ValueError('Manifest does not describe the original locked pilot array')
    destination = local_path(root, DESTINATION)
    parts = artifact.get('parts', [])
    if len(parts) != 3:
        raise ValueError('Expected three original pilot-array chunks')
    seen = set()
    validated = []
    for index, part in enumerate(parts):
        name = part.get('path')
        if not isinstance(name, str) or not name.startswith(CHUNK_PREFIX):
            raise ValueError('Chunk is outside the pilot-array prerequisite directory')
        path = local_path(root, name)
        if path in seen:
            raise ValueError('Duplicate chunk path')
        seen.add(path)
        size = part.get('bytes')
        expected_size = CHUNK_LIMIT if index < 2 else EXPECTED_BYTES - 2 * CHUNK_LIMIT
        if type(size) is not int or size != expected_size:
            raise ValueError('Unexpected original pilot-array chunk size')
        digest = part.get('sha256', '')
        if not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest):
            raise ValueError('Invalid chunk SHA256')
        validated.append((path, size, digest))
    if sum(size for _, size, _ in validated) != EXPECTED_BYTES:
        raise ValueError('Chunk total does not match original array size')
    if destination.exists():
        if not destination.is_file() or destination.stat().st_size != EXPECTED_BYTES or file_hash(destination) != EXPECTED_SHA256:
            raise FileExistsError('Refusing to overwrite an existing, different pilot array')
        return {'status': 'ALREADY_PRESENT', 'destination': DESTINATION,
                'sha256': EXPECTED_SHA256, 'bytes': EXPECTED_BYTES,
                'models_executed': False}
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='wb', prefix='.selection_phi.restore-',
                                         suffix='.tmp', dir=destination.parent,
                                         delete=False) as output:
            temporary = Path(output.name)
            whole = hashlib.sha256()
            total = 0
            for path, expected_size, expected_digest in validated:
                if not path.is_file() or path.stat().st_size != expected_size:
                    raise ValueError('Missing chunk or chunk size mismatch')
                chunk = hashlib.sha256()
                with path.open('rb') as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b''):
                        output.write(block)
                        whole.update(block)
                        chunk.update(block)
                        total += len(block)
                if chunk.hexdigest() != expected_digest:
                    raise ValueError('Chunk hash mismatch; original array was not restored')
            output.flush()
            os.fsync(output.fileno())
        if total != EXPECTED_BYTES or whole.hexdigest() != EXPECTED_SHA256:
            raise ValueError('Reassembled bytes do not match original pilot-array identity')
        # Windows rename refuses an existing destination. A hard link provides
        # the same no-overwrite publication guarantee on POSIX filesystems.
        if os.name == 'nt':
            os.rename(temporary, destination)
        else:
            os.link(temporary, destination)
            temporary.unlink()
        temporary = None
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
    return {'status': 'RESTORED', 'destination': DESTINATION,
            'sha256': EXPECTED_SHA256, 'bytes': EXPECTED_BYTES,
            'models_executed': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2],
                        help='five_seed artifact root')
    parser.add_argument('--manifest', default=DEFAULT_MANIFEST,
                        help='chunk manifest path relative to the artifact root')
    args = parser.parse_args()
    print(json.dumps(restore(args.root, args.manifest), indent=2))


if __name__ == '__main__':
    main()
