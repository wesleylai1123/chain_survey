"""Immutable local research versions and auditable execution attempts."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from uuid import uuid4


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def lineage(sources):
    identities = []
    for source in sources:
        provenance = source.get("provenance") or {}
        identities.append({"source": source.get("source"), "url": source.get("source_url"),
            "identity": [provenance.get("filename"), provenance.get("column")]
            if provenance.get("filename") else source["id"]})
    return digest(sorted(identities, key=canonical))


def exposure_keys(sources):
    keys = []
    for source in sources:
        # Identity catches revised snapshots; observation content catches renamed imports.
        keys.append("source:" + lineage([source]))
        keys.append("history:" + digest(sorted((row["date"], row["value"]) for row in source["points"])))
    return list(dict.fromkeys(keys))


class ResearchProjects:
    def __init__(self, storage: Path):
        self.storage = Path(storage)
        self.storage.parent.mkdir(parents=True, exist_ok=True)
        with self.database() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS platform_sources (hash TEXT PRIMARY KEY, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS platform_versions (
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL, version INTEGER NOT NULL,
                    created_at TEXT NOT NULL, name TEXT NOT NULL, recipe_hash TEXT NOT NULL,
                    recipe TEXT NOT NULL, source_hashes TEXT NOT NULL, lineage TEXT NOT NULL,
                    UNIQUE(project_id, version));
                CREATE TABLE IF NOT EXISTS platform_disclosures (
                    lineage TEXT PRIMARY KEY, revealed_at TEXT NOT NULL, version_id TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS platform_datasets (
                    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, name TEXT NOT NULL, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS platform_runs (
                    id TEXT PRIMARY KEY, version_id TEXT NOT NULL, operation TEXT NOT NULL,
                    status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                    request TEXT NOT NULL, response TEXT, error TEXT NOT NULL DEFAULT '');
            """)

    @contextmanager
    def database(self):
        db = sqlite3.connect(self.storage, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def save(self, recipe, sources, *, project_id=None):
        encoded = canonical(recipe)
        hashes = [digest(source) for source in sources]
        identity = lineage(sources)
        identifier = uuid4().hex
        with self.database() as db:
            db.execute("BEGIN IMMEDIATE")
            if project_id:
                previous = db.execute("SELECT MAX(version) FROM platform_versions WHERE project_id=?", (project_id,)).fetchone()[0]
                if previous is None:
                    raise ValueError("找不到原研究，請重新載入研究紀錄")
            else:
                project_id, previous = uuid4().hex, 0
            for source, source_hash in zip(sources, hashes):
                db.execute("INSERT OR IGNORE INTO platform_sources VALUES (?,?)", (source_hash, canonical(source)))
            db.execute("INSERT INTO platform_versions VALUES (?,?,?,?,?,?,?,?,?)",
                (identifier, project_id, previous + 1, now(), recipe["name"], digest(recipe),
                 encoded, canonical(hashes), identity))
        return self.get(identifier)

    def get(self, identifier):
        with self.database() as db:
            row = db.execute("SELECT * FROM platform_versions WHERE id=?", (identifier,)).fetchone()
            if row is None:
                raise ValueError("找不到研究版本")
            result = dict(row)
            result["recipe"] = json.loads(result["recipe"])
            result["source_hashes"] = json.loads(result["source_hashes"])
            result["sources"] = [json.loads(db.execute("SELECT data FROM platform_sources WHERE hash=?", (key,)).fetchone()[0])
                                 for key in result["source_hashes"]]
            keys = [row["lineage"], *exposure_keys(result["sources"])]
            disclosure = db.execute("SELECT MIN(revealed_at) FROM platform_disclosures WHERE lineage IN (" +
                ",".join("?" for _ in keys) + ")", keys).fetchone()
            disclosure = disclosure if disclosure and disclosure[0] else None
            result["holdout_revealed"] = disclosure is not None
            result["revealed_at"] = disclosure[0] if disclosure else None
            return result

    def list_versions(self):
        with self.database() as db:
            rows = [dict(row) for row in db.execute("SELECT v.id,v.project_id,v.version,v.created_at,v.name,v.recipe_hash,"
                "d.revealed_at FROM platform_versions v LEFT JOIN platform_disclosures d ON d.lineage=v.lineage "
                "ORDER BY v.created_at DESC")]
        for row in rows:
            row["revealed_at"] = self.get(row["id"])["revealed_at"]
        return rows

    def reveal(self, identifier):
        version = self.get(identifier)
        with self.database() as db:
            for key in [version["lineage"], *exposure_keys(version["sources"])]:
                db.execute("INSERT OR IGNORE INTO platform_disclosures VALUES (?,?,?)", (key, now(), identifier))
        return self.get(identifier)

    def save_dataset(self, name, data):
        identifier = digest(data)
        with self.database() as db:
            db.execute("INSERT OR IGNORE INTO platform_datasets VALUES (?,?,?,?)", (identifier, now(), name, canonical(data)))
        return {"id": identifier, "name": name}

    def dataset(self, identifier):
        with self.database() as db:
            row = db.execute("SELECT data FROM platform_datasets WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise ValueError("找不到回測資料，請重新匯入")
        return json.loads(row[0])

    def create_run(self, version_id, operation, request):
        self.get(version_id)
        identifier, timestamp = uuid4().hex, now()
        with self.database() as db:
            db.execute("INSERT INTO platform_runs VALUES (?,?,?,?,?,?,?,?,?)",
                (identifier, version_id, operation, "queued", timestamp, timestamp, canonical(request), None, ""))
        return self.get_run(identifier)

    def update_run(self, identifier, status, *, response=None, error=""):
        if status not in {"queued", "running", "succeeded", "blocked", "failed", "interrupted", "cancelled"}:
            raise ValueError("未知的執行狀態")
        with self.database() as db:
            db.execute("UPDATE platform_runs SET status=?,updated_at=?,response=?,error=? WHERE id=?",
                (status, now(), canonical(response) if response is not None else None, error, identifier))
        return self.get_run(identifier)

    def get_run(self, identifier):
        with self.database() as db:
            row = db.execute("SELECT * FROM platform_runs WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise ValueError("找不到執行紀錄")
        result = dict(row)
        for key in ("request", "response"):
            result[key] = json.loads(result[key]) if result[key] is not None else None
        return result

    def list_runs(self, version_id=None):
        with self.database() as db:
            rows = db.execute("SELECT id FROM platform_runs " + ("WHERE version_id=? " if version_id else "") +
                              "ORDER BY created_at DESC LIMIT 100", (version_id,) if version_id else ()).fetchall()
        return [self.get_run(row[0]) for row in rows]

    def recover_runs(self):
        with self.database() as db:
            db.execute("UPDATE platform_runs SET status='interrupted',updated_at=?,error=? WHERE status IN ('queued','running')",
                (now(), "服務重新啟動，前次工作未完成；請重新執行",))
