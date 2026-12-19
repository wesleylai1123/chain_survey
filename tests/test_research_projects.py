import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core.research_projects import ResearchProjects, digest
from core.research_inputs import normalize_recipe, prepare_inputs


def series(identifier, multiplier=1):
    return {"id": identifier, "name": identifier, "frequency": "M", "source": "TEST ONLY",
            "category": "Imported", "unit": "index", "points": [
                {"date": f"2024-{month:02d}-28", "value": month * multiplier,
                 "available": f"2024-{month:02d}-28T12:00:00+00:00"}
                for month in range(1, 10)]}


def recipe():
    return normalize_recipe({"name": "TEST ONLY hypothesis", "mechanism": "Independent fixture",
        "expected_direction": "positive", "analysis": {"x": "x", "y": "y", "frequency": "M",
        "aggregation": "last", "x_transform": "level", "y_transform": "level", "lag": 1,
        "window": 3, "strict": False}, "candidate_lags": [0, 1],
        "validation": {"method": "pearson", "train_end": "2024-04-30", "holdout_start": "2024-08-01"}})


class ResearchProjectsTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "catalog.sqlite3"
        self.store = ResearchProjects(self.path)

    def test_versions_keep_original_snapshots_across_reopen(self):
        sources = [series("x"), series("y", 2)]
        first = self.store.save(recipe(), sources)
        sources[0]["points"][0]["value"] = 999
        changed = recipe()
        changed["name"] = "revised"
        second = self.store.save(changed, sources, project_id=first["project_id"])
        reopened = ResearchProjects(self.path)
        self.assertEqual(reopened.get(first["id"])["sources"][0]["points"][0]["value"], 1)
        self.assertEqual(second["version"], 2)
        self.assertNotEqual(first["recipe_hash"], second["recipe_hash"])
        self.assertEqual(len(reopened.list_versions()), 2)
        self.assertEqual(digest(recipe()), first["recipe_hash"])

    def test_holdout_disclosure_survives_cloning_and_new_versions(self):
        first = self.store.save(recipe(), [series("x"), series("y", 2)])
        self.assertFalse(self.store.get(first["id"])["holdout_revealed"])
        self.store.reveal(first["id"])
        cloned = self.store.save(recipe(), [series("x"), series("y", 2)])
        self.assertTrue(self.store.get(cloned["id"])["holdout_revealed"])

    def test_opening_store_does_not_interrupt_live_run_unless_explicit_startup(self):
        saved = self.store.save(recipe(), [series("x"), series("y")])
        run = self.store.create_run(saved["id"], "validate", {"identity": "frozen"})
        self.store.update_run(run["id"], "running")
        reopened = ResearchProjects(self.path)
        self.assertEqual(reopened.get_run(run["id"])["status"], "running")
        reopened.recover_runs()
        self.assertEqual(reopened.get_run(run["id"])["status"], "interrupted")

    def test_nonfinite_json_is_rejected_without_saved_version(self):
        invalid = recipe()
        invalid["strategy"]["threshold"] = float("nan")
        with self.assertRaises(ValueError):
            self.store.save(invalid, [series("x"), series("y")])
        self.assertEqual(self.store.list_versions(), [])

    def test_changed_holdout_boundary_cannot_reset_exposure(self):
        first = self.store.save(recipe(), [series("x"), series("y")])
        self.store.reveal(first["id"])
        edited = recipe()
        edited["validation"]["holdout_start"] = "2024-07-01"
        newer = self.store.save(edited, [series("x"), series("y")])
        self.assertTrue(self.store.get(newer["id"])["holdout_revealed"])

    def test_disclosed_histories_remain_exposed_after_swap_rename_or_new_x(self):
        left, right = series("x"), series("y", 2)
        first = self.store.save(recipe(), [left, right])
        self.store.reveal(first["id"])
        for sources in ([right, left], [series("other", 3), right], [series("renamed", 1), series("renamed-y", 2)]):
            cloned = self.store.save(recipe(), sources)
            self.assertTrue(cloned["holdout_revealed"])


