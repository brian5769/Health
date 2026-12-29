#!/usr/bin/env python3
"""產生 directors.json：上市＋上櫃全體董監持股與設質股數（單位：張）。

來源（官方開放資料，每月更新）：
  證交所 https://openapi.twse.com.tw/v1/opendata/t187ap11_L
  櫃買   https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap11_O

規則：
  - 只計職稱含「董事」或「監察人」的列，排除「法人代表人」。
  - 同一公司內，(姓名, 目前持股, 設質股數) 完全相同的列只算一次。
  - 股數 ÷ 1000 換算為張；整數存整數，否則四捨五入到小數 1 位。
"""
import json
import sys
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

SOURCES = [
    "https://openapi.twse.com.tw/v1/opendata/t187ap11_L",
    "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap11_O",
]
OUT = Path(__file__).resolve().parent / "directors.json"
TAIPEI = timezone(timedelta(hours=8))


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "stock-eval-directors/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        raw = r.read()
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, list) or not data:
        raise SystemExit(f"來源沒有資料：{url}")
    return data


def num(v):
    s = str(v if v is not None else "").replace(",", "").strip()
    if s == "":
        return Decimal(0)
    try:
        return Decimal(s)
    except Exception:
        return Decimal(0)


def lots(shares):
    q = (shares / Decimal(1000)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    if q == q.to_integral_value():
        return int(q)
    return float(q)


def is_board(title):
    t = str(title or "").strip()
    if "法人代表人" in t:
        return False
    return ("董事" in t) or ("監察人" in t)


def main():
    rows_by_co = defaultdict(list)
    months = set()
    for url in SOURCES:
        rows = fetch(url)
        for r in rows:
            code = str(r.get("公司代號") or r.get("SecuritiesCompanyCode") or "").strip()
            if not code:
                continue
            ym = str(r.get("資料年月") or "").strip()
            if ym:
                months.add(ym)
            if is_board(r.get("職稱")):
                rows_by_co[code].append(r)
    if len(months) != 1:
        print("警告：資料年月不一致：", sorted(months), file=sys.stderr)
    ym = sorted(months)[-1] if months else ""

    data = {}
    for code in sorted(rows_by_co):
        seen = set()
        held = Decimal(0)
        pledged = Decimal(0)
        for r in rows_by_co[code]:
            key = (
                str(r.get("姓名") or "").strip(),
                str(r.get("目前持股") or "").replace(",", "").strip(),
                str(r.get("設質股數") or "").replace(",", "").strip(),
            )
            if key in seen:
                continue
            seen.add(key)
            held += num(r.get("目前持股"))
            pledged += num(r.get("設質股數"))
        data[code] = [lots(held), lots(pledged)]

    out = {
        "updated": datetime.now(TAIPEI).strftime("%Y-%m-%dT%H:%M:%S+08:00"),
        "ym": ym,
        "unit": "張",
        "source": SOURCES,
        "data": data,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {OUT} companies={len(data)} ym={ym} bytes={OUT.stat().st_size}")
    for c in ("2330", "6488"):
        print(c, data.get(c))


if __name__ == "__main__":
    main()
