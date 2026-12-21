"""Local research API, immutable projects and bounded background engine work."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import date
import logging
import math
from pathlib import Path
from threading import Lock
from uuid import uuid4

from jsonschema.exceptions import ValidationError

from core import series_research as sr
from core.platform_bridge import PeerBridge, PeerUnavailable
from core.research_inputs import normalize_recipe, prepare_inputs
from core.research_projects import ResearchProjects, digest


class PlatformService:
    def __init__(self, service, storage, *, bridge=None):
        self.base = service
        self.projects = ResearchProjects(storage)
        self.projects.recover_runs()
        self.root = Path(__file__).resolve().parents[1]
        self.bridge = bridge or PeerBridge(self.root)
        self.work = Path(storage).resolve().parent / "research-runs"
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="research-platform")
        self.lock = Lock()
        self.futures = {}
        self.market = None

    def close(self):
        with self.lock:
            for identifier, future in self.futures.items():
                if future.cancel():
                    self.projects.update_run(identifier, "cancelled", error="服務關閉前取消排隊工作")
        self.executor.shutdown(wait=True, cancel_futures=True)

    def _public_run(self, run):
        return {key: value for key, value in run.items() if key != "request"}

    def _state(self):
        return {"peers": self.bridge.health(), "versions": self.projects.list_versions(),
                "runs": [{key: value for key, value in row.items() if key not in ("request", "response")}
                         for row in self.projects.list_runs()], "market": self.market}

    def _open(self, version_id):
        version = self.projects.get(version_id)
        changed = False
        for source, frozen_hash in zip(version["sources"], version["source_hashes"]):
            try:
                changed |= digest(self.base._find(source["id"])) != frozen_hash
            except ValueError:
                changed = True
        return {"version": version, "sources_changed": changed,
                "runs": [self._public_run(row) for row in self.projects.list_runs(version_id)]}

    def _save(self, data):
        recipe = normalize_recipe(data.get("recipe"))
        sources = [deepcopy(self.base._find(recipe["analysis"][side])) for side in ("x", "y")]
        if recipe["execution_data_id"]:
            self.projects.dataset(recipe["execution_data_id"])
        recipe["market_context"] = deepcopy(self.market)
        return {"version": self.projects.save(recipe, sources, project_id=data.get("project_id"))}

    def _matrix(self, data):
        rows = data.get("series")
        if not isinstance(rows, list) or not 2 <= len(rows) <= 12:
            raise ValueError("請選擇 2 至 12 條疊圖序列")
        ids = [item["id"] for item in rows]
        if len(set(ids)) != len(ids):
            raise ValueError("矩陣序列不能重複")
        sources = [self.base._find(identifier) for identifier in ids]
        frequency, aggregation = data.get("frequency", "M"), data.get("aggregation", "last")
        first_period, last_period = sr._bounds(frequency, aggregation, data.get("start") or None, data.get("end") or None)
        prepared = [sr._transform(sr._resample(source, frequency, aggregation), frequency, row.get("transform", "level"))
                    for source, row in zip(sources, rows)]
        cells = []
        for i, left in enumerate(rows):
            for j in range(i + 1, len(rows)):
                right = rows[j]
                targets = sorted((period, point) for period, point in prepared[j].items() if first_period <= period <= last_period)
                issues = set()
                aligned = sr._align(prepared[i], targets, 0, False, issues)
                coefficients = sr._coefficients(sr._pair_frame(aligned))
                cells.append({"x": left["id"], "y": right["id"], "n": len(aligned), **coefficients,
                    "first": sr._period_end(aligned[0][0], frequency).isoformat() if aligned else None,
                    "last": sr._period_end(aligned[-1][0], frequency).isoformat() if aligned else None,
                    "warnings": ["資料可用時間未知、未認證或順序不符；矩陣僅作描述探索"] if issues else []})
        return {"series": [{"id": source["id"], "name": source["name"]} for source in sources], "cells": cells}

    def _dataset(self, data):
        payload = data.get("data")
        if not isinstance(payload, dict) or not isinstance(payload.get("prices"), list) or not payload["prices"] or not isinstance(payload.get("price_metadata"), dict):
            raise ValueError("回測資料需包含非空 prices 陣列與 price_metadata 物件，請參考資料格式說明")
        if len(payload["prices"]) > 20000:
            raise ValueError("單次最多 20,000 筆價格")
        metadata = payload["price_metadata"]
        if not isinstance(metadata.get("source"), str) or not metadata["source"].strip():
            raise ValueError("請提供價格資料的來源")
        if "signal_points" in payload:
            raise ValueError("訊號由保存研究的 X 產生，回測資料不能覆寫訊號")
        dates = []
        for row in payload["prices"]:
            if not isinstance(row, dict) or any(isinstance(row.get(key), bool) or not isinstance(row.get(key), (int, float))
                    or not math.isfinite(row[key]) or row[key] <= 0 for key in ("open", "close")):
                raise ValueError("價格需包含有限正數 open / close")
            parsed = date.fromisoformat(row.get("date", ""))
            if parsed.isoformat() != row["date"] or parsed.weekday() >= 5:
                raise ValueError("價格日期需為 YYYY-MM-DD 格式的交易工作日")
            dates.append(row["date"])
        if dates != sorted(set(dates)):
            raise ValueError("價格日期需依時間遞增且不能重複")
        for key in ("corporate_actions_complete", "calendar_verified", "test_only"):
            if key in metadata and type(metadata[key]) is not bool:
                raise ValueError(f"{key} 需要布林值")
        saved = self.projects.save_dataset(str(data.get("name", "執行資料"))[:160], payload)
        return {"dataset": {**saved, "count": len(payload["prices"]), "metadata": metadata}}

    def _request(self, version, operation):
        recipe = version["recipe"]
        prepared = prepare_inputs(recipe, version["sources"])
        if operation == "validate":
            inputs = {key: prepared[key] for key in ("candidates", "provenance")}
            config = {**recipe["validation"], "expected_direction": recipe["expected_direction"],
                      "reveal_holdout": version["holdout_revealed"]}
        else:
            dataset = self.projects.dataset(recipe["execution_data_id"]) if recipe["execution_data_id"] else {"prices": [], "price_metadata": {}}
            first, last = recipe["analysis"]["start"], recipe["analysis"]["end"]
            prices = [row for row in dataset["prices"] if (not first or row["date"] >= first) and (not last or row["date"] <= last)]
            inputs = {"signal_points": prepared["signal_points"], "prices": prices,
                      "price_metadata": deepcopy(dataset["price_metadata"]), "provenance": prepared["provenance"]}
            if any(source.get("test_only") or "TEST ONLY" in source.get("source", "") for source in version["sources"]):
                inputs["price_metadata"]["test_only"] = True
                inputs["provenance"]["test_only_reason"] = "Synthetic research source; entire result is TEST ONLY even if price metadata is not"
            config = {"strategy": recipe["strategy"]}
        return {"contract": "ResearchWorkflowRequestV1", "schema_version": "1.0.0", "operation": operation,
                "recipe_hash": version["recipe_hash"], "input_hash": digest(inputs), "config": config, "inputs": inputs}

    def _execute(self, run):
        identifier = run["id"]
        try:
            self.projects.update_run(identifier, "running")
            response = self.bridge.execute(run["request"], self.work / identifier)
            self.projects.update_run(identifier, response["status"], response=response)
        except PeerUnavailable as error:
            self.projects.update_run(identifier, "blocked", error=str(error))
        except (ValueError, OSError, KeyError, TypeError, ValidationError) as error:
            self.projects.update_run(identifier, "failed", error=str(error))
        except Exception as error:
            logging.exception("Research worker failed")
            self.projects.update_run(identifier, "failed", error=f"本機工作失敗：{type(error).__name__}: {error}")

    def _run(self, data):
        operation = data.get("operation")
        if operation not in ("validate", "backtest"):
            raise ValueError("未知的研究工作")
        with self.lock:
            self.futures = {key: future for key, future in self.futures.items() if not future.done()}
            if len(self.futures) >= 4:
                raise ValueError("已有四項工作，請等候完成後再執行")
            version = self.projects.get(data.get("version_id"))
            if operation == "backtest" and version["recipe"]["execution_data_id"]:
                dataset = self.projects.dataset(version["recipe"]["execution_data_id"])
                if any(row["date"] >= version["recipe"]["validation"]["holdout_start"] for row in dataset["prices"]):
                    version = self.projects.reveal(version["id"])
            request = self._request(version, operation)
            run = self.projects.create_run(version["id"], operation, request)
            self.futures[run["id"]] = self.executor.submit(self._execute, run)
        return {"run": self._public_run(run)}

    def _export(self, version_id):
        version = self.projects.get(version_id)
        runs = self.projects.list_runs(version_id)
        recipe = version["recipe"]
        lines = [f"# {recipe['name']}", "", f"研究版本：{version['version']}", f"建立時間：{version['created_at']}",
            f"設定 SHA256：{version['recipe_hash']}", "", "## 研究機制", recipe["mechanism"], "", "## 數據與設定",
            f"X：{version['sources'][0]['name']}；Y：{version['sources'][1]['name']}",
            f"頻率：{recipe['analysis']['frequency']}；轉換：{recipe['analysis']['x_transform']} / {recipe['analysis']['y_transform']}",
            f"訓練截至：{recipe['validation']['train_end']}；保留開始：{recipe['validation']['holdout_start']}",
            "保留期間：" + ("已揭露；再次調整不屬未見驗證" if version["holdout_revealed"] else "尚未在此研究流程揭露；不保證使用者從未看過原資料"), "",
            "## 來源快照"]
        if any(source.get("test_only") or "TEST ONLY" in source.get("source", "") for source in version["sources"]):
            lines.insert(2,"**TEST ONLY：此研究含合成來源；所有驗證與績效僅供操作測試，不能作為投資證據。**")
        for source, source_hash in zip(version["sources"], version["source_hashes"]):
            lines.append(f"- {source['name']}：{source.get('source', 'unknown')}；{len(source['points'])} 筆；SHA256 {source_hash}")
        lines.extend(["", "## 執行紀錄"])
        for run in reversed(runs):
            lines.append(f"- {run['operation']}：{run['status']}；{run['updated_at']}；input SHA256 {run['request']['input_hash']}")
            if run["error"]:
                lines.append("  原因：" + run["error"])
            if run["response"]:
                result = run["response"]["result"]
                for reason in result.get("reasons", []):
                    lines.append("  限制：" + reason)
                for warning in run["response"].get("warnings", []):
                    lines.append("  注意：" + warning)
                if "performance" in result:
                    performance = result["performance"]
                    lines.append(f"  回測總報酬：{performance.get('total_return')}；最大回撤：{performance.get('max_drawdown')}；交易數：{performance.get('trade_count')}")
        lines.extend(["", "## 解讀限制", "相關性不代表因果。樣本外驗證和歷史回測不保證未來績效。來源宣告與工程驗證不等於已認證歷史發布版本。",
                      "完整設定、候選與結果見隨附 JSON；TEST ONLY 資料只能用於操作與工程驗證。", ""])
        return {"data": {"version": version, "runs": runs}, "markdown": "\n".join(lines)}

    def dispatch(self, action, data):
        if not isinstance(data, dict):
            raise ValueError("需要 JSON 物件")
        if action == "state":
            return self._state()
        if action == "save":
            return self._save(data)
        if action == "open":
            return self._open(data.get("version_id"))
        if action == "matrix":
            return self._matrix(data)
        if action == "dataset":
            return self._dataset(data)
        if action == "demo":
            import json
            payload = json.loads((self.root / "tests/fixtures/platform-demo.json").read_text(encoding="utf-8"))
            self.base._save_import(payload["series"])
            dataset = self.projects.save_dataset("TEST ONLY 操作價格", payload["execution_data"])
            recipe = payload["recipe"]
            recipe["execution_data_id"] = dataset["id"]
            return {"recipe": recipe}
        if action == "run":
            return self._run(data)
        if action == "run-status":
            return {"run": self._public_run(self.projects.get_run(data.get("run_id")))}
        if action == "reveal":
            self.projects.reveal(data.get("version_id"))
            return self._run({**data, "operation": "validate"})
        if action == "market":
            self.market = self.bridge.market_context(self.work / ("market-" + uuid4().hex))
            return {"market": self.market}
        if action == "export":
            return self._export(data.get("version_id"))
        raise ValueError("未知的平台操作")
