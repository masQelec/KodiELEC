"""Offline checks for the KodiELEC managed remote-access policy."""
import configparser
import os
import stat
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SAMBA = ROOT / "packages/network/samba"
SSH = ROOT / "packages/network/openssh"
G = runpy.run_path(str(SAMBA / "scripts/samba-config"))
parse = G["parse_options"]
Mount = G["Mount"]
normalize_keys = runpy.run_path(str(SSH / "scripts/ssh-authorized-keys-permissions"))["normalize"]


class PolicyTests(unittest.TestCase):
    def test_ssh_fixed_key_only(self):
        config = dict(line.split(None, 1) for line in
                      (SSH / "config/sshd_config").read_text().splitlines()
                      if line and not line.startswith("#"))
        self.assertEqual(config["AuthenticationMethods"], "publickey")
        self.assertEqual(config["PasswordAuthentication"], "no")
        self.assertEqual(config["KbdInteractiveAuthentication"], "no")
        self.assertEqual(config["PermitRootLogin"], "prohibit-password")
        self.assertEqual(config["StrictModes"], "yes")
        self.assertNotIn("Include", config)
        unit = (SSH / "system.d/sshd.service").read_text()
        self.assertIn("ConditionPathExists=/storage/.cache/services/sshd.conf", unit)
        self.assertNotIn("ConditionKernelCommandLine", unit)
        self.assertNotIn("EnvironmentFile", unit)
        self.assertNotIn("SSH_ARGS", unit)
        self.assertIn("KillMode=control-group", unit)

    def test_legacy_key_permissions_preserve_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ssh = root / ".ssh"
            ssh.mkdir(mode=0o755)
            for name in ("authorized_keys", "authorized_keys2"):
                key = ssh / name
                key.write_bytes(b"synthetic authorized key\n")
                key.chmod(0o766)
            normalize_keys(root, os.getuid())
            self.assertEqual(stat.S_IMODE(ssh.stat().st_mode), 0o700)
            for name in ("authorized_keys", "authorized_keys2"):
                key = ssh / name
                self.assertEqual(stat.S_IMODE(key.stat().st_mode), 0o600)
                self.assertEqual(key.read_bytes(), b"synthetic authorized key\n")
            normalize_keys(root, os.getuid())

    def test_key_symlink_and_hardlink_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ssh = root / ".ssh"
            ssh.mkdir()
            target = root / "outside"
            target.write_bytes(b"unchanged")
            target.chmod(0o644)
            key = ssh / "authorized_keys"
            key.symlink_to(target)
            with self.assertRaises(OSError):
                normalize_keys(root, os.getuid())
            key.unlink()
            os.link(target, key)
            with self.assertRaises(ValueError):
                normalize_keys(root, os.getuid())
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o644)
            self.assertEqual(target.read_bytes(), b"unchanged")

    def test_unsafe_ssh_home_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            root.chmod(0o777)
            with self.assertRaises(ValueError):
                normalize_keys(root, os.getuid())

    def test_missing_ssh_keys_not_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            normalize_keys(root, os.getuid())
            self.assertFalse((root / ".ssh").exists())

    def test_samba_template(self):
        conf = configparser.ConfigParser(interpolation=None)
        conf.read(SAMBA / "config/smb.conf")
        self.assertEqual(set(conf.sections()), {"global", *G["PERSONAL"]})
        for name, path in G["PERSONAL"].items():
            self.assertEqual(conf[name]["path"], path)
        self.assertEqual(conf["global"]["guest account"], "masqshare")
        self.assertEqual(conf["global"]["force user"], "masqshare")
        self.assertEqual(conf["global"]["follow symlinks"], "no")
        self.assertEqual(conf["global"]["wide links"], "no")
        self.assertEqual(conf["global"]["usershare max shares"], "0")
        self.assertNotIn("include", conf["global"])

    def test_runtime_directory_policy(self):
        conf = configparser.ConfigParser(interpolation=None)
        conf.read(SAMBA / "config/smb.conf")
        for name in ("lock", "state", "cache"):
            self.assertEqual(conf["global"][name + " directory"], "/run/samba/" + name)

    def test_runtime_directories_created_and_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "samba"
            # Simulate the root ownership check without requiring root in CI.
            import types
            real_lstat = Path.lstat
            def owned(path):
                st = real_lstat(path)
                return types.SimpleNamespace(st_mode=st.st_mode, st_uid=0)
            with patch.object(Path, "lstat", owned):
                G["prepare_runtime_directories"](run)
                for name in ("lock", "state", "cache"):
                    self.assertTrue((run / name).is_dir())
                (run / "lock").rmdir()
                (run / "lock").symlink_to(run / "state", target_is_directory=True)
                with self.assertRaises((ValueError, OSError)):
                    G["prepare_runtime_directories"](run)

    def test_personal_share_write_policy(self):
        func = G["build_config"]
        expected = {"Music", "Recordings", "Downloads", "Pictures", "Screenshots"}
        with patch.dict(func.__globals__, {"TEMPLATE": SAMBA / "config/smb.conf"}):
            with patch.dict(func.__globals__, {"prepare_personal": lambda path, mounts, gid, writable=False: True}):
                conf = func(parse(""), [], 950)
        self.assertEqual(conf["global"]["read only"], "yes")
        actual = {name for name in G["PERSONAL"] if conf[name]["read only"] == "no"}
        self.assertEqual(actual, expected)

    def test_readonly_catalog_does_not_change_permissions(self):
        func = G["prepare_personal"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            path.chmod(0o755)
            from types import SimpleNamespace
            with patch("os.fstat", return_value=SimpleNamespace(st_uid=0, st_gid=0, st_mode=0o40755)):
                with patch("os.fchmod") as chmod, patch("os.fchown") as chown:
                    self.assertTrue(func(path, [], 950, writable=False))
                    chmod.assert_not_called()
                    chown.assert_not_called()

    def test_writable_directory_only_changes_top_level(self):
        func = G["prepare_personal"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            child = path / "private"
            child.write_bytes(b"fixture")
            child.chmod(0o600)
            from types import SimpleNamespace
            with patch("os.fstat", return_value=SimpleNamespace(st_uid=0, st_gid=0, st_mode=0o40755)):
                with patch("os.fchmod") as chmod, patch("os.fchown") as chown:
                    self.assertTrue(func(path, [], 950, writable=True))
                    chown.assert_called_once()
                    chmod.assert_called_once()
                    self.assertEqual(chmod.call_args.args[1], 0o2775)
            self.assertEqual(stat.S_IMODE(child.stat().st_mode), 0o600)

    def test_legacy_smb1_clamped(self):
        p = parse('SAMBA_MINPROTOCOL="SMB1"\nSAMBA_MAXPROTOCOL="SMB1"\n')
        self.assertEqual((p["SAMBA_MINPROTOCOL"], p["SAMBA_MAXPROTOCOL"]),
                         ("SMB2", "SMB3"))

    def test_literal_options(self):
        p = parse('SAMBA_SECURE="true"\nSAMBA_USERNAME="user"\n'
                  'SAMBA_PASSWORD="a=b$HOME;xyz"\nOTHER=$(false)\n')
        self.assertEqual(p["SAMBA_PASSWORD"], "a=b$HOME;xyz")
        self.assertNotIn("OTHER", p)
        self.assertEqual(p["SAMBA_AUTOSHARE"], "false")

    def test_invalid_security_fails_closed(self):
        for raw in ('SAMBA_SECURE="true";false', 'SAMBA_SECURE="bad"',
                    'SAMBA_SECURE="true"\nSAMBA_SECURE="false"',
                    'SAMBA_SECURE="true"\nSAMBA_USERNAME="root"'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse(raw)

    def test_symlink_and_nested_mount(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "media"
            path.mkdir()
            redirected = Path(tmp) / "link"
            redirected.symlink_to(path, target_is_directory=True)
            self.assertFalse(G["canonical_directory"](redirected))
            mounts = [Mount("/", path / "nested", "ext4", "/dev/sda1")]
            self.assertTrue(G["has_mount_at_or_below"](path, mounts))
            self.assertFalse(G["prepare_personal"](path, mounts, 950))

    def test_usb_excludes_internal_and_nested_mount(self):
        func = G["usb_shares"]
        usb = Path("/var/media/Media")
        good = Mount("/", usb, "ext4", "/dev/sda1")
        internal = Mount("/", Path("/storage"), "ext4", "/dev/sda2")
        nested = Mount("/", usb / "nested", "ext4", "/dev/sdb1")
        unsafe_name = Mount("/", Path("/var/media/x]"), "ext4", "/dev/sda1")
        bind = Mount("/private", usb, "ext4", "/dev/sda1")
        with patch.dict(func.__globals__, {
                "canonical_directory": lambda path: True,
                "usb_disk": lambda source: "disk" if source.startswith("/dev/sda") else None}):
            self.assertEqual(func([good]), {"USB - Media": str(usb)})
            self.assertEqual(func([good, internal]), {})
            self.assertEqual(func([good, nested]), {})
            self.assertEqual(func([unsafe_name]), {})
            self.assertEqual(func([bind]), {})

    def test_usb_not_exported_by_default(self):
        self.assertEqual(parse("")["SAMBA_AUTOSHARE"], "false")


if __name__ == "__main__":
    unittest.main()
