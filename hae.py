"""Hakee lennot Aviasalesin rajapinnasta, valitsee parhaat ja kirjoittaa lennot.json-tiedoston.

Token luetaan ympäristömuuttujasta TRAVELPAYOUTS_TOKEN. Sitä ei tulosteta eikä tallenneta.
"""
import collections
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

API = os.environ.get("LENTO_API", "https://api.travelpayouts.com") + "/aviasales/v3/prices_for_dates"
TIEDOSTO = "lennot.json"
KENTAT = ["HEL", "TLL", "TMP", "TKU", "OUL", "RVN"]
KUUKAUSIA = 6
HINNAN_IKA = 3        # päivää: vanhempia hintoja ei julkaista
VAHINTAAN = 5         # jos matkoja löytyy vähemmän, vanha tiedosto jää voimaan
PIENTEN_KATTO = 300   # euroa: Euroopan lennot pieniltä kentiltä

# Kohde: (muoto "mihin", tyyppi, hintakatto euroina, 1 = vain suorat lennot, esittely)
# Muokkaa hintakattoja ja lisää kohteita tähän.
KOHTEET = {
'LON':('Lontooseen','kaupunki',60,1,'Pubeja, museoita ja musikaaleja.'),
'STO':('Tukholmaan','kaupunki',70,1,'Saaristoa, designia ja kahviloita lyhyen lennon päässä.'),
'WAW':('Varsovaan','kaupunki',70,1,'Jälleenrakennettu vanhakaupunki ja edullisia ravintoloita.'),
'MIL':('Milanoon','kaupunki',80,1,'Muotia, aperitivoja ja mahtava tuomiokirkko.'),
'RIX':('Riikaan','kaupunki',95,1,'Jugendtaloja, kauppahalleja ja leppoisa vanhakaupunki.'),
'GDN':('Gdańskiin','kaupunki',50,1,'Hansakaupungin värikkäitä taloja meren äärellä.'),
'VIE':('Wieniin','kaupunki',120,1,'Kahvilakulttuuria, palatseja ja klassista musiikkia.'),
'BRU':('Brysseliin','kaupunki',120,1,'Vohveleita, suklaata ja art nouveauta.'),
'OSL':('Osloon','kaupunki',90,1,'Vuono, saunat ja museot kävelymatkan päässä.'),
'ROM':('Roomaan','kaupunki',75,1,'Antiikkia joka kulmalla ja pastaa joka aterialla.'),
'KRK':('Krakovaan','kaupunki',70,1,'Keskiaikainen vanhakaupunki ja pierogeja pikkurahalla.'),
'BUD':('Budapestiin','kaupunki',60,1,'Kylpylöitä, raunioravintoloita ja Tonavan maisemat.'),
'VNO':('Vilnaan','kaupunki',40,1,'Barokkikirkkoja ja rento Užupisin taiteilijakortteli.'),
'VCE':('Venetsiaan','kaupunki',95,1,'Kanaaleja, siltoja ja aamuja ilman ruuhkaa.'),
'DUB':('Dubliniin','kaupunki',100,1,'Livemusiikkia pubeissa ja rannikkoa lyhyen matkan päässä.'),
'BCN':('Barcelonaan','kaupunki',100,1,'Gaudín taloja, tapaksia ja kaupunkiranta.'),
'ALC':('Alicanteen','ranta',145,1,'Hiekkarantaa, linnoitus ja Costa Blancan valoa.'),
'AYT':('Antalyaan','ranta',150,1,'Vanha satama, vesiputouksia ja Taurusvuorten maisemat.'),
'BKK':('Bangkokiin','kauko',620,0,'Katuruokaa, kultaisia temppeleitä ja lämpöä.'),
'SIN':('Singaporeen','kauko',600,0,'Ruokakojuja, puutarhoja ja pilvenpiirtäjiä.'),
'SEL':('Souliin','kauko',620,0,'Palatseja, iltatoreja ja korealaista grilliruokaa.'),
'DPS':('Balille','kauko',680,0,'Riisiterasseja, temppeleitä ja surffirantoja.'),
'HKT':('Phuketiin','kauko',650,0,'Saarihyppelyä, rantoja ja thaimaalaista ruokaa.'),
'TYO':('Tokioon','kauko',670,0,'Neonvaloja, temppeleitä ja ramenia yömyöhään.'),
'NYC':('New Yorkiin','kauko',480,0,'Museoita, puistoja ja kortteleita, jotka tunnistaa elokuvista.'),
}
KOHTEET.update({
'PAR':('Pariisiin','kaupunki',150,1,'Leipomoita, bulevardeja ja museoita koko viikonlopuksi.'),
'DXB':('Dubaihin','kauko',400,0,'Aavikkoa, rantoja ja maailman korkein rakennus.'),
'HEL':('Helsinkiin','kaupunki',80,1,'Merellinen pääkaupunki, saunoja ja designkortteleita.'),
})

