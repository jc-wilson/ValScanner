"""Switch between your own Riot accounts by swapping Riot's "stay signed in" file.

Passwords are never seen or stored. Each saved login is encrypted by Windows (DPAPI), so
it only opens for this Windows user on this PC. Nothing here runs unless it is asked to.
"""
import base64
import json
import os
from pathlib import Path
import re
import uuid

from core.paths import local_name

LOGIN_FILE = Path(os.environ.get("LOCALAPPDATA") or "") / "Riot Games" / "Riot Client" / "Data" / "RiotGamesPrivateSettings.yaml"


class SwitchError(Exception):
    """Something the user can be told about as it is."""


def _dpapi(data, function):
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]

    buffer = ctypes.create_string_buffer(data, len(data))
    source, result = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char))), Blob()
    if not getattr(ctypes.windll.crypt32, function)(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise SwitchError("Windows couldn't lock or unlock the saved login.")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(result.data)


def encrypt(data):
    return _dpapi(data, "CryptProtectData")


def decrypt(data):
    return _dpapi(data, "CryptUnprotectData")


def account_id(login):
    """Whose login this is, or "" when nobody is signed in."""
    token = re.search(rb'\bid_token:\s*"?[\w-]+\.([\w-]+)\.', login)
    if token and re.search(rb'\brefresh_token:\s*"?[^"\s]', login):
        try:
            return str(json.loads(base64.urlsafe_b64decode(token[1] + b"=" * (-len(token[1]) % 4)))["sub"])
        except (ValueError, KeyError, TypeError):
            return ""
    # Older Riot Clients kept cookies instead.
    for cookie in re.split(rb"\n\s*-\s", login):
        name = re.search(rb'\bname:\s*"?([\w-]+)', cookie)
        value = re.search(rb'\bvalue:\s*"?([^"\s]+)', cookie)
        if name and value and name[1] == b"sub":
            return value[1].decode("ascii", "replace")
    return ""


def _replace(path, data):
    """All or nothing, so a crash can't leave half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_bytes(data)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


class AccountStore:
    """Saved logins. Riot must be closed before anything here changes its file."""

    def __init__(self, folder, login_file=LOGIN_FILE, encrypt=encrypt, decrypt=decrypt):
        self.folder, self.login_file = Path(folder), Path(login_file)
        self._encrypt, self._decrypt = encrypt, decrypt

    @property
    def _list(self):
        return self.folder / "accounts.json"

    def accounts(self):
        """{account id: the name you gave it}"""
        try:
            return dict(json.loads(self._list.read_text(encoding="utf-8")))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as exc:
            raise SwitchError("The list of saved accounts can't be read.") from exc

    def _login(self):
        try:
            return self.login_file.read_bytes()
        except FileNotFoundError:
            return b""

    def _saved(self, account):
        return self.folder / f"{uuid.uuid5(uuid.NAMESPACE_URL, account).hex}.login"

    def current(self):
        return account_id(self._login())

    def save_current(self, name):
        login = self._login()
        account = account_id(login)
        if not account:
            raise SwitchError('Nobody is signed in. Log in to Riot with "Stay signed in" ticked first.')
        _replace(self._saved(account), self._encrypt(login))
        _replace(self._list, json.dumps({**self.accounts(), account: name}, indent=2).encode())
        return account

    def keep_newest(self):
        """Riot renews the login while you play, so save it again before leaving an account."""
        login = self._login()
        account = account_id(login)
        if account in self.accounts():
            _replace(self._saved(account), self._encrypt(login))
        elif account or b"ssid" in login or b"refresh_token:" in login or len(login) > 1000:     # a big file is a login, even if we can't read whose
            raise SwitchError("Save the account you're on first, or you'd have to log in to it again.")

    def switch_to(self, account):
        if account not in self.accounts():
            raise SwitchError("That account isn't saved.")
        try:
            login = self._decrypt(self._saved(account).read_bytes())
        except FileNotFoundError as exc:
            raise SwitchError("That account's saved login is missing. Add it again.") from exc
        if account_id(login) != account:
            raise SwitchError("That account's saved login is damaged. Add it again.")
        self.keep_newest()
        _replace(self.login_file, login)

    def sign_in_new(self):
        """Riot opens on its login screen. Moving the file, not signing out, keeps the old login working."""
        self.keep_newest()
        self.login_file.unlink(missing_ok=True)

    def forget(self, account):
        self._saved(account).unlink(missing_ok=True)
        _replace(self._list, json.dumps({k: v for k, v in self.accounts().items() if k != account}, indent=2).encode())


def accounts_folder():
    """Always outside the project folder, so a saved login can never be uploaded with the code."""
    local = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(local, local_name(), "accounts")