class ResearchInputsTests(unittest.TestCase):
    def test_official_catalog_includes_active_etf_nav_and_independent_references(self):
        from core.series_research import builtin_catalog
        catalog = builtin_catalog(Path(__file__).resolve().parents[1])
        self.assertIn('twse_00981A_close', {row['id'] for row in catalog})
        nav = [row for row in catalog if row['id'].startswith('nav_')]
        reference = [row for row in catalog if row['id'].startswith('reference_')]
        self.assertEqual(len(nav), 2)
        self.assertEqual(len(reference), 2)
        self.assertTrue(all(row['tradable'] is False for row in nav + reference))
    def test_log_returns_require_positive_adjacent_periods(self):
        from core.series_research import chart_data
        source = series("x")
        source["points"][1]["value"] = 0
        points = chart_data(source, frequency="M", aggregation="last", transform="log_return", start=None, end=None)
        valid = [row for row in points if row["value"] is not None]
        self.assertEqual(valid[0]["date"], "2024-04-30")
        self.assertAlmostEqual(valid[0]["value"], __import__("math").log(4 / 3))

    def test_calendar_lags_have_explicit_label_bounds_and_frozen_candidates(self):
        prepared = prepare_inputs(recipe(), [series("x"), series("y", 2)])
        self.assertEqual([row["id"] for row in prepared["candidates"]], ["lag:0", "lag:1"])
        sample = prepared["candidates"][1]["samples"][0]
        self.assertEqual(sample["x_date"], "2024-01-31")
        self.assertEqual(sample["y_date"], "2024-02-29")
        self.assertEqual(sample["label_end"], sample["y_date"])
        self.assertEqual(sample["label_start"], sample["x_date"])
        self.assertEqual(prepared["signal_points"][0]["value"], 1)

    def test_proxy_availability_is_not_promoted_to_verified_signal(self):
        source = series("x")
        for point in source["points"]:
            point["timing"] = "publication_deadline_proxy"
        prepared = prepare_inputs(recipe(), [source, series("y")])
        self.assertFalse(any(point["verified"] for point in prepared["signal_points"]))

    def test_newer_acquisition_limits_backtest_signal_availability(self):
        source = series("x")
        source["points"][0]["acquired_at"] = "2026-12-20T00:00:00+00:00"
        prepared = prepare_inputs(recipe(), [source, series("y")])
        self.assertEqual(prepared["signal_points"][0]["available"], "2026-12-20T00:00:00+00:00")
        self.assertEqual(prepared["candidates"][0]["samples"][0]["x_available"], "2026-12-20T00:00:00+00:00")

    def test_acquisition_without_release_cannot_certify_a_signal(self):
        source = series("x")
        source["points"][0]["available"] = None
        source["points"][0]["acquired_at"] = "2026-12-20T00:00:00+00:00"
        prepared = prepare_inputs(recipe(), [source, series("y")])
        self.assertFalse(prepared["signal_points"][0]["verified"])
        self.assertIn("acquisition", prepared["candidates"][0]["samples"][0]["x_timing"])

    def test_invalid_boundaries_and_duplicate_lags_are_handled(self):
        value = recipe()
        value["validation"]["holdout_start"] = "2023-01-01"
        with self.assertRaises(ValueError):
            normalize_recipe(value)
        value = recipe()
        value["candidate_lags"] = [1, 1]
        self.assertEqual(normalize_recipe(value)["candidate_lags"], [1])

    def test_saved_settings_are_derived_from_frozen_analysis(self):
        value = recipe()
        value["settings"] = {"series": [], "x":"wrong", "frequency":"Q"}
        normalized = normalize_recipe(value)
        self.assertEqual(normalized["settings"]["x"], "x")
        self.assertEqual(normalized["settings"]["frequency"], "M")
        self.assertEqual(len(normalized["settings"]["series"]), 2)
        value["settings"] = "not-object"
        with self.assertRaises(ValueError):
            normalize_recipe(value)

    def test_new_and_legacy_csv_vintages_remain_unverified(self):
        from core.series_research import import_csv
        source = import_csv('date,x,release\n2024-01-02,1,2024-01-02T00:00:00+00:00\n', 'history.csv','date',['x'],'release')[0]
        self.assertIn('acquired_at', source)
        source['id']='x'
        for imported in (source, series('x')):
            prepared=prepare_inputs(recipe(),[imported,series('y')])
            self.assertFalse(prepared['signal_points'][0]['verified'])

    def test_invalid_strategy_timezone_is_rejected_before_save(self):
        value=recipe()
        value['strategy']['market_timezone']='NotAZone'
        with self.assertRaises(ValueError):
            normalize_recipe(value)


if __name__ == "__main__":
    unittest.main()
