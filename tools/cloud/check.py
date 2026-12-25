"""
クラウドでもPCでも動く、ネットワークを使わない点検。
  python tools/cloud/check.py          （リポジトリの一番上のフォルダで動かす）
1. scraper/scrape.py を読み込み、店舗マスタ・料金JSON・前回データ引き継ぎ・安全装置の処理を小さな見本で動かす
2. docs/app.js の構文を node で確かめる（node が無ければ飛ばす）
3. docs/data/stores.json の件数・都道府県別の店舗数・料金の出どころ・座標の有無・取得日時を表示する
"""
import collections
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scraper"))
ok = True


def result(name, passed, detail=""):
    global ok
    ok &= passed
    print(f"{name}: {'OK' if passed else 'NG ' + detail}")


import scrape  # noqa: E402

# 1-a. 店舗マスタ（shop.js）の読み取り
js = 'var stores = {"北海道": [{"store_code": "20176", "store_name": "旭川大町店"}]};'
stores = scrape.parse_stores_js(js)
result("1-a. 店舗マスタの読み取り", stores == {"北海道": [{"store_code": "20176", "store_name": "旭川大町店"}]}, str(stores))

# 1-b. 料金JSON（/public/{code}.json の1件）の変換。ナイトパックは8時間="8"、12時間="A"
entry = {
    "weekday_basic_time": "30", "weekend_basic_time": "30",
    "night_pack_8_time": "8", "night_pack_A_time": "12",
    "open_weekday_basic_taxfee": "210", "open_weekend_basic_taxfee": "210",
    "open_weekday_3h_taxfee": "590", "open_weekend_3h_taxfee": "810",
    "open_weekday_24h_taxfee": "2560", "open_weekend_24h_taxfee": "2780",
    "open_weekday_night8_taxfee": "950", "open_weekend_night8_taxfee": "1170",
    "open_weekday_nightA_taxfee": "１，２９０", "open_weekend_nightA_taxfee": "",
    "booth_weekday_basic_taxfee": "", "booth_weekend_basic_taxfee": None,
}
p = scrape.parse_structured_price(entry)
cats = [c["category"] for c in p["categories"]]
packs = {np_["key"]: (np_["hours"], np_["weekday_taxfee"], np_["weekend_taxfee"]) for np_ in p["categories"][0]["night_packs"]}
result(
    "1-b. 料金JSONの変換",
    cats == ["open"]
    and p["min_basic_taxfee"] == 210
    and p["min_24h_taxfee"] == 2560
    and packs == {"8": (8, 950, 1170), "A": (12, 1290, None)}
    and p["available_night_pack_hours"] == [8, 12],
    json.dumps(p, ensure_ascii=False)[:300],
)

# 1-c. 前回データからの引き継ぎ（座標と、料金画像URLが同じ店舗のAI補完料金）
new = [
    {"store_code": "1", "lat": None, "lng": None, "price_source": "image", "price": None, "price_image_url": "a.png"},
    {"store_code": "2", "lat": None, "lng": None, "price_source": "image", "price": None, "price_image_url": "new.png"},
]
prev = [
    {"store_code": "1", "lat": 35.0, "lng": 136.0, "price_source": "vision_ai", "price": {"x": 1}, "price_image_url": "a.png"},
    {"store_code": "2", "lat": 34.0, "lng": 135.0, "price_source": "vision_ai", "price": {"x": 2}, "price_image_url": "old.png"},
]
scrape.carry_over_backfills(new, prev)
result(
    "1-c. 前回データの引き継ぎ",
    new[0]["lat"] == 35.0 and new[0]["price_source"] == "vision_ai"
    and new[1]["lat"] == 34.0 and new[1]["price_source"] == "image",
    json.dumps(new, ensure_ascii=False),
)

# 1-d. 料金JSONに期間限定のエントリが並んでも、ふだんの料金（期間指定なし）を選ぶ
entries = [
    {"start_date": "2026-12-27", "end_date": "2027-01-04", "id": "newyear"},
    {"start_date": "", "end_date": "", "id": "base"},
]
result("1-d. ふだんの料金エントリの選択", scrape.pick_base_price_entry(entries)["id"] == "base")

# 1-e. 取得に失敗した店舗は前回の料金を残す
new = [{"store_code": "3", "lat": None, "lng": None, "price_source": "none", "price": None, "fetch_failed": True}]
prev = [{"store_code": "3", "lat": 1.0, "lng": 2.0, "price_source": "json", "price": {"x": 3}}]
scrape.carry_over_backfills(new, prev)
result("1-e. 取得失敗の店舗の引き継ぎ", new[0]["price_source"] == "json" and "fetch_failed" not in new[0], json.dumps(new, ensure_ascii=False))

# 1-f. 安全装置（店舗数・料金のある店舗数が前回の9割を下回ったら止める）
p_ok = [{"price_source": "json", "price": {"x": 1}}] * 10
p_bad = [{"price_source": "none", "price": None}] * 5 + p_ok[:5]
p_img = [{"price_source": "image", "price": None, "price_image_url": "a.png"}] * 2 + p_ok[:8]
result(
    "1-f. 安全装置",
    scrape.check_shrink(p_ok, p_ok) is None and scrape.check_shrink(p_ok, p_bad) is not None
    and scrape.check_shrink(p_ok, p_ok[:8]) is not None and scrape.check_shrink(p_ok, p_img) is None,
)

# 2. UI の構文
node = shutil.which("node")
if node:
    r = subprocess.run([node, "--check", str(ROOT / "docs/app.js")], capture_output=True, text=True)
    result("2. docs/app.js の構文", r.returncode == 0, r.stderr)
else:
    print("2. docs/app.js の構文: node が無いので飛ばした")

# 3. データの要約
data = json.loads((ROOT / "docs/data/stores.json").read_text(encoding="utf-8"))
meta = json.loads((ROOT / "docs/data/meta.json").read_text(encoding="utf-8"))
src = collections.Counter(s.get("price_source") for s in data)
prefs = collections.Counter(s.get("pref") for s in data)
codes = [s.get("store_code") for s in data]
no_latlng = sum(1 for s in data if s.get("lat") is None or s.get("lng") is None)
no_price = [s.get("store_code") for s in data if not s.get("price")]
print(f"3. データ: {len(data)} 店 / 料金の出どころ {dict(src)} / 取得 {meta.get('scraped_at')}")
print(f"   都道府県別（{len(prefs)}）:", ", ".join(f"{p}{n}" for p, n in prefs.most_common()))
print(f"   店舗コードの重複: {len(codes) - len(set(codes))} / 座標なし: {no_latlng} 店 / 数値料金なし: {len(no_price)} 店 {no_price[:10]}")
sys.exit(0 if ok else 1)
