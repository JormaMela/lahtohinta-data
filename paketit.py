# Hakee Sembon lento+hotelli-paketit ja hotellit Adtractionin tuotesyötteestä.
# Ensimmäinen versio: tallentaa näytteen, jotta syötteen kentät nähdään.
import json, urllib.request, xml.etree.ElementTree as ET
O = "https://adtraction.com/productfeed.htm?type=feed&format=XML&encoding=UTF8&epi=0&zip=0&cdelim=tab&tdelim=singlequote&sd=0&flat=0&apid=1970764006&asid=2147549337&gsh=1&pfid="
def puu(e):
    return {"tag": e.tag, **({"text": e.text.strip()[:300]} if e.text and e.text.strip() else {}), **({"attr": dict(e.attrib)} if e.attrib else {}), **({"lapset": [puu(c) for c in e]} if len(e) else {})}
ulos = {}
for nimi, pf in (("kohteet", 3420), ("hotellit", 3421)):
    try:
        r = urllib.request.urlopen(urllib.request.Request(O + str(pf), headers={"User-Agent": "Lahtohinta/1.0 (+https://www.lahtohinta.site)"}), timeout=90).read()
        ulos[nimi] = {"tavuja": len(r), "alku": r[:200].decode("utf-8", "replace")}
        j = ET.fromstring(r)
        ulos[nimi] |= {"n": len(j), "puu": [puu(x) for x in list(j)[:120 if pf == 3420 else 4]]}
    except Exception as e:
        ulos[nimi] = ulos.get(nimi, {}) | {"virhe": repr(e)}
json.dump(ulos, open("nayte.json", "w"), ensure_ascii=False)