# Näiltä kentiltä lentoja on vähän, joten kohteen omaa hintakattoa ei käytetä
PIENET = {"TMP", "TKU", "OUL", "RVN"}
HALPAYHTIOT = {"FR", "W6", "W4", "D8", "PC", "VL", "DY", "XQ"}
YHTIOT = {"FR": "Ryanair", "W6": "Wizz Air", "W4": "Wizz Air", "D8": "Norwegian", "DY": "Norwegian", "PC": "Pegasus",
          "BT": "airBaltic", "TK": "Turkish Airlines", "KL": "KLM", "AF": "Air France", "LH": "Lufthansa", "SK": "SAS",
          "CZ": "China Southern", "HO": "Juneyao Air", "AY": "Finnair", "N7": "Finnair", "QR": "Qatar Airways", "LO": "LOT"}
KAUKANA = {"STN": "Lontoon Stanstedin", "CRL": "Brysselin Charleroin", "WMI": "Varsovan Modlinin", "BGY": "Milanon Bergamon"}
LINKKI = re.compile(r"https://www\.aviasales\.com/search/[\w?=&%.\-]+")


def hae(token, kentta, kuukausi):
    q = {"origin": kentta, "departure_at": kuukausi, "one_way": "false", "sorting": "price", "direct": "false",
         "currency": "eur", "market": "fi", "limit": 1000, "page": 1}
    pyynto = urllib.request.Request(API + "?" + urllib.parse.urlencode(q), headers={"X-Access-Token": token})
    for yritys in range(3):
        try:
            with urllib.request.urlopen(pyynto, timeout=30) as r:
                v = json.load(r)
            return v.get("data") or [] if v.get("success") else []
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                sys.exit("Token ei kelpaa. Tarkista salaisuus TRAVELPAYOUTS_TOKEN.")
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(5 * (yritys + 1))
    print(f"Haku epäonnistui: {kentta} {kuukausi}")
    return []


def lento(d):
    linkki = "https://www.aviasales.com" + d.get("link", "")
    paiva = re.search(r"search_date=(\d\d)(\d\d)(\d{4})", linkki)
    reitti = re.search(r"\?t=[A-Z0-9]{2}([0-9A-Z]+)_", linkki)
    if not (paiva and reitti and d.get("return_at") and LINKKI.fullmatch(linkki)):
        return None
    meno, paluu = (dt.date.fromisoformat(d[k][:10]) for k in ("departure_at", "return_at"))
    return {"kohde": d["destination"], "hinta": round(d["price"]), "meno": meno, "paluu": paluu, "yot": (paluu - meno).days,
            "yhtio": d.get("airline", ""), "vaihdot": (d.get("transfers", 0), d.get("return_transfers", 0)),
            "reitti": re.findall(r"[A-Z]{6,}", reitti[1]), "linkki": linkki,
            "loydetty": dt.date(int(paiva[3]), int(paiva[2]), int(paiva[1]))}


