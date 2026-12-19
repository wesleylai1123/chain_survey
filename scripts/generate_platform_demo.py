"""Generate deterministic TEST ONLY local-workflow fixtures, never market evidence."""
from datetime import date, timedelta
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.research_inputs import normalize_recipe


def build():
    days = []
    day = date(2024, 1, 2)
    while len(days) < 120:
        if day.weekday() < 5:
            days.append(day.isoformat())
        day += timedelta(days=1)
    x = [math.sin(index * .19) + .3 * math.cos(index * .07) for index in range(len(days))]
    y = [.8 * x[max(0,index-1)] + .2 * math.cos(index * .41) for index in range(len(days))]
    sources = [{"id":f"platform-test-{axis}","name":f"TEST ONLY · {axis.upper()} 操作序列","category":"Imported",
        "source":"TEST ONLY deterministic synthetic fixture","test_only":True,"unit":"index","frequency":"D",
        "provenance":{"filename":"platform-demo.json","column":axis,"content_hash":"synthetic-v1"},
        "points":[{"date":day,"value":value,"available":day+"T08:00:00+08:00","timing":"exact_release_timestamp"}
                  for day,value in zip(days,values)]} for axis,values in (("x",x),("y",y))]
    prices = [{"date":day,"open":100+index*.07+2*math.sin(index*.11),
               "close":100+index*.07+2*math.sin(index*.11)+.25*math.cos(index*.17)} for index,day in enumerate(days)]
    settings = {"series":[{"id":source["id"],"transform":"level"} for source in sources],"x":sources[0]["id"],"y":sources[1]["id"],
        "frequency":"D","aggregation":"last","start":"","end":"","xTransform":"level","yTransform":"level","lag":1,"window":12,"strict":False}
    recipe = normalize_recipe({"name":"TEST ONLY · 訊號與交易操作範例","mechanism":"合成 X 領先合成 Y 一期。只驗證平台操作、時序切分與成本計算，不支持投資結論。",
        "expected_direction":"positive","analysis":{"x":sources[0]["id"],"y":sources[1]["id"],"frequency":"D","aggregation":"last","lag":1},
        "settings":settings,"candidate_lags":[0,1,3],"validation":{"method":"pearson","train_end":days[71],"holdout_start":days[96],"fold_size":8,"min_train":20},
        "strategy":{"frequency":"D","threshold":0,"commission_bps":10,"slippage_bps":5,"tax_bps":0}})
    return {"notice":"TEST ONLY · SYNTHETIC · NOT MARKET EVIDENCE","series":sources,"recipe":recipe,
        "execution_data":{"prices":prices,"price_metadata":{"instrument":"TEST ONLY","currency":"TWD","source":"TEST ONLY synthetic prices",
            "price_basis":"split_dividend_adjusted","corporate_actions_complete":True,"calendar_verified":True,"test_only":True}}}


if __name__ == "__main__":
    path=ROOT/"tests/fixtures/platform-demo.json"
    path.write_text(json.dumps(build(),ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(path)
