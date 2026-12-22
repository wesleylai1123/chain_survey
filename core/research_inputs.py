"""Calendar-aware stateless sample preparation for Research Platform."""
from __future__ import annotations
from copy import deepcopy
from datetime import date, datetime, time, timezone
from core import series_research as sr


def _latest_time(left, right):
    timestamps = []
    for value in (left, right):
        if not value:
            continue
        stamp = datetime.fromisoformat(value)
        if "T" not in value:
            stamp = datetime.combine(date.fromisoformat(value), time.max)
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        timestamps.append(stamp.astimezone(timezone.utc))
    return max(timestamps).isoformat() if timestamps else None


def _limit_availability(source):
    result = deepcopy(source)
    if result.get("category") == "Imported" and not result.get("test_only"):
        result["timing"] = "unknown_historical_vintage_user_supplied_release"
    for point in result["points"]:
        acquired = point.get("acquired_at") or result.get("acquired_at")
        release = point.get("available_until") or point.get("available")
        if acquired:
            available = _latest_time(release, acquired)
            point.update(available=available, available_from=available, available_until=available)
            if not release:
                point["timing"] = "acquisition_only_no_publication_evidence"
    return result


def prepare_inputs(recipe, sources):
    x, y = [_limit_availability(source) for source in sources]
    analysis = recipe["analysis"]
    options = {key: analysis[key] for key in ("frequency", "aggregation", "start", "end")}
    candidates = []
    total = 0
    first, last = sr._bounds(analysis["frequency"], analysis["aggregation"], analysis["start"], analysis["end"])
    x_values = sr._transform(sr._resample(x, analysis["frequency"], analysis["aggregation"]), analysis["frequency"], analysis["x_transform"])
    y_values = sr._transform(sr._resample(y, analysis["frequency"], analysis["aggregation"]), analysis["frequency"], analysis["y_transform"])
    targets = sorted((period, point) for period, point in y_values.items() if first <= period <= last)
    provenance = sr._sample_provenance(x, y)
    for lag in recipe["candidate_lags"]:
        samples = []
        aligned = sr._align(x_values, targets, lag, analysis["strict"], set())
        for period, x_point, y_point in aligned:
            row = sr._sample(period, lag, analysis["frequency"], x_point, y_point) | provenance
            samples.append({**row, "label_start": min(row["x_date"], row["y_date"]),
                            "label_end": max(row["x_date"], row["y_date"])})
        total += len(samples)
        if total > 30000:
            raise ValueError("候選共同樣本超過 30,000 組，請縮小日期或候選集合")
        candidates.append({"id": f"lag:{lag}", "lag": lag, "samples": samples})
    # Carry acquisition limits through resampling and transforms, without changing source snapshots.
    values = sr._transform(sr._resample(x, analysis["frequency"], analysis["aggregation"]),
                           analysis["frequency"], analysis["x_transform"])
    signal = []
    for period, point in sorted(values.items()):
        day = sr._period_end(period, analysis["frequency"]).isoformat()
        if analysis["start"] and day < analysis["start"] or analysis["end"] and day > analysis["end"]:
            continue
        timing = point.timing.casefold()
        verified = point.available is not None and not any(marker in timing for marker in ("proxy", "acquisition", "estimate", "inferred", "unknown"))
        signal.append({"date": day, "value": point.value,
            "available": point.available.latest.isoformat() if point.available else None, "verified": verified})
    return {"candidates": candidates, "signal_points": signal,
            "provenance": {"sources": [{key: value for key, value in source.items() if key != "points"} for source in sources]}}
