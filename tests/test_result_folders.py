import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from deepfakedad import result_folders, gui


class ResultFolderTests(unittest.TestCase):
    def test_existing_folder_absolute_and_spaces(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'my results' / 'run 1'
            path.mkdir(parents=True)
            self.assertEqual(result_folders.result_folder(path), path.resolve())
            # Mock the native launch only; actual existence is checked.
            with patch.object(result_folders.sys, 'platform', 'win32'), patch.object(result_folders.subprocess, 'Popen') as launch:
                self.assertEqual(result_folders.open_folder(path),path.resolve())
                launch.assert_called_once_with(['explorer.exe', os.path.normpath(str(path.resolve()))])

    def test_missing_folder_not_created_or_opened(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'missing'
            with patch.object(result_folders.subprocess, 'Popen') as launch:
                with self.assertRaises(FileNotFoundError):
                    result_folders.open_folder(path)
                launch.assert_not_called()
            self.assertFalse(path.exists())

    def test_file_not_folder(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'frames.csv'
            path.touch()
            with self.assertRaises(NotADirectoryError):
                result_folders.open_folder(path)

    def test_windows_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            with patch.object(result_folders.sys, 'platform', 'win32'), patch.object(result_folders.subprocess, 'Popen', side_effect=OSError('no explorer on PATH')), patch.object(result_folders.os, 'startfile', create=True) as launch:
                result_folders.open_folder(d)
                launch.assert_called_once_with(os.path.normpath(str(Path(d).resolve())), 'explore')

    def test_gui_missing_folder_offers_parent(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            app=SimpleNamespace(result=SimpleNamespace(directory=root/'missing'),log=lambda text:None)
            with patch.object(gui,'RESULTS',root), patch.object(gui,'open_folder',side_effect=[FileNotFoundError(),root]) as opener, patch.object(gui.messagebox,'askyesno',return_value=True) as dialog:
                gui.App.open_results(app)
                dialog.assert_called_once()
                self.assertEqual(opener.call_args_list[0].args,(app.result.directory,))
                self.assertEqual(opener.call_args_list[1].args,(root.resolve(),))


if __name__ == '__main__':
    unittest.main()
