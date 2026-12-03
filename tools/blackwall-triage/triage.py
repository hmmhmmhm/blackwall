#!/usr/bin/env python3
"""Prepare a bounded, read-only BLACKWALL retention report."""
from __future__ import annotations

import argparse
import collections
import json
import os
from pathlib import Path
import re
import signal
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time

MARKER = 'blackwall-fast-triage-v1'
TEXT_EXTENSIONS = {'.py', '.cs', '.c', '.h', '.md', '.txt', '.json', '.yml', '.yaml', '.toml', '.ini', '.cfg', '.sh', '.js', '.mjs', '.html', '.css', '.repl', '.resc', '.dockerfile'}
TEXT_NAMES = {'README', 'NOTICE', 'LICENSE', 'COPYING', 'Dockerfile', 'Makefile', '.gitignore', '.gitattributes'}
SENSITIVE_NAMES = re.compile(r'(?i)(^|/)(\.env(?:\..*)?|.*\.(?:pem|key|p12|pfx|keystore)|.*(?:credential|secret|token).*)$')
SECRET_PATTERNS = {
    'private_key': re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----'),
    'credential_assignment': re.compile(rb'(?i)\b(?:api[_-]?key|access[_-]?token|secret[_-]?key|password)\b\s*[:=]\s*["\x27][^"\x27\r\n]{8,}["\x27]'),
    'personal_path': re.compile(rb'(?i)(?:/Users/[^/\s"\x27]+/|/home/[^/\s"\x27]+/|[A-Z]:\\Users\\[^\\\s]+\\)'),
}
CACHE_CATEGORIES = ('hold-document-identity', 'hold-bytecode-references', 'hold-new-bytecode-review')
MAX_TEXT_BYTES = 2 * 1024 * 1024
MAX_CANDIDATES = 10000
SCAN_BATCH_SIZE = 20
SCAN_BATCH_TIMEOUT = 2.0


def run_git(repo: Path, args: list[str], timeout: float) -> bytes:
    proc = subprocess.Popen(['git', '-C', str(repo), *args], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, start_new_session=True)
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate()
        raise TimeoutError('Git did not finish within its time limit') from None
    if proc.returncode:
        raise RuntimeError('Git failed with exit code ' + str(proc.returncode))
    return out


def git_changes(repo: Path, timeout: float) -> list[dict]:
    data = run_git(repo, ['status', '--porcelain=v1', '-z', '--untracked-files=all'], timeout)
    parts = data.split(b'\0')
    result = []
    i = 0
    while i < len(parts) and parts[i]:
        row = parts[i]
        if len(row) < 4 or row[2:3] != b' ':
            raise ValueError('Unexpected Git status record')
        status = row[:2].decode('ascii')
        path = os.fsdecode(row[3:])
        i += 1
        old_path = None
        if 'R' in status or 'C' in status:
            if i >= len(parts) or not parts[i]:
                raise ValueError('Incomplete Git rename record')
            old_path = os.fsdecode(parts[i])
            i += 1
        item = {'status': status, 'path': path}
        if old_path is not None:
            item['old_path'] = old_path
        result.append(item)
    return result


def untracked_changes(repo: Path, timeout: float) -> list[dict]:
    data = run_git(repo, ['ls-files', '--others', '--exclude-standard', '-z'], timeout)
    return [{'status': '??', 'path': os.fsdecode(path)} for path in data.split(b'\0') if path]


