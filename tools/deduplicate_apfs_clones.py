#!/usr/bin/env python3
"""Deduplicate verified files with independent APFS copy-on-write clones.

Scan writes a private plan; apply replaces only unchanged, SHA-256-equal files.
Paths and file contents stay available. Creation times can change. The plan and
journal include private paths and must not be committed to a public repository.
"""
import argparse
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import tempfile

LIBC = ctypes.CDLL(None, use_errno=True) if sys.platform == 'darwin' else None
if LIBC:
    LIBC.clonefile.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
    LIBC.clonefile.restype = ctypes.c_int
    LIBC.listxattr.argtypes = [ctypes.c_char_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
    LIBC.listxattr.restype = ctypes.c_ssize_t
    LIBC.acl_get_file.argtypes = [ctypes.c_char_p, ctypes.c_int]
    LIBC.acl_get_file.restype = ctypes.c_void_p
    LIBC.acl_free.argtypes = [ctypes.c_void_p]


def plain_metadata(path, info):
    if (not LIBC or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or info.st_uid != os.getuid() or getattr(info, 'st_flags', 0)):
        return False
    encoded = os.fsencode(path)
    if LIBC.listxattr(encoded, None, 0, 1) != 0:
        return False
    ctypes.set_errno(0)
    acl = LIBC.acl_get_file(encoded, 0x100)  # ACL_TYPE_EXTENDED on Darwin.
    if acl:
        LIBC.acl_free(acl)
        return False
    return ctypes.get_errno() == errno.ENOENT


def digest(path):
    checksum = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            checksum.update(chunk)
    return checksum.hexdigest()


def identity(info):
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]


def safe_path(root, relative):
    relative = Path(relative)
    if relative.is_absolute() or '..' in relative.parts or len(relative.parts) < 2:
        raise ValueError('Invalid relative path')
    path = root / relative
    if not path.parent.resolve().is_relative_to(root):
        raise ValueError('Parent escapes root')
    return path


def scan(root, plan, names):
    if not LIBC:
        raise RuntimeError('APFS clonefile requires macOS')
    root = Path(root).resolve(strict=True)
    groups = {}
    checked = 0
    for base, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = [name for name in dirs if name != '.git' and not (Path(base) / name).is_symlink()]
        for name in names.intersection(files):
            path = Path(base) / name
            try:
                before = path.lstat()
                if not plain_metadata(path, before):
                    continue
                value = digest(path)
                after = path.lstat()
                if identity(before) != identity(after):
                    continue
                checked += 1
                group = (name, value, before.st_size, before.st_gid)
                groups.setdefault(group, []).append({'path': str(path.relative_to(root)),
                                                     'identity': identity(before),
                                                     'allocated_bytes': before.st_blocks * 512})
                if checked % 250 == 0:
                    print(f'Checked {checked} files', file=sys.stderr, flush=True)
            except OSError:
                continue
    pairs = []
    for (name, value, size, gid), entries in groups.items():
        entries.sort(key=lambda entry: entry['path'])
        if len(entries) < 2:
            continue
        source = entries[0]
        for target in entries[1:]:
            pairs.append({'source': source, 'target': target, 'sha256': value, 'size': size})
    payload = {'schema': 1, 'root': str(root), 'pairs': pairs}
    fd = os.open(plan, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(payload, stream, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    return {'checked': checked, 'targets': len(pairs),
            'allocated_bytes_before': sum(x['target']['allocated_bytes'] for x in pairs)}


def apply(plan):
    if not LIBC:
        raise RuntimeError('APFS clonefile requires macOS')
    payload = json.loads(Path(plan).read_text())
    if payload.get('schema') != 1:
        raise ValueError('Unsupported plan')
    root = Path(payload['root']).resolve(strict=True)
    result = {'cloned': 0, 'skipped': 0, 'errors': 0, 'allocated_bytes_before': 0}
    journal = Path(str(plan) + '.journal.jsonl')
    with journal.open('a') as log:
        os.chmod(journal, 0o600)
        for pair in payload['pairs']:
            temporary = None
            try:
                source = safe_path(root, pair['source']['path'])
                target = safe_path(root, pair['target']['path'])
                src = source.lstat()
                dst = target.lstat()
                if (identity(src) != pair['source']['identity'] or identity(dst) != pair['target']['identity']
                        or not plain_metadata(source, src) or not plain_metadata(target, dst)
                        or src.st_gid != dst.st_gid or digest(source) != pair['sha256']
                        or digest(target) != pair['sha256']):
                    result['skipped'] += 1
                    continue
                fd, temporary = tempfile.mkstemp(prefix='.blackwall-clone-', dir=target.parent)
                os.close(fd)
                os.unlink(temporary)
                if LIBC.clonefile(os.fsencode(source), os.fsencode(temporary), 0) != 0:
                    raise OSError(ctypes.get_errno(), 'clonefile failed')
                if digest(temporary) != pair['sha256']:
                    raise ValueError('Clone content mismatch')
                os.chmod(temporary, stat.S_IMODE(dst.st_mode))
                os.utime(temporary, ns=(dst.st_atime_ns, dst.st_mtime_ns))
                if identity(source.lstat()) != pair['source']['identity'] or identity(target.lstat()) != pair['target']['identity']:
                    result['skipped'] += 1
                    continue
                os.replace(temporary, target)
                temporary = None
                result['cloned'] += 1
                result['allocated_bytes_before'] += pair['target']['allocated_bytes']
                log.write(json.dumps({'cloned': pair['target']['path'], 'sha256': pair['sha256']}) + '\n')
                log.flush()
                if result['cloned'] % 100 == 0:
                    print(f"Cloned {result['cloned']} files", file=sys.stderr, flush=True)
            except (OSError, ValueError, KeyError):
                result['errors'] += 1
            finally:
                if temporary:
                    try:
                        os.unlink(temporary)
                    except FileNotFoundError:
                        pass
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    check = commands.add_parser('scan', help='Write a private plan; change no files')
    check.add_argument('root')
    check.add_argument('plan')
    check.add_argument('--name', action='append', required=True, help='Exact basename to inspect')
    replace = commands.add_parser('apply', help='Apply a previously written plan')
    replace.add_argument('plan')
    args = parser.parse_args()
    result = scan(args.root, args.plan, set(args.name)) if args.command == 'scan' else apply(args.plan)
    print(json.dumps(result))
    return 1 if result.get('errors') else 0


if __name__ == '__main__':
    raise SystemExit(main())
