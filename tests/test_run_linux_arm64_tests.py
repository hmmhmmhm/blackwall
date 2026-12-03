import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT/'tools/run_linux_arm64_tests.sh'
MOUNT_CHECK = ROOT/'tools/check_linux_test_mounts.sh'


class LinuxRunnerPreflightTests(unittest.TestCase):
    def run_invalid(self, wheels, scratch, *, fake_stat=None):
        env = os.environ.copy()
        if fake_stat is not None:
            bin_dir = fake_stat.parent
            env['PATH'] = str(bin_dir)+os.pathsep+env.get('PATH', '')
        return subprocess.run([str(RUNNER), str(wheels), str(scratch)], env=env,
                              text=True, capture_output=True, timeout=10)

    def make_mounts(self, root):
        workspace = root/'workspace';(workspace/'tools').mkdir(parents=True)
        (workspace/'tools/setup_simulator.py').write_text('# pinned workspace marker\n')
        (workspace/'tests').mkdir()
        wheels = root/'wheels';wheels.mkdir()
        scratch = root/'scratch';scratch.mkdir(mode=0o700)
        return workspace, wheels, scratch

    def run_mount_check(self, workspace, wheels, scratch):
        return subprocess.run(['/bin/sh', str(MOUNT_CHECK), str(workspace), str(wheels),
                               str(scratch), '.probe'], text=True, capture_output=True, timeout=10)

    def test_container_mount_check_accepts_readable_inputs_and_creates_private_probe(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace, wheels, scratch = self.make_mounts(Path(temporary))
            (wheels/'pinned.whl').write_bytes(b'wheel')
            result = self.run_mount_check(workspace, wheels, scratch)
            self.assertEqual(result.returncode, 0, result.stderr)
            probe = scratch/'.probe'
            self.assertTrue(probe.is_dir())
            self.assertEqual(probe.stat().st_mode & 0o777, 0o700)

    def test_container_mount_check_rejects_unreadable_wheel(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace, wheels, scratch = self.make_mounts(Path(temporary))
            wheel = wheels/'pinned.whl';wheel.write_bytes(b'wheel');wheel.chmod(0)
            result = self.run_mount_check(workspace, wheels, scratch)
            self.assertEqual(result.returncode, 2)
            self.assertIn('not readable by the container UID:GID', result.stderr)
            self.assertFalse((scratch/'.probe').exists())

    def test_container_mount_check_rejects_nonregular_wheel(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace, wheels, scratch = self.make_mounts(Path(temporary))
            (wheels/'not-a-wheel.whl').mkdir()
            result = self.run_mount_check(workspace, wheels, scratch)
            self.assertEqual(result.returncode, 2)
            self.assertIn('non-regular .whl path', result.stderr)
            self.assertFalse((scratch/'.probe').exists())

    def test_container_mount_check_rejects_inaccessible_workspace(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace, wheels, scratch = self.make_mounts(Path(temporary))
            (wheels/'pinned.whl').write_bytes(b'wheel')
            marker = workspace/'tools/setup_simulator.py';marker.chmod(0)
            result = self.run_mount_check(workspace, wheels, scratch)
            self.assertEqual(result.returncode, 2)
            self.assertIn('Workspace is not readable', result.stderr)
            self.assertFalse((scratch/'.probe').exists())

    def test_non_private_scratch_mode_is_rejected_before_docker(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            wheels = root/'wheels';wheels.mkdir()
            scratch = root/'scratch';scratch.mkdir(mode=0o700)
            scratch.chmod(0o755)
            result = self.run_invalid(wheels, scratch)
            self.assertEqual(result.returncode, 2)
            self.assertIn('owned by the current UID:GID with mode 0700', result.stderr)

    def test_wrong_scratch_owner_is_rejected_before_docker(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            wheels = root/'wheels';wheels.mkdir()
            scratch = root/'scratch';scratch.mkdir(mode=0o700)
            fakebin = root/'bin';fakebin.mkdir()
            fake_stat = fakebin/'stat'
            fake_stat.write_text('#!/bin/sh\ncase "$2" in %u) echo 424242 ;; %g) echo 20 ;; *) echo 700 ;; esac\n')
            fake_stat.chmod(0o755)
            result = self.run_invalid(wheels, scratch, fake_stat=fake_stat)
            self.assertEqual(result.returncode, 2)
            self.assertIn('owned by the current UID:GID with mode 0700', result.stderr)

    def test_wrong_scratch_group_is_rejected_before_docker(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            wheels = root/'wheels';wheels.mkdir()
            scratch = root/'scratch';scratch.mkdir(mode=0o700)
            fakebin = root/'bin';fakebin.mkdir()
            fake_stat = fakebin/'stat'
            fake_stat.write_text(f'#!/bin/sh\ncase "$2" in %u) echo {os.getuid()} ;; %g) echo 424242 ;; *) echo 700 ;; esac\n')
            fake_stat.chmod(0o755)
            result = self.run_invalid(wheels, scratch, fake_stat=fake_stat)
            self.assertEqual(result.returncode, 2)
            self.assertIn('owned by the current UID:GID with mode 0700', result.stderr)

    def test_unreadable_wheel_is_rejected_before_docker(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            wheels = root/'wheels';wheels.mkdir()
            wheel = wheels/'pinned.whl';wheel.write_bytes(b'wheel')
            wheel.chmod(0o000)
            scratch = root/'scratch';scratch.mkdir(mode=0o700)
            result = self.run_invalid(wheels, scratch)
            self.assertEqual(result.returncode, 2)
            self.assertIn('readable regular file for the current user', result.stderr)

    def test_rootless_daemon_is_rejected_before_container_start(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            wheels = root/'wheels';wheels.mkdir()
            scratch = root/'scratch';scratch.mkdir(mode=0o700)
            fakebin = root/'bin';fakebin.mkdir()
            marker = root/'container-started'
            fake_docker = fakebin/'docker'
            fake_docker.write_text(f'''#!/bin/sh
if [ "$1" = info ]; then echo '["name=rootless"]'; exit 0; fi
touch '{marker}'
exit 91
''')
            fake_docker.chmod(0o755)
            result = self.run_invalid(wheels, scratch, fake_stat=fake_docker)
            self.assertEqual(result.returncode, 1)
            self.assertIn('Rootless Docker and user-namespace remapping are unsupported', result.stderr)
            self.assertFalse(marker.exists())

    def test_mounting_repository_ancestor_as_wheels_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            scratch = Path(temporary)/'scratch';scratch.mkdir(mode=0o700)
            result = self.run_invalid(ROOT.parent, scratch)
            self.assertEqual(result.returncode, 2)
            self.assertRegex(result.stderr, 'must not contain the (repository|host home)')

    def test_mounting_host_home_as_wheels_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            scratch = Path(temporary)/'scratch';scratch.mkdir(mode=0o700)
            result = self.run_invalid(Path.home(), scratch)
            self.assertEqual(result.returncode, 2)
            self.assertIn('must not contain the host home', result.stderr)

    def test_comma_in_mount_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            wheels = root/'wheel,bundle';wheels.mkdir()
            scratch = root/'scratch';scratch.mkdir(mode=0o700)
            result = self.run_invalid(wheels, scratch)
            self.assertEqual(result.returncode, 2)
            self.assertIn('cannot contain commas', result.stderr)


if __name__ == '__main__':
    unittest.main()