def inspect_change(repo: Path, item: dict) -> dict:
    path = item['path']
    parts = Path(path).parts
    result = dict(item)
    if not parts or Path(path).is_absolute() or '..' in parts or SENSITIVE_NAMES.search(path):
        return result | {'classification': 'hold', 'reason': 'sensitive or invalid path'}
    if item['status'] != '??' and ('D' in item['status'] or 'R' in item['status'] or 'C' in item['status']):
        return result | {'classification': 'hold', 'reason': 'deleted or moved tracked path needs review'}
    full = repo / path
    try:
        if not full.resolve(strict=True).is_relative_to(repo):
            return result | {'classification': 'hold', 'reason': 'path resolves outside repository'}
        info = full.lstat()
        if not stat.S_ISREG(info.st_mode):
            return result | {'classification': 'hold', 'reason': 'not a regular file'}
        if info.st_size > MAX_TEXT_BYTES:
            return result | {'classification': 'hold', 'reason': 'file exceeds scan limit', 'bytes': info.st_size}
        name = full.name
        if full.suffix.lower() not in TEXT_EXTENSIONS and name not in TEXT_NAMES:
            return result | {'classification': 'hold', 'reason': 'unrecognized or binary file type', 'bytes': info.st_size}
        with full.open('rb') as stream:
            data = stream.read(MAX_TEXT_BYTES + 1)
        after = full.lstat()
        if (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
            return result | {'classification': 'hold', 'reason': 'file changed during scan'}
        if b'\0' in data:
            return result | {'classification': 'hold', 'reason': 'binary content'}
        findings = [label for label, pattern in SECRET_PATTERNS.items() if pattern.search(data)]
        if findings:
            return result | {'classification': 'hold', 'reason': 'selected sensitive patterns', 'findings': findings}
        return result | {'classification': 'git_candidate', 'bytes': info.st_size}
    except OSError as exc:
        return result | {'classification': 'hold', 'reason': 'unreadable: ' + type(exc).__name__}


def scan_changes(repo: Path, changes: list[dict], deadline: float) -> tuple[list[dict], int]:
    results = []
    failed_batches = 0
    for offset in range(0, len(changes), SCAN_BATCH_SIZE):
        batch = changes[offset:offset + SCAN_BATCH_SIZE]
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return results, failed_batches + 1
        proc = subprocess.Popen([sys.executable, '-B', __file__, '--worker', str(repo)],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                start_new_session=True)
        try:
            out, _ = proc.communicate(json.dumps(batch).encode(), timeout=min(SCAN_BATCH_TIMEOUT, remaining))
            parsed = json.loads(out)
            if proc.returncode or not isinstance(parsed, list) or len(parsed) != len(batch):
                raise ValueError('Invalid worker response')
            results.extend(parsed)
        except (subprocess.TimeoutExpired, ValueError, json.JSONDecodeError):
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.communicate()
            failed_batches += 1
            results.extend(item | {'classification': 'hold', 'reason': 'scan batch timed out or failed'} for item in batch)
    return results, failed_batches


def ledger_summary(db: Path, deadline: float) -> tuple[list[dict], list[dict]]:
    conn = sqlite3.connect('file:' + str(db) + '?mode=ro', uri=True, timeout=2)
    conn.set_progress_handler(lambda: int(time.monotonic() >= deadline), 10000)
    try:
        categories = [{'category': row[0], 'count': row[1], 'bytes': row[2]} for row in conn.execute(
            'SELECT category, count(*), coalesce(sum(bytes),0) FROM entries GROUP BY category ORDER BY count(*) DESC')]
        placeholders = ','.join('?' for _ in CACHE_CATEGORIES)
        query = ('SELECT path, category, bytes FROM entries WHERE kind = ? AND category IN (' + placeholders +
                 ") AND path LIKE ? ORDER BY path LIMIT ?")
        caches = []
        for path, category, size in conn.execute(query, ('files', *CACHE_CATEGORIES, '%/__pycache__/%.pyc', MAX_CANDIDATES)):
            caches.append({'path': path, 'ledger_category': category, 'bytes': size,
                           'classification': 'delete_candidate_requires_revalidation'})
        return categories, caches
    finally:
        conn.close()


def write_report(path: Path, report: dict) -> None:
    path = path.absolute()
    if path.suffix.lower() != '.json':
        raise ValueError('Output must be a .json file')
    if path.exists() or path.is_symlink():
        if path.is_symlink() or not path.is_file():
            raise ValueError('Refusing to replace a non-regular report')
        with path.open(encoding='utf-8') as old:
            if json.load(old).get('generator') != MARKER:
                raise ValueError('Refusing to replace a file not created by this tool')
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.blackwall-triage-', dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--ledger', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seconds', type=int, default=120, choices=range(1, 181), metavar='1-180')
    parser.add_argument('--git-timeout', type=int, default=10, choices=range(1, 61), metavar='1-60')
    args = parser.parse_args()
    repo = args.repo.resolve(strict=True)
    ledger = args.ledger.resolve(strict=True)
    output = args.output.absolute()
    if output.resolve(strict=False).is_relative_to(repo) or output.resolve(strict=False) == ledger:
        parser.error('Output must be outside the repository and must not be the ledger')
    start = time.monotonic()
    deadline = start + args.seconds
    report = {'generator': MARKER, 'read_only': True, 'complete': True, 'warnings': [],
              'limits': {'seconds': args.seconds, 'git_timeout_seconds': args.git_timeout,
                         'max_text_bytes': MAX_TEXT_BYTES, 'max_cache_candidates': MAX_CANDIDATES},
              'ledger_categories': [], 'cache_candidates': [], 'git_changes': []}
    try:
        report['ledger_categories'], report['cache_candidates'] = ledger_summary(ledger, deadline)
        if len(report['cache_candidates']) == MAX_CANDIDATES:
            report['complete'] = False
            report['warnings'].append('Cache candidate limit reached; list may be incomplete')
    except (OSError, sqlite3.Error) as exc:
        report['complete'] = False
        report['warnings'].append('Ledger unavailable or timed out: ' + type(exc).__name__)
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        report['complete'] = False
        report['warnings'].append('Deadline reached before Git scan')
    else:
        try:
            changes = git_changes(repo, min(args.git_timeout, remaining))
            report['git_changes'], failed = scan_changes(repo, changes, deadline)
            if failed:
                report['complete'] = False
                report['warnings'].append('Git scan timed out or failed for ' + str(failed) + ' batch(es)')
        except (OSError, TimeoutError, RuntimeError, ValueError) as exc:
            report['complete'] = False
            report['warnings'].append('Git scan incomplete: ' + str(exc))
            remaining = deadline - time.monotonic()
            if remaining > 0:
                try:
                    changes = untracked_changes(repo, min(args.git_timeout, remaining))
                    report['warnings'].append('Fallback covers untracked files only; tracked and staged changes are not covered')
                    report['git_changes'], failed = scan_changes(repo, changes, deadline)
                    if failed:
                        report['warnings'].append('Fallback scan timed out or failed for ' + str(failed) + ' batch(es)')
                except (OSError, TimeoutError, RuntimeError, ValueError) as fallback_exc:
                    report['warnings'].append('Untracked fallback incomplete: ' + str(fallback_exc))
    report['elapsed_seconds'] = round(time.monotonic() - start, 3)
    report['limitations'] = [
        'No files are deleted, staged, committed, or pushed.',
        'Cache candidates come from the existing ledger and require current source, reference and metadata checks before deletion.',
        'Git candidates require review of redistribution rights and sensitive content; selected patterns cannot prove safety.',
        'Ignored/untracked files outside Git status and materials outside the ledger are not inventoried.',
        'Filesystem calls can block beyond the deadline; this tool does not guarantee a hard wall-clock limit.',
    ]
    write_report(output, report)
    counts = collections.Counter(x['classification'] for x in report['git_changes'])
    print(json.dumps({'complete': report['complete'], 'elapsed_seconds': report['elapsed_seconds'],
                      'git_changes': len(report['git_changes']), 'git_classifications': counts,
                      'cache_candidates': len(report['cache_candidates']), 'warnings': report['warnings']}, ensure_ascii=False))
    return 0 if report['complete'] else 2


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--worker':
        worker_repo = Path(sys.argv[2])
        print(json.dumps([inspect_change(worker_repo, item) for item in json.load(sys.stdin)]))
    else:
        raise SystemExit(main())
