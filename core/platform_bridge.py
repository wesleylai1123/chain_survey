"""Bounded JSON/CLI adapters to the independently owned research repositories."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys

from jsonschema import Draft202012Validator, FormatChecker

from core.research_projects import canonical, digest


class PeerUnavailable(ValueError):
    pass


class PeerBridge:
    def __init__(self, root, *, engine_repo=None, market_repo=None, engine_python=None):
        self.root = Path(root).resolve()
        self.engine_repo = self._locate(engine_repo or os.environ.get("INVEST_BACKTEST_REPO"),
            ("invest-platform", "invest_backtest"), "scripts/run_research_workflow.py")
        self.market_repo = self._locate(market_repo or os.environ.get("MARKET_REPO"),
            ("market-temperature-dashboard",), "export_market_regime.py")
        self.engine_python = str(engine_python or os.environ.get("INVEST_BACKTEST_PYTHON") or sys.executable)

    def _locate(self, explicit, names, script):
        if explicit:
            return Path(explicit).expanduser().resolve()
        for parent in [self.root.parent, *list(self.root.parents)[:4]]:
            for name in names:
                for directory in (parent / name, parent / ".worktrees" / name):
                    if (directory / script).is_file():
                        return directory.resolve()
        return self.root.parent / names[-1]

    def health(self):
        return {"engine": {"available": (self.engine_repo / "scripts/run_research_workflow.py").is_file(),
                           "path": str(self.engine_repo), "python": self.engine_python},
                "market": {"available": (self.market_repo / "export_market_regime.py").is_file(),
                           "path": str(self.market_repo)}, "research": {"available": True, "path": str(self.root)}}

    def _execute(self, argv, cwd, directory, timeout=120):
        directory.mkdir(parents=True, exist_ok=True)
        environment = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1",
                       "TEMP": str(directory), "TMP": str(directory)}
        try:
            completed = subprocess.run(argv, cwd=cwd, env=environment, capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired as error:
            (directory / "stderr.log").write_text("Local worker exceeded its time limit.", encoding="utf-8")
            raise ValueError(f"工作超過 {timeout} 秒，已停止；請縮小資料或候選集合") from error
        (directory / "stdout.log").write_text(completed.stdout[-200000:], encoding="utf-8")
        (directory / "stderr.log").write_text(completed.stderr[-200000:], encoding="utf-8")
        if completed.returncode:
            raise ValueError("引擎執行失敗：" + (completed.stderr.strip()[-1800:] or f"exit {completed.returncode}"))

    def execute(self, request, directory):
        script = self.engine_repo / "scripts/run_research_workflow.py"
        if not script.is_file():
            raise PeerUnavailable("找不到研究與回測引擎。請用 --engine-repo 指向含 run_research_workflow.py 的 invest_backtest")
        directory = Path(directory).resolve()
        directory.mkdir(parents=True, exist_ok=True)
        if digest(request["inputs"]) != request["input_hash"]:
            raise ValueError("執行輸入雜湊不符")
        schema_dir = self.root / "contracts/research-workflow/v1"
        for name in ("request.schema.json", "result.schema.json"):
            local, remote = schema_dir / name, self.engine_repo / "contracts/research-workflow/v1" / name
            if not local.is_file() or not remote.is_file() or local.read_bytes() != remote.read_bytes():
                raise ValueError("研究引擎契約版本不一致，請更新相同版本的兩個專案")
        validator = lambda name: Draft202012Validator(json.loads((schema_dir / name).read_text(encoding="utf-8")), format_checker=FormatChecker())
        validator("request.schema.json").validate(request)
        request_path, output_path = directory / "request.json", directory / "result.json"
        request_path.write_text(canonical(request), encoding="utf-8")
        self._execute([self.engine_python, str(script), "--request", str(request_path), "--output", str(output_path)],
                      self.engine_repo, directory)
        response = json.loads(output_path.read_text(encoding="utf-8"))
        canonical(response)
        validator("result.schema.json").validate(response)
        if any(response[key] != request[key] for key in ("operation", "recipe_hash", "input_hash")):
            raise ValueError("引擎回應的研究或輸入身分不符，拒絕顯示")
        return response

    def market_context(self, directory):
        script, source = self.market_repo / "export_market_regime.py", self.market_repo / "data.json"
        if not script.is_file() or not source.is_file():
            raise PeerUnavailable("找不到市場資料專案或 data.json")
        directory = Path(directory).resolve()
        directory.mkdir(parents=True, exist_ok=True)
        # Freeze the exact producer bytes used for both markets.
        frozen = directory / "market-input.json"
        frozen.write_bytes(source.read_bytes())
        stamp = datetime.now(timezone.utc).isoformat()
        records = []
        for market in ("TW", "US"):
            output = directory / f"regime-{market}.json"
            self._execute([sys.executable, str(script), "--input", str(frozen), "--market", market,
                "--captured-at", stamp, "--as-of", stamp, "--output", str(output)], self.market_repo, directory / market, timeout=20)
            records.extend(json.loads(output.read_text(encoding="utf-8")))
        return {"captured_at": stamp, "source": str(source), "records": records,
                "snapshot_hash": digest(json.loads(frozen.read_text(encoding="utf-8"))),
                "historical_regime_available": False,
                "notice": "現有市場快照僅供環境參考；未具備完整歷史 regime，不用於歷史分組驗證"}
