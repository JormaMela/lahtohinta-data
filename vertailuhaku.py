"""Kertahaku artikkeleita varten: samat kohteet usealta kentältä kuukausittain."""
import datetime as dt, json, os, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
import hae
T = os.environ["TRAVELPAYOUTS_TOKEN"].strip(); tanaan = dt.date.today()
L = ["HEL", "TLL", "STO", "OUL", "RVN", "LLA", "UME", "KRN", "KEM"]; K = ["BKK", "UTP", "NYC", "MIA", "HKT", "LPA", "ALC", "LON"]
kk = [f"{tanaan.year + (tanaan.month - 1 + i) // 12}-{(tanaan.month - 1 + i) % 12 + 1:02}" for i in range(11)]
def yksi(a):
    o, d, m = a
    q = {"origin": o, "destination": d, "departure_at": m, "one_way": "false", "sorting": "price", "direct": "false", "currency": "eur", "market": "fi", "limit": 100, "page": 1}
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(hae.API + "?" + urllib.parse.urlencode(q), headers={"X-Access-Token": T}), timeout=30) as r:
                return [(o, d, hae.lento(x)) for x in json.load(r).get("data") or []]
        except Exception:
            time.sleep(4 * (i + 1))
    print("ei onnistunut", a); return []
with ThreadPoolExecutor(4) as p:
    R = [x for l in p.map(yksi, [(o, d, m) for o in L for d in K for m in kk]) for x in l]
ulos = []
for o, d, r in R:
    if r:
        ulos.append({"a": o, "k": d, **{k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in r.items() if k != "kohde"}})
json.dump(ulos, open("vertailuhaku.json", "w"), ensure_ascii=False)
print(len(R), len(ulos))
