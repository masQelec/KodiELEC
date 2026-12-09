#!/usr/bin/python3
"""Run the recovery helper from the Cloud copy selected for Kodi."""

import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def select_addon(system, user):
    candidates = []
    for path in (system, user):
        metadata = path / "addon.xml"
        if not metadata.exists():
            continue
        if path.resolve() != path or metadata.is_symlink() or metadata.stat().st_size > 65536:
            raise ValueError("Unsafe Cloud addon path")
        addon = ET.fromstring(metadata.read_text(encoding="utf-8-sig"))
        version = addon.get("version", "")
        if addon.get("id") != "service.cloud.masqelec" or not re.fullmatch(r"[0-9]{1,6}(\.[0-9]{1,6}){2,3}", version):
            raise ValueError("Invalid Cloud addon metadata")
        parts = tuple(map(int, version.split(".")))
        candidates.append((parts + (0,) * (4 - len(parts)), path == user, path))
    return max(candidates)[2]


if __name__ == "__main__":
    helpers = {
        "tvheadend": "tvheadend_early_boot_run.py",
        "rclone": "rclone_two_mount_early_boot_run.py",
    }
    addon = select_addon(Path("/usr/share/kodi/addons/service.cloud.masqelec"),
                         Path("/storage/.kodi/addons/service.cloud.masqelec"))
    script = addon / "tools" / helpers[sys.argv[1]]
    if not script.is_file() or script.resolve() != script:
        raise ValueError("Unsafe Cloud recovery helper")
    os.execv(sys.executable, [sys.executable, str(script), "--recover"])