def kelpaa(r, kentta, tanaan):
    if r["kohde"] not in KOHTEET or r["kohde"] == kentta:
        return False
    _, tyyppi, katto, suora, _ = KOHTEET[r["kohde"]]
    if (tanaan - r["loydetty"]).days > HINNAN_IKA or (r["meno"] - tanaan).days < 7 or max(r["vaihdot"]) > 1:
        return False
    # Hylkää reitit, joissa pitää vaihtaa lentokentältä toiselle kesken matkan
    if len(r["reitti"]) != 2 or any(len(x) != 3 * (v + 2) for x, v in zip(r["reitti"], r["vaihdot"])):
        return False
    if kentta in PIENET:
        return 1 <= r["yot"] <= 21 and (tyyppi == "kauko" or r["hinta"] <= PIENTEN_KATTO)
    if r["hinta"] > katto:
        return False
    if suora:
        return r["vaihdot"] == (0, 0) and 2 <= r["yot"] <= 14
    return r["yhtio"] not in HALPAYHTIOT and 5 <= r["yot"] <= 28


def paivat(a, b):
    return f"{a.day}.–{b.day}.{b.month}." if a.month == b.month else f"{a.day}.{a.month}.–{b.day}.{b.month}."


def main():
    token = os.environ.get("TRAVELPAYOUTS_TOKEN", "").strip()
    if not token:
        sys.exit("Salaisuus TRAVELPAYOUTS_TOKEN puuttuu.")
    nyt = dt.datetime.now(ZoneInfo("Europe/Helsinki"))
    tanaan = nyt.date()
    try:
        with open(TIEDOSTO, encoding="utf-8") as f:
            vanhat = {(x["a"], x["to"], x["p"]): x["j"] for x in json.load(f)["lennot"]}
    except (OSError, ValueError, KeyError):
        vanhat = {}

    matkat = []
    for kentta in KENTAT:
        ryhmat = collections.defaultdict(dict)
        for i in range(KUUKAUSIA):
            k = tanaan.month - 1 + i
            for d in hae(token, kentta, f"{tanaan.year + k // 12}-{k % 12 + 1:02d}"):
                r = lento(d)
                if r and kelpaa(r, kentta, tanaan):
                    aika = (r["meno"], r["paluu"])
                    if aika not in ryhmat[r["kohde"]] or r["hinta"] < ryhmat[r["kohde"]][aika]["hinta"]:
                        ryhmat[r["kohde"]][aika] = r
            time.sleep(0.3)
        for kohde, lennot in ryhmat.items():
            l = sorted(lennot.values(), key=lambda r: r["hinta"])[:4]
            to, tyyppi, katto, _, esittely = KOHTEET[kohde]
            paras = l[0]
            kaukana = KAUKANA.get(paras["reitti"][0][-3:])
            matkat.append((paras["hinta"] / katto, {
                "to": to, "a": kentta, "t": tyyppi, "p": paras["hinta"],
                "s": "Suora lento" if paras["vaihdot"] == (0, 0) else "1 vaihto",
                "y": YHTIOT.get(paras["yhtio"], paras["yhtio"]),
                "k": esittely + (f" Lento saapuu {kaukana} kentälle." if kaukana else ""),
                # Julkaisuaika säilyy, kunnes hinta muuttuu
                "j": vanhat.get((kentta, to, paras["hinta"]), f"{nyt.day}.{nyt.month}. klo {nyt:%H.%M}"),
                "d": [{"v": paivat(r["meno"], r["paluu"]), "p": r["hinta"], "l": r["linkki"]} for r in l]}))

    if len(matkat) < VAHINTAAN:
        sys.exit(f"Matkoja löytyi vain {len(matkat)}. Vanha lista jää voimaan.")
    matkat = [m for _, m in sorted(matkat, key=lambda x: x[0])]
    # Vuorotellaan Helsinki ja muut kentät
    hel, muut, tulos = [m for m in matkat if m["a"] == "HEL"], [m for m in matkat if m["a"] != "HEL"], []
    while hel or muut:
        tulos += hel[:1] + muut[:1]
        hel, muut = hel[1:], muut[1:]
    with open(TIEDOSTO, "w", encoding="utf-8") as f:
        json.dump({"paivitetty": nyt.isoformat(timespec="minutes"), "lennot": tulos}, f, ensure_ascii=False, indent=1)
    print(f"Valmis: {len(tulos)} matkaa.")


if __name__ == "__main__":
    main()
