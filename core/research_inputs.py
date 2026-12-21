"""Prepare frozen calendar-aware inputs without importing another repository."""
from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, time, timezone
import math
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from core import series_research as sr


def _text(value, field, limit=2000):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{field}：請輸入 1 至 {limit} 個字元")
    return value.strip()


def _integer(value, field, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{field}：需要 {minimum} 至 {maximum} 的整數")
    return value


def _choice(value, field, choices):
    if value not in choices:
        raise ValueError(f"{field}：不支援的選項")
    return value


def normalize_recipe(data):
    if not isinstance(data, dict):
        raise ValueError("研究設定需要 JSON 物件")
    raw = data.get("analysis", {})
    if not isinstance(raw, dict):
        raise ValueError("請選擇比較數據")
    analysis = {"x": _text(raw.get("x"), "X 序列", 200), "y": _text(raw.get("y"), "Y 序列", 200),
        "frequency": _choice(raw.get("frequency", "M"), "頻率", ("D", "M", "Q")),
        "aggregation": _choice(raw.get("aggregation", "last"), "聚合", ("last", "mean", "sum")),
        "x_transform": _choice(raw.get("x_transform", "level"), "X 轉換", ("level", "diff", "return", "yoy", "log_return")),
        "y_transform": _choice(raw.get("y_transform", "level"), "Y 轉換", ("level", "diff", "return", "yoy", "log_return")),
        "lag": _integer(raw.get("lag", 1), "期差", -60, 60),
        "window": _integer(raw.get("window", 12), "視窗", 3, 200), "strict": raw.get("strict", False)}
    if analysis["x"] == analysis["y"]:
        raise ValueError("請選擇不同的 X 與 Y 數據")
    if type(analysis["strict"]) is not bool:
        raise ValueError("嚴格時間需要布林值")
    for key in ("start", "end"):
        value = raw.get(key) or None
        if value is not None:
            date.fromisoformat(value)
        analysis[key] = value
    if analysis["start"] and analysis["end"] and analysis["start"] > analysis["end"]:
        raise ValueError("起始日期須早於結束日期")
    lags = data.get("candidate_lags", [analysis["lag"]])
    if not isinstance(lags, list) or not 1 <= len(lags) <= 9:
        raise ValueError("請預先宣告 1 至 9 個候選期差")
    lags = list(dict.fromkeys(_integer(item, "候選期差", -60, 60) for item in lags))
    raw_validation = data.get("validation", {})
    if not isinstance(raw_validation, dict):
        raise ValueError("驗證設定需要 JSON 物件")
    train_end = date.fromisoformat(raw_validation.get("train_end", "")).isoformat()
    holdout_start = date.fromisoformat(raw_validation.get("holdout_start", "")).isoformat()
    if holdout_start <= train_end:
        raise ValueError("保留期間必須晚於訓練結束日期")
    infer = raw_validation.get("inference") or {}
    if not isinstance(infer, dict):
        raise ValueError("推論設定需要 JSON 物件")
    inference = {"assumption": _choice(infer.get("assumption", "unknown"), "推論假設", ("unknown", "stationary_weak_dependence")),
        "block_size": _integer(infer.get("block_size", 5), "區塊長度", 2, 100),
        "iterations": _integer(infer.get("iterations", 200), "重抽樣次數", 100, 2000),
        "seed": _integer(infer.get("seed", 42), "隨機種子", 0, 2147483647)}
    validation = {"method": _choice(raw_validation.get("method", "pearson"), "主要方法", ("pearson", "spearman")),
        "train_end": train_end, "holdout_start": holdout_start,
        "fold_size": _integer(raw_validation.get("fold_size", 6), "驗證區段", 2, 100),
        "min_train": _integer(raw_validation.get("min_train", 12), "最低訓練樣本", 3, 5000), "inference": inference}
    strategy = {"threshold": 0, "direction": "above", "initial_cash": 1000000,
        "commission_bps": 14.25, "slippage_bps": 10, "tax_bps": 30, "fx_bps": 0,
        "frequency": "M", "max_signal_age_days": 45, "risk_free_rate": None, "cash_rate": 0,
        "market_timezone": "Asia/Taipei", "close_time": "13:30:00"}
    supplied_strategy = data.get("strategy") or {}
    if not isinstance(supplied_strategy, dict) or set(supplied_strategy) - strategy.keys():
        raise ValueError("策略含不支援的欄位")
    strategy.update(supplied_strategy)
    for key in ("threshold", "initial_cash", "commission_bps", "slippage_bps", "tax_bps", "fx_bps", "cash_rate"):
        value = strategy[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"{key}：需要有限數值")
    if not 0 < strategy["initial_cash"] <= 1e15 or any(not 0 <= strategy[key] <= 1000 for key in ("commission_bps", "slippage_bps", "tax_bps", "fx_bps")):
        raise ValueError("本金需大於零，費用範圍為 0 至 1000 bps")
    _choice(strategy["direction"], "訊號方向", ("above", "below"))
    _choice(strategy["frequency"], "決策頻率", ("D", "M"))
    _integer(strategy["max_signal_age_days"], "訊號有效天數", 1, 366)
    if strategy["cash_rate"] != 0:
        raise ValueError("首版現金利息固定為零")
    rf = strategy["risk_free_rate"]
    if rf is not None and (isinstance(rf, bool) or not isinstance(rf, (int, float)) or not math.isfinite(rf) or not -1 < rf <= 1):
        raise ValueError("無風險利率需要有限數值或 null")
    try:
        ZoneInfo(strategy["market_timezone"])
        close = time.fromisoformat(strategy["close_time"])
        if close.tzinfo is not None or len(strategy["close_time"]) != 8:
            raise ValueError("收盤時間需為 HH:MM:SS")
    except (TypeError, ValueError, ZoneInfoNotFoundError) as error:
        raise ValueError("請提供有效市場時區與 HH:MM:SS 收盤時間") from error
    settings = deepcopy(data.get("settings") or {})
    if not isinstance(settings, dict):
        raise ValueError("圖表設定需要 JSON 物件")
    chosen = settings.get("series") or []
    if not isinstance(chosen, list):
        raise ValueError("圖表序列設定需要陣列")
    series = {}
    for item in chosen[:12]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            raise ValueError("圖表序列設定不正確")
        series[item["id"]] = {"id": item["id"], "transform": _choice(item.get("transform", "level"), "圖表轉換", ("level", "diff", "return", "yoy", "log_return"))}
    for side in ("x", "y"):
        series[analysis[side]] = {"id": analysis[side], "transform": analysis[side + "_transform"]}
    settings = {"series": list(series.values())[-12:], "x": analysis["x"], "y": analysis["y"],
        "frequency": analysis["frequency"], "aggregation": analysis["aggregation"], "start": analysis["start"] or "", "end": analysis["end"] or "",
        "xTransform": analysis["x_transform"], "yTransform": analysis["y_transform"], "lag": analysis["lag"], "window": analysis["window"], "strict": analysis["strict"]}
    result = {"name": _text(data.get("name"), "研究名稱", 160),
        "mechanism": _text(data.get("mechanism"), "研究機制"),
        "expected_direction": _choice(data.get("expected_direction", "positive"), "預期方向", ("positive", "negative")),
        "analysis": analysis, "candidate_lags": lags, "validation": validation, "strategy": strategy,
        "execution_data_id": data.get("execution_data_id") or None, "settings": settings}
    if result["execution_data_id"] is not None:
        _text(result["execution_data_id"], "回測資料識別", 64)
    return result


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
