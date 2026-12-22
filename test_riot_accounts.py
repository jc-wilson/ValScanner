import base64
import json
from pathlib import Path
import tempfile
import unittest

from core.riot_accounts import AccountStore, SwitchError, account_id


def login(account, token="t1"):
    """Laid out like the Riot Client's own file in December 2026."""
    claims = base64.urlsafe_b64encode(json.dumps({"sub": account}).encode()).decode().rstrip("=")
    return (f'psl:\n    authorization:\n        riot-client:\n            claims: []\n            id_token: "head.{claims}.sign"\n'
            f'            refresh_token: "{token}"\nriot-login:\n    persist: null\n').encode()


def old_login(account, token="t1"):
    return (f'riot-login:\n    persist:\n        session:\n            cookies:\n'
            f'            -   domain: "auth.riotgames.com"\n                name: "ssid"\n                value: "{token}"\n'
            f'            -   domain: "auth.riotgames.com"\n                name: "sub"\n                value: "{account}"\n').encode()


class AccountStoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "riot" / "login.yaml"
        self.file.parent.mkdir()
        self.saved = Path(folder.name) / "saved"
        self.store = AccountStore(self.saved, self.file, encrypt=lambda d: d[::-1], decrypt=lambda d: d[::-1])
        for account in ("main", "alt"):
            self.file.write_bytes(login(account))
            self.store.save_current(account.title())

    def test_reads_whose_login_it_is(self):
        self.assertEqual(account_id(login("main")), "main")
        self.assertEqual(account_id(old_login("main")), "main")
        self.assertEqual(account_id(b'id_token: "a.%%%.c"\nrefresh_token: "x"\n'), "")
        self.assertEqual(account_id(b"riot-login:\n    persist: null\n"), "")

    def test_switching_there_and_back_keeps_the_renewed_login(self):
        self.file.write_bytes(login("alt", "renewed"))
        self.store.switch_to("main")
        self.assertEqual(self.file.read_bytes(), login("main"))
        self.store.switch_to("alt")
        self.assertEqual(self.file.read_bytes(), login("alt", "renewed"))

    def test_an_unsaved_or_unreadable_login_is_never_thrown_away(self):
        for unsaved in (login("stranger"), b'- name: "ssid"\n  new_format: "x"\n', b"unknown: " + b"x" * 2000, b'refresh_token: "new kind"\n'):
            self.file.write_bytes(unsaved)
            for leave in (lambda: self.store.switch_to("main"), self.store.sign_in_new):
                with self.assertRaises(SwitchError):
                    leave()
                self.assertEqual(self.file.read_bytes(), unsaved)

    def test_a_damaged_save_leaves_riot_alone(self):
        for path in self.saved.glob("*.login"):
            path.write_bytes(b"broken")
        with self.assertRaises(SwitchError):
            self.store.switch_to("main")
        self.assertEqual(self.file.read_bytes(), login("alt"))

    def test_adding_another_needs_the_current_one_saved(self):
        self.store.sign_in_new()
        self.assertFalse(self.file.exists())
        self.file.write_bytes(login("stranger"))
        with self.assertRaises(SwitchError):
            self.store.sign_in_new()
        self.assertTrue(self.file.exists())

    def test_nothing_is_saved_readable_and_forget_removes_it(self):
        self.assertFalse(any(b"refresh_token" in path.read_bytes() for path in self.saved.iterdir()))
        self.store.forget("alt")
        self.assertEqual(self.store.accounts(), {"main": "Main"})
        self.assertEqual(len(list(self.saved.glob("*.login"))), 1)


if __name__ == "__main__":
    unittest.main()
