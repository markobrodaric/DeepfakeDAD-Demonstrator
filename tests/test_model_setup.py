import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from deepfakedad import gui, model_manager, settings


class ModelSetupTests(unittest.TestCase):
    def test_only_real_models_in_selector(self):
        self.assertEqual(settings.public_model_ids(), ['hcsi'])
        self.assertTrue(settings.REGISTRY['demo']['internal_only'])

    def test_model_cache_status_and_verified_reuse(self):
        with tempfile.TemporaryDirectory() as d, patch.object(model_manager, 'MODELS', Path(d)), patch.object(model_manager, 'request') as request:
            cfg = settings.REGISTRY['hcsi']
            target = Path(d) / 'hcsi'
            source = target / 'source'
            architecture = source / 'models/architecture/HCSINet.py'
            weights = target / cfg['weight_file']
            manifest = target / 'manifest.json'
            self.assertFalse(model_manager.model_downloaded('hcsi'))
            architecture.parent.mkdir(parents=True)
            architecture.write_text('# model')
            weights.write_bytes(b'weights')
            meta = {'repository': cfg['repository'], 'release': cfg['release'], 'commit': 'a'*40, 'weight_bytes': weights.stat().st_size, 'weight_sha256': model_manager.sha256(weights)}
            manifest.write_text(json.dumps(meta))
            with patch.object(model_manager, 'sha256', side_effect=AssertionError('UI should not hash weights')):
                self.assertTrue(model_manager.model_downloaded('hcsi'))
            self.assertEqual(model_manager.ensure_hcsi(lambda _: None, lambda: False), (source, weights, meta))
            weights.write_bytes(b'')
            self.assertFalse(model_manager.model_downloaded('hcsi'))
            weights.write_bytes(b'weights')
            manifest.write_text('broken manifest')
            self.assertFalse(model_manager.model_downloaded('hcsi'))
            manifest.write_text('[]')
            self.assertFalse(model_manager.model_downloaded('hcsi'))
            request.assert_not_called()

    def test_model_controls_first_use_cached_and_loaded(self):
        app = SimpleNamespace(busy=False, model_id=lambda: 'hcsi', adapter=None, adapter_key=None,
                              device_var=Mock(), info_var=Mock(), prepare_btn=Mock(), start_btn=Mock())
        app.device_var.get.return_value = 'Auto'
        with patch.object(gui, 'model_downloaded', return_value=False):
            self.assertEqual(gui.App.refresh_model_controls(app), (False,False))
            app.prepare_btn.configure.assert_called_with(text='Download model',style='Side.Accent.TButton',state='normal')
            app.start_btn.configure.assert_called_with(state='disabled')
        with patch.object(gui, 'model_downloaded', return_value=True):
            self.assertEqual(gui.App.refresh_model_controls(app), (True,False))
            app.prepare_btn.configure.assert_called_with(text='Load model',style='Side.TButton',state='normal')
            app.start_btn.configure.assert_called_with(state='normal')
        app.adapter=object(); app.adapter_key=('hcsi','Auto')
        self.assertEqual(gui.App.refresh_model_controls(app), (True,True))
        app.prepare_btn.configure.assert_called_with(text='Model ready',style='Side.TButton',state='disabled')
        app.start_btn.configure.assert_called_with(state='normal')


if __name__ == '__main__':
    unittest.main()
