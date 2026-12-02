"""Remove verified reproducible generic capture inputs, preserving reports and originals."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

from faceclaw_main import ROOT
from generic_main_probe import inspect_boot, inspect_image, read_bounded_image


def check_references(capture):
    try:
        result = subprocess.run(['rg', '--files-with-matches', '--fixed-strings', '--hidden', '--no-ignore',
                                 '--glob', '*.md', '--glob', '*.json', '--glob', '*.jsonl', '--glob', '*.py',
                                 '--glob', '*.txt', '--glob', '*.tsv', '--glob', '*.yaml', '--glob', '*.yml',
                                 '--glob', '*.cs', '--glob', '*.resc', '--glob', '*.repl', '--glob', '*.sh',
                                 '--glob', '*.toml', '--glob', '*.js', '--glob', '*.ts', '--glob', '*.tsx',
                                 '--glob', '*.html', '--glob', '*.css', '--glob', '*.xml', '--glob', '*.csv',
                                 '--glob', 'blackwall', '--', capture.name,
                                 str(ROOT / 'README.md'), str(ROOT / 'AGENTS.md'), str(ROOT / 'ALIGNS.md'), str(ROOT / 'blackwall'),
                                 str(ROOT / 'docs'), str(ROOT / 'tools'), str(ROOT / 'models'), str(ROOT / 'tests'), str(ROOT / 'scenarios')],
                                capture_output=True, text=True, timeout=30)
    except (FileNotFoundError, subprocess.TimeoutExpired) as error:
        raise ValueError('Cannot complete the project reference check') from error
    if result.returncode == 0:
        raise ValueError('Capture is referenced by project files; preserve its inputs and inspect references')
    if result.returncode != 1:
        raise ValueError('Project reference check failed: ' + result.stderr.strip())


def clean(capture, main_image, boot_image=None, source_guard=None):
    capture = Path(capture).expanduser().resolve()
    main_image = Path(main_image).expanduser().resolve()
    boot_image = Path(boot_image).expanduser().resolve() if boot_image is not None else None
    if main_image.is_relative_to(capture) or (boot_image is not None and boot_image.is_relative_to(capture)):
        raise ValueError('Original input must be outside the capture directory')
    if source_guard is not None:
        source_guard()
    journal = capture / 'generated-input-cleanup.jsonl'
    if journal.exists():
        events = [json.loads(line) for line in journal.read_text().splitlines() if line.strip()]
        if events and events[-1].get('event') == 'finished':
            return events[-1]
        raise ValueError('A previous cleanup is incomplete; inspect the cleanup journal')
    report = json.loads((capture / 'report.json').read_text())
    process = json.loads((capture / 'renode.process.json').read_text())
    if (process.get('status') != 'removed' or Path(process.get('directory', '')).resolve() != capture
            or not (capture / 'dashboard/index.html').is_file()):
        raise ValueError('Capture process is not confirmed finished or dashboard is missing')
    check_references(capture)
    info = report['input']
    source = inspect_image(main_image, offset=info.get('offset', 0))
    if source['sha256'] != info['sha256'] or source['source_sha256'] != info['source_sha256']:
        raise ValueError('Original main image does not match the recorded source and payload')
    if boot_image is not None:
        original_boot = inspect_boot(boot_image)
        if original_boot['sha256'] != (info.get('boot') or {}).get('sha256'):
            raise ValueError('Original boot image does not match the recorded boot')
    specs = [('main.bin', info['sha256'], 0x3c0000),
             ('sram-fill.bin', None, 3670016), ('itcm-fill.bin', None, 262144)]
    if boot_image is not None:
        specs.append(('boot.bin', original_boot['sha256'], 0x28000))
    targets = []
    for name, expected, limit in specs:
        path = capture / name
        if not path.exists():
            continue
        if path.is_symlink():
            raise ValueError('Generated input must not be a symlink: ' + name)
        data = read_bounded_image(path, limit, 'Generated input exceeds expected size')
        digest = hashlib.sha256(data).hexdigest()
        if (expected is not None and digest != expected) or (expected is None and (len(data) != limit or data != b'\xa5' * limit)):
            raise ValueError('Generated input does not match the recorded or reproducible content: ' + name)
        targets.append({'name': name, 'sha256': digest, 'bytes': len(data), 'inode': path.stat().st_ino})
    before = shutil.disk_usage(capture).free
    with journal.open('x', encoding='utf-8') as file:
        def write(event):
            file.write(json.dumps(event, sort_keys=True) + '\n')
            file.flush()
            os.fsync(file.fileno())
        write({'event': 'planned', 'targets': targets, 'free_before': before})
        for item in targets:
            path = capture / item['name']
            if source_guard is not None:
                source_guard()
            if item['name'] == 'main.bin':
                current = inspect_image(main_image, offset=info.get('offset', 0))
                if current['sha256'] != info['sha256'] or current['source_sha256'] != info['source_sha256']:
                    raise ValueError('Original main image changed during cleanup')
            if item['name'] == 'boot.bin' and inspect_boot(boot_image)['sha256'] != info['boot']['sha256']:
                raise ValueError('Original boot image changed during cleanup')
            if path.is_symlink() or path.stat().st_ino != item['inode']:
                raise ValueError('Generated input changed during cleanup: ' + item['name'])
            data = read_bounded_image(path, item['bytes'], 'Generated input changed during cleanup')
            if hashlib.sha256(data).hexdigest() != item['sha256']:
                raise ValueError('Generated input changed during cleanup: ' + item['name'])
            path.unlink()
            write({'event': 'removed', 'name': item['name'], 'sha256': item['sha256'], 'bytes': item['bytes']})
        result = {'event': 'finished', 'removed_files': len(targets), 'free_before': before,
                  'free_after': shutil.disk_usage(capture).free,
                  'boot_copy_retained': (capture / 'boot.bin').exists()}
        write(result)
    return result
