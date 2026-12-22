"""Where the app keeps its files.

Built app: ``%LOCALAPPDATA%\\<local name>``, so the .exe works on its own from any
folder and every new version finds the same settings. Not Program Files: Windows
only lets administrators write there, so saving would need a prompt or fail.
Running from source: the project folder.
"""
import hashlib
import os
from pathlib import Path
import shutil
import sys
import uuid

NAME_LETTERS = "abcdefghijklmnopqrtuwxyz"
USER_FOLDERS = ("agent_selection", "loadouts")


def local_name():
    """A random-looking name that is always the same for this Windows user.

    Made from the user folder's path, so nothing has to be stored and no hardware or
    machine ID is read. build.py names the .exe with it too. Changing how it is made
    would leave everyone's saved settings behind in the old folder.
    """
    home = os.path.expanduser("~").replace("\\", "/").rstrip("/").lower()
    digest = hashlib.sha256(f"local-name:{home}".encode("utf-8")).digest()
    return "".join(NAME_LETTERS[byte % len(NAME_LETTERS)] for byte in digest[:16])


def data_root():
    if not getattr(sys, "frozen", False):
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    local = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(local, local_name())


def data_path(relative_path):
    return os.path.join(data_root(), relative_path)


def resource_path(relative_path):
    """A readable file: the saved copy first, then the one inside the .exe."""
    saved = data_path(relative_path)
    if os.path.exists(saved) or not getattr(sys, "frozen", False):
        return saved
    bundled = os.path.join(getattr(sys, "_MEIPASS", ""), relative_path)
    return bundled if os.path.exists(bundled) else saved


def import_old_settings():
    """Copy settings that older versions kept beside the .exe.

    A folder is only copied while the new location has none, so newer settings are
    never overwritten and deleted loadouts stay deleted. The originals are kept.
    """
    if not getattr(sys, "frozen", False):
        return []
    old_root, new_root = Path(sys.executable).parent, Path(data_root())
    imported = []
    for name in USER_FOLDERS:
        source, target = old_root / name, new_root / name
        if target.exists() or not source.is_dir():
            continue
        temporary = new_root / f".{name}.{uuid.uuid4().hex}.tmp"
        try:
            new_root.mkdir(parents=True, exist_ok=True)
            shutil.copytree(source, temporary)
            os.rename(temporary, target)    # all or nothing
            imported.append(name)
        except OSError as exc:
            print(f"Could not import old {name}: {exc}")
            shutil.rmtree(temporary, ignore_errors=True)
    return imported
