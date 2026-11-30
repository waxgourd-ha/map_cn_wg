

from __future__ import annotations

import hashlib
import logging
import os
import shutil
import zipfile

_LOGGER = logging.getLogger(__name__)

def safe_extract(zip_path: str, dest: str) -> None:
    dest_root = os.path.realpath(dest)
    with zipfile.ZipFile(zip_path) as archive:
        for member in archive.infolist():
            target = os.path.realpath(os.path.join(dest_root, member.filename))
            if target != dest_root and not target.startswith(dest_root + os.sep):
                raise ValueError(f"archive member escapes destination: {member.filename}")
        archive.extractall(dest_root)

def copytree(src: str, dst: str) -> None:
    shutil.copytree(src, dst, dirs_exist_ok=True)

def remove_path(path: str) -> None:
    if os.path.isdir(path):
        shutil.rmtree(path, ignore_errors=True)
    elif os.path.isfile(path):
        try:
            os.remove(path)
        except OSError as err:
            _LOGGER.warning("Cannot remove %s: %s", path, err)

def format_url(template: str, version: str, filename: str) -> str:
    url = template.replace("{version}", version).rstrip("/")
    return url if url.endswith(".zip") else f"{url}/{filename}"

def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 64), b""):
            digest.update(chunk)
    return digest.hexdigest()

def read_version(manifest_path: str) -> str | None:
    import json

    try:
        with open(manifest_path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    version = data.get("version")
    return version if isinstance(version, str) else None

def newer_version(candidate: str | None, current: str | None) -> bool:
    if not candidate:
        return False
    if not current:
        return True
    from awesomeversion import AwesomeVersion, AwesomeVersionCompareException

    try:
        return AwesomeVersion(candidate) > AwesomeVersion(current)
    except (AwesomeVersionCompareException, ValueError):
        _LOGGER.debug("Cannot compare %s with %s", candidate, current)
        return candidate != current
