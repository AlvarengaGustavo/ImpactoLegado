import unittest
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest


class InterfaceTests(unittest.TestCase):
    def test_target_selector_only_lists_production_modules(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py'), default_timeout=25).run()
        self.assertNotIn('tests', app.selectbox[0].options)
        app.selectbox[0].set_value('legacy_checkout.tax').run()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, '0')

    def test_graph_preserves_debt_marker_and_accented_label(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py'), default_timeout=25).run()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertIn('◆ possível dívida', app.get('graphviz_chart')[0].proto.spec)

    def test_interface_runs_and_changes_with_module(self):
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'), default_timeout=25).run()
        self.assertFalse(app.exception)
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value,'8')
        app.selectbox[0].set_value('legacy_checkout.inventory').run()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertNotEqual(app.metric[0].value,'8')

    def test_changed_inputs_hide_old_result_until_reanalysis(self):
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'), default_timeout=25).run()
        app.button[0].click().run()
        self.assertTrue(app.metric)
        app.text_input[0].set_value('Outra regra').run()
        self.assertFalse(app.metric)
        self.assertTrue(any('Entrada alterada' in item.value for item in app.info))
        app.button[0].click().run()
        self.assertTrue(app.metric)
        app.selectbox[1].set_value('refatoracao').run()
        self.assertFalse(app.metric)

    def test_failed_analysis_removes_previous_result(self):
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'), default_timeout=25).run()
        app.button[0].click().run()
        self.assertTrue(app.metric)
        with patch('impactolegacy.analyse', side_effect=ValueError('Falha simulada')):
            app.button[0].click().run()
        self.assertFalse(app.metric)
        self.assertTrue(any('Falha simulada' in item.value for item in app.error))
