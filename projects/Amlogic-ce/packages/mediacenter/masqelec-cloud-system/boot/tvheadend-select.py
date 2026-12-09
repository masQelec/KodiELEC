#!/usr/bin/python3
"""Select one Tvheadend installation after the systemd recovery unit."""
import hashlib
import json
import mmap
import os
import re
import stat
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ADDON = "service.tvheadend43"
FACTORY = Path("/usr/share/kodi/addons") / ADDON
USER = Path("/storage/.kodi/addons") / ADDON
JOURNAL = Path("/storage/.kodi/userdata/addon_data/service.cloud.masqelec/tvheadend-update/update.json")
LOADER = {
    (1, 40): "/usr/lib/ld-linux-armhf.so.3",
    (2, 183): "/usr/lib/ld-linux-aarch64.so.1",
}
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){2,3}")
REQUIRED = (
    "bin/tvheadend43.start", "bin/tv_grab_file", "settings-default.xml",
    "resources/settings.xml", "defaults/comskip/comskip.ini",
    "defaults/dvr/config/8d0f5b7ae354d956d7fe5db25f5d0d24",
    "defaults/epggrab/config", "defaults/timeshift/config", "defaults/config",
    "defaults/xmltv/config",
)
ELF_FILES = ("bin/tvheadend", "bin/comskip", "bin/capmt_ca.so")


def regular(path, executable=False):
    mode = path.lstat().st_mode
    if not stat.S_ISREG(mode) or path.resolve() != path or (executable and not mode & 0o111):
        raise ValueError("invalid package file")
    return path


def metadata(path):
    with regular(path).open("rb") as source:
        raw = source.read(256 * 1024 + 1)
    if len(raw) > 256 * 1024 or b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise ValueError("invalid addon XML")
    return ET.fromstring(raw)


def addon_version(value):
    if not VERSION.fullmatch(value):
        raise ValueError("invalid addon version")
    parts = tuple(map(int, value.split(".")))
    return parts + (0,) * (4 - len(parts))


def elf_abi(path):
    with regular(path).open("rb") as source:
        header = source.read(64)
    if len(header) < 52 or header[:4] != b"\x7fELF" or header[5:7] != b"\x01\x01":
        raise ValueError("invalid ELF")
    machine = int.from_bytes(header[18:20], "little")
    key = header[4], machine
    if key not in LOADER:
        raise ValueError("unsupported ELF")
    flags_at = 36 if machine == 40 else 48
    return key, int.from_bytes(header[flags_at:flags_at + 4], "little")


