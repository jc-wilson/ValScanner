"""The built app keeps its files in the user's AppData, not beside the .exe."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from core import paths


class PathTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.exe_dir, self.bundle = root / 'anywhere', root / 'bundle'
        self.exe_dir.mkdir()
        self.bundle.mkdir()
        self.data = root / 'Local' / paths.local_name()
        for patcher in (
            patch.dict(os.environ, {'LOCALAPPDATA': str(root / 'Local')}),
            patch.object(sys, 'frozen', True, create=True),
            patch.object(sys, 'executable', str(self.exe_dir / 'app.exe')),
            patch.object(sys, '_MEIPASS', str(self.bundle), create=True),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def old_file(self, relative, text):
        path = self.exe_dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def test_name_is_the_same_every_time_and_differs_between_users(self):
        def name(home):
            with patch('core.paths.os.path.expanduser', return_value=home):
                return paths.local_name()
        self.assertEqual(name('C:\\Users\\Example'), 'dxpfnmqxnbdnbuyf')
        self.assertEqual(name('c:/users/example/'), name('C:\\Users\\Example'))
        self.assertNotEqual(name('C:\\Users\\Example'), name('C:\\Users\\Other'))

    def test_settings_are_saved_in_app_data_and_nothing_beside_the_exe(self):
        from core.app_state import load_app_state, save_app_state
        state = load_app_state(map_uuids=[])
        state['show_loadouts'] = True
        save_app_state(state, map_uuids=[])
        self.assertTrue((self.data / 'agent_selection' / 'app_state.json').is_file())
        self.assertTrue(load_app_state(map_uuids=[])['show_loadouts'])
        self.assertEqual(list(self.exe_dir.iterdir()), [])

    def test_seeded_files_go_to_app_data(self):
        from core.resource_cache import seed_runtime_resources
        (self.bundle / 'core').mkdir()
        (self.bundle / 'core' / 'map_uuids.json').write_text('{"data": [{"uuid": "a"}]}')
        self.assertEqual(seed_runtime_resources(), 1)
        self.assertTrue((self.data / 'core' / 'map_uuids.json').is_file())
        self.assertEqual(list(self.exe_dir.iterdir()), [])

    def test_old_settings_are_copied_once_and_the_originals_kept(self):
        old = self.old_file('loadouts/main.json', '["a"]')
        self.old_file('agent_selection/app_state.json', '{}')
        self.assertEqual(paths.import_old_settings(), ['agent_selection', 'loadouts'])
        copied = self.data / 'loadouts' / 'main.json'
        self.assertEqual(copied.read_text(), '["a"]')
        self.assertTrue(old.is_file())
        copied.unlink()
        self.assertEqual(paths.import_old_settings(), [])
        self.assertFalse(copied.exists(), 'a deleted loadout came back')

    def test_newer_settings_are_never_overwritten(self):
        self.old_file('agent_selection/app_state.json', 'old')
        current = self.data / 'agent_selection' / 'app_state.json'
        current.parent.mkdir(parents=True)
        current.write_text('new')
        paths.import_old_settings()
        self.assertEqual(current.read_text(), 'new')

    def test_failed_copy_leaves_nothing_behind(self):
        self.old_file('loadouts/main.json', '[]')
        with patch('core.paths.os.rename', side_effect=OSError('busy')):
            self.assertEqual(paths.import_old_settings(), [])
        self.assertEqual(list(self.data.iterdir()), [])
        self.assertEqual(paths.import_old_settings(), ['loadouts'])

    def test_bundled_resource_is_used_until_a_saved_copy_exists(self):
        (self.bundle / 'icon.png').write_text('x')
        self.assertEqual(Path(paths.resource_path('icon.png')), self.bundle / 'icon.png')
        self.data.mkdir(parents=True)
        (self.data / 'icon.png').write_text('y')
        self.assertEqual(Path(paths.resource_path('icon.png')), self.data / 'icon.png')


if __name__ == '__main__':
    unittest.main()
