"""Additional source-verified official series for the shared research catalog."""
import json

from core.multi_asset.official_context import parse_nav, parse_index
from core.multi_asset.official_sources import AVAILABILITY_METHOD, parse_prices


def additional_catalog(root):
    from core.series_research import _builtin_point
    result = []
    directory = root / "tests/fixtures/taiwan_official"
    provenance = directory / "provenance.json"
    if provenance.is_file():
        sources = json.loads(provenance.read_text(encoding="utf-8"))["sources"]
        for source in sources:
            if source["name"] != "price-00981A" or not (directory / source["path"]).is_file():
                continue
            rows = parse_prices((directory / source["path"]).read_bytes(), source, "00981A", source["month"])
            result.append({"id":"twse_00981A_close","name":"00981A 未調整收盤價（歷史快照）","category":"Market",
                "unit":"TWD per unit","frequency":"D","source":"TWSE official historical snapshot","source_url":source["source_url"],
                "price_basis":"raw","points":[_builtin_point(row["period"],row["value"],row["acquired_at"],AVAILABILITY_METHOD)
                                                   for row in rows if row["value"] is not None]})
    directory = root / "tests/fixtures/taiwan_etf_context"
    for stem, kind in (("sitca-nav","nav"),("tai50","index_tai50"),("taiextr","index_taiex")):
        metadata_path, raw_path = directory / f"{stem}-provenance.json", directory / f"{stem}.bin"
        if not metadata_path.is_file() or not raw_path.is_file():
            continue
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        rows = parse_nav(raw_path.read_bytes(),metadata,["0050","00981A"]) if kind == "nav" else parse_index(raw_path.read_bytes(),metadata,kind)
        grouped = {}
        for row in rows:
            key = row["instrument_id"]
            value = row["nav"] if kind == "nav" else row["value"]
            if value is None:
                continue
            identifier = ("nav_" if kind == "nav" else "reference_") + key
            series = grouped.setdefault(key,{"id":identifier,"name":key + (" 淨值（歷史快照）" if kind == "nav" else " 含息參考指數（獨立序列）"),
                "category":"Market","unit":"TWD per unit" if kind == "nav" else "index points","frequency":"D",
                "source":("SITCA" if kind == "nav" else "TWSE")+" official historical snapshot","source_url":metadata["source_url"],
                "tradable":False,"points":[]})
            series["points"].append(_builtin_point(row["period"],value,row["acquired_at"],AVAILABILITY_METHOD))
        result.extend(grouped.values())
    return [series for series in result if series["points"]]