def check_dependencies(root, loader):
    # Use the firmware loader explicitly. --list resolves dependencies without
    # starting the addon's entry point. Ignore the caller's loader environment.
    for name in ("bin/tvheadend", "bin/capmt_ca.so"):
        subprocess.run(
            [loader, "--library-path", str(root / "lib.private"), "--list", str(root / name)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env={"PATH": "/usr/bin:/bin"}, check=True, timeout=5,
        )


def inspect(root, factory, check=check_dependencies):
    addon = metadata(root / "addon.xml")
    if addon.tag != "addon" or addon.get("id") != ADDON:
        raise ValueError("wrong addon")
    version = addon.get("version", "")
    number = addon_version(version)
    for name in REQUIRED:
        regular(root / name, executable=name == "bin/tv_grab_file")
    for name in ELF_FILES:
        regular(root / name, executable=name != "bin/capmt_ca.so")
        if elf_abi(root / name) != elf_abi(factory / name):
            raise ValueError("incompatible addon ABI")
    if root != factory:
        marker = f"{version} ~ LibreELEC Tvh-addon v{version}\0".encode("ascii")
        with (root / "bin/tvheadend").open("rb") as binary:
            with mmap.mmap(binary.fileno(), 0, access=mmap.ACCESS_READ) as image:
                if image.find(marker) == -1:
                    raise ValueError("addon and executable version mismatch")
        factory_imports = {element.get("addon"): element.get("version")
                           for element in metadata(factory / "addon.xml").findall("requires/import")}
        for element in addon.findall("requires/import"):
            if element.get("optional") == "true":
                continue
            available = factory_imports.get(element.get("addon"))
            if not available or addon_version(element.get("version", "")) > addon_version(available):
                raise ValueError("incompatible addon dependency")
        private = root / "lib.private"
        if os.path.lexists(private) and (not private.is_dir() or private.resolve() != private):
            raise ValueError("invalid private library directory")
        for library in private.glob("*.so*"):
            if elf_abi(library)[0] != elf_abi(root / "bin/tvheadend")[0]:
                raise ValueError("incompatible private library")
        check(root, LOADER[elf_abi(root / "bin/tvheadend")[0]])
    return number, version


def pending_identity(journal):
    if not os.path.lexists(journal):
        if os.path.lexists(journal.with_name("journal.json")):
            raise ValueError("orphan directory journal")
        return None
    private = journal.parent.lstat()
    info = regular(journal).lstat()
    if (private.st_uid != os.geteuid() or private.st_mode & 0o077
            or info.st_uid != os.geteuid() or info.st_mode & 0o077):
        raise ValueError("unsafe transaction journal")
    with journal.open("rb") as source:
        data = source.read(65537)
    if len(data) > 65536:
        raise ValueError("oversized transaction journal")
    record = json.loads(data)
    if record.get("schema") != 1:
        raise ValueError("unknown transaction schema")
    state = record.get("state")
    if state in ("COMMITTED", "ROLLED_BACK", "CANCELLED"):
        return None
    if state not in ("STARTING", "ROLLBACK_STARTING"):
        raise ValueError("transaction must recover before starting")
    identity = record["new" if state == "STARTING" else "old"]
    addon_version(identity["version"])
    if not re.fullmatch(r"[a-f0-9]{64}", identity["binary_sha256"]):
        raise ValueError("invalid transaction identity")
    return identity


def select(factory=FACTORY, user=USER, journal=JOURNAL, check=check_dependencies):
    desired = pending_identity(journal)
    factory_version = inspect(factory, factory, check)
    if desired is not None:
        for root in (factory, user):
            try:
                _, version = inspect(root, factory, check)
                if version == desired["version"]:
                    with (root / "bin/tvheadend").open("rb") as binary:
                        digest = hashlib.sha256()
                        for chunk in iter(lambda: binary.read(256 * 1024), b""):
                            digest.update(chunk)
                        if digest.hexdigest() == desired["binary_sha256"]:
                            return root
            except (OSError, ValueError, ET.ParseError, subprocess.SubprocessError):
                continue
        raise ValueError("transaction executable does not match")
    try:
        # Metadata only decides whether a candidate merits the other checks.
        if addon_version(metadata(user / "addon.xml").get("version", "")) > factory_version[0]:
            inspect(user, factory, check)
            return user
    except FileNotFoundError:
        pass
    except (OSError, ValueError, ET.ParseError, subprocess.SubprocessError):
        print("Tvheadend: instalación de usuario incompatible o incompleta.", file=sys.stderr)
    return factory


def main():
    try:
        root = select()
    except (OSError, ValueError, TypeError, KeyError, ET.ParseError) as error:
        print(f"Tvheadend: no se pudo seleccionar la instalación ({type(error).__name__}).", file=sys.stderr)
        return 1
    if sys.argv[1:] == ["--path"]:
        print(root)
        return 0
    if sys.argv[1:]:
        return 2
    print(f"Tvheadend: iniciando desde {root}.", flush=True)
    env = dict(os.environ, MASQELEC_TVH_ADDON_ROOT=str(root))
    if (root / "lib.private").is_dir():
        env["LD_LIBRARY_PATH"] = str(root / "lib.private")
    else:
        env.pop("LD_LIBRARY_PATH", None)
    os.execve("/usr/bin/bash", ["/usr/bin/bash", str(root / "bin/tvheadend43.start")], env)


if __name__ == "__main__":
    sys.exit(main())
