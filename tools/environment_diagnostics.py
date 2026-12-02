"""Check Docker and the pinned container without firmware or device access."""
import json
import re
import subprocess

from volume_storage import IMAGE, IMAGE_PULL


def diagnose(image_id=None):
    if image_id is not None and (not isinstance(image_id, str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', image_id)):
        return {'status': 'image-id-invalid', 'message': 'Provide a full local sha256 image ID.'}
    selected = image_id or IMAGE
    source = 'pinned-default' if image_id is None or selected == IMAGE else 'explicit-unreviewed'
    def run(*args):
        return subprocess.run(['docker', *args], capture_output=True, text=True, timeout=15)

    try:
        server = run('version', '--format', '{{json .Server}}')
        if server.returncode:
            return {'status': 'docker-unavailable', 'message': 'Docker engine unavailable: ' + server.stderr.strip()}
        data = json.loads(server.stdout)
        engine = {'os': data['Os'], 'architecture': data['Arch']}
        inspected = run('image', 'inspect', selected, '--format', '{{json .}}')
        if inspected.returncode:
            return {'status': 'image-unavailable', 'engine': engine,
                    'message': ('Pinned image unavailable. Run: docker pull --platform linux/arm64 ' + IMAGE_PULL
                                if source == 'pinned-default' else 'Selected local image is unavailable; build it or select an available full image ID.')}
        data = json.loads(inspected.stdout)
        image = {'id': data['Id'], 'os': data['Os'], 'architecture': data['Architecture']}
        if image['id'] != selected or image['os'] != 'linux' or image['architecture'] not in ('arm64', 'amd64') or (source == 'pinned-default' and image['architecture'] != 'arm64'):
            return {'status': 'image-mismatch', 'engine': engine, 'image': image,
                    'message': 'Image identity or platform does not match the selected Linux image.'}
        platform = 'linux/' + image['architecture']
        probe = run('run', '--rm', '--network', 'none', '--platform', platform,
                    '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
                    '--entrypoint', '/bin/true', selected)
        if probe.returncode:
            return {'status': 'runtime-unavailable', 'engine': engine, 'image': image,
                    'message': 'Cannot run the selected container: ' + probe.stderr.strip()}
        renode = run('run', '--rm', '--network', 'none', '--platform', platform,
                     '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
                     '--entrypoint', '/opt/renode/renode', selected, '--version')
        version = renode.stdout.strip()
        if renode.returncode or not version.startswith('Renode v'):
            return {'status': 'renode-unavailable', 'engine': engine, 'image': image,
                    'message': 'Renode version check failed: ' + (renode.stderr.strip() or version or 'no version output')}
        return {'status': 'ready', 'engine': engine, 'image': image, 'image_source': source, 'runtime': 'passed',
                'renode_version': version.splitlines()[0],
                'message': 'Container and Renode version checks passed; firmware execution was not tested.'}
    except FileNotFoundError:
        return {'status': 'docker-unavailable', 'message': 'Docker CLI not found; install and start Docker.'}
    except subprocess.TimeoutExpired:
        return {'status': 'docker-timeout', 'message': 'Docker did not respond within 15 seconds.'}
    except (ValueError, KeyError, TypeError):
        return {'status': 'docker-response-invalid', 'message': 'Docker returned an unexpected response.'}
