from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest

from app.research_web import ResearchService
from app.platform_service import PlatformService
from core.platform_bridge import PeerBridge
from test_research_projects import recipe, series


class PlatformServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.base = ResearchService([series("x"), series("y", 2)], self.root / "catalog.sqlite3")
        self.bridge = PeerBridge(self.root, engine_repo=self.root / "absent", market_repo=self.root / "absent")
        self.platform = PlatformService(self.base, self.root / "catalog.sqlite3", bridge=self.bridge)
        self.addCleanup(self.platform.close)

    def test_save_reopen_and_source_changes_are_visible(self):
        saved = self.platform.dispatch("save", {"recipe": recipe()})["version"]
        self.base.builtins["x"]["points"][0]["value"] = 500
        opened = self.platform.dispatch("open", {"version_id": saved["id"]})
        self.assertTrue(opened["sources_changed"])
        self.assertEqual(opened["version"]["sources"][0]["points"][0]["value"], 1)
        exported = self.platform.dispatch("export", {"version_id": saved["id"]})
        self.assertIn("TEST ONLY hypothesis", exported["markdown"])
        self.assertEqual(exported["data"]["version"]["recipe_hash"], saved["recipe_hash"])

    def test_missing_engine_creates_blocked_attempt_not_success(self):
        saved = self.platform.dispatch("save", {"recipe": recipe()})["version"]
        result = self.platform.dispatch("run", {"version_id": saved["id"], "operation": "validate"})
        run = result["run"]
        deadline = time.monotonic() + 5
        while run["status"] in ("queued", "running") and time.monotonic() < deadline:
            time.sleep(.02)
            run = self.platform.dispatch("run-status", {"run_id": run["id"]})["run"]
        self.assertEqual(run["status"], "blocked")
        self.assertIn("引擎", run["error"])

    def test_holdout_is_marked_exposed_before_failed_run(self):
        saved = self.platform.dispatch("save", {"recipe": recipe()})["version"]
        self.platform.dispatch("reveal", {"version_id": saved["id"]})
        self.assertTrue(self.platform.projects.get(saved["id"])["holdout_revealed"])

    def test_matrix_reports_pairwise_period_and_samples(self):
        payload = {"series": [{"id": "x", "transform": "level"}, {"id": "y", "transform": "level"}],
                   "frequency": "M", "aggregation": "last", "start": None, "end": None}
        matrix = self.platform.dispatch("matrix", payload)
        self.assertEqual(matrix["cells"][0]["n"], 9)
        self.assertEqual(matrix["cells"][0]["first"], "2024-01-31")
        self.assertAlmostEqual(matrix["cells"][0]["pearson"], 1)

    def test_bad_execution_json_does_not_persist(self):
        with self.assertRaises(ValueError):
            self.platform.dispatch("dataset", {"name": "bad", "data": {"prices": []}})

    def test_missing_duplicate_and_invalid_execution_dates_fail_at_import(self):
        for prices in ([{"open":1,"close":1}], [{"date":"bad","open":1,"close":1}],
                       [{"date":"2024-01-02","open":1,"close":1}]*2):
            with self.assertRaises(ValueError):
                self.platform.dispatch("dataset", {"name":"bad","data":{"prices":prices,"price_metadata":{"source":"TEST ONLY"}}})

    def test_synthetic_source_flag_survives_price_metadata_override(self):
        payload={'prices':[{'date':'2024-01-02','open':100,'close':101}],
                 'price_metadata':{'source':'vendor','test_only':False}}
        dataset=self.platform.dispatch('dataset',{'data':payload})['dataset']
        value=recipe();value['execution_data_id']=dataset['id']
        saved=self.platform.dispatch('save',{'recipe':value})['version']
        request=self.platform._request(saved,'backtest')
        self.assertTrue(request['inputs']['price_metadata']['test_only'])
        self.assertIn('TEST ONLY',self.platform.dispatch('export',{'version_id':saved['id']})['markdown'])

    def test_full_queue_is_rejected_before_preparation(self):
        from concurrent.futures import Future
        from unittest.mock import patch
        saved=self.platform.dispatch('save',{'recipe':recipe()})['version']
        for _ in range(4):
            run=self.platform.projects.create_run(saved['id'],'validate',{})
            self.platform.futures[run['id']]=Future()
        with patch.object(self.platform,'_request') as prepare:
            with self.assertRaises(ValueError):
                self.platform.dispatch('run',{'version_id':saved['id'],'operation':'validate'})
            prepare.assert_not_called()


if __name__ == "__main__":
    unittest.main()
