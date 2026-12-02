"""Run the reviewed stock boot-to-screen scenario with explicit image files."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

from faceclaw_main import ROOT
from run_original_boot_screen import PROFILE, checked_asset, validate_profile


def run(main_image, boot_image, output):
    profile = json.loads(PROFILE.read_text())
    validate_profile(profile)
    assets = profile['assets']
    main = checked_asset(ROOT, assets['main'], main_image)
    boot = checked_asset(ROOT, assets['boot'], boot_image)
    output = Path(output).expanduser().resolve()
    if output.exists() or output.is_relative_to(ROOT):
        raise ValueError('Output must be a new directory outside the repository')
    paths = {name: (output / assets[name]['path']).resolve() for name in assets}
    if not all(p.is_relative_to(output) for p in paths.values()):
        raise ValueError('Reviewed asset path escapes output')
    if paths['sram'].parent != paths['main'].parent or paths['itcm'].parent != paths['main'].parent:
        raise ValueError('Reviewed memory assets must share the main image directory')
    output.mkdir(mode=0o700, parents=True)
    for p in paths.values():
        p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    shutil.copyfile(main, paths['main'])
    shutil.copyfile(boot, paths['boot'])
    for name in ('sram', 'itcm'):
        paths[name].write_bytes(b'\xa5' * assets[name]['bytes'])
    for name in paths:
        checked_asset(output, assets[name], paths[name])
    run_dir = output / 'run'
    cmd = [sys.executable, '-B', str(ROOT / 'tools/blackwall_report.py'), '--scenario', 'normal',
           '--workspace', str(output), '--output', str(run_dir), '--boot-image', str(paths['boot']),
           '--main-image', str(paths['main'])]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    (output / 'orchestrator.log').write_text(result.stdout + result.stderr)
    report = run_dir / 'report'
    if report.is_dir():
        shutil.copytree(report, output / 'dashboard')
    if result.returncode != 0:
        raise RuntimeError(f'Stock boot scenario failed ({result.returncode}); inspect {output / "orchestrator.log"}')
    if not (output / 'dashboard/index.html').is_file():
        raise RuntimeError('Stock boot scenario did not create its dashboard')
    return output / 'dashboard/index.html'
