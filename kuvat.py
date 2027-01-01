"""Piirtää some-kuvat kansioon some/ ja kirjoittaa some/kuvat.json-tiedoston, jonka robotti lukee.

Tarjouskuva: some/<lähtö>-<kohde>-<hinta>.jpg. Vertailukuva (sama kohde eri kentiltä): some/ero-<kohde>-<hinta>-<hinta2>.jpg.
Hinnat tulevat lennot.json-tiedostosta. Taustat tehdään sivuston kuvituksesta (taustat/).
"""
import datetime as dt
import json
import os
import re
import shutil
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

W, H, M = 1080, 1350, 72
KANSIO = "some"
ERO_PAIVAT = 30        # vertailtavien lentojen lähdöt enintään näin kaukana toisistaan
ERO_SUHDE, ERO_EUROT = 1.6, 45   # kalliimman on oltava vähintään näin paljon kalliimpi
IKA = 5                # vertailun hinnat enintään näin vanhoja (päivää)
TAMA = dt.datetime.now(ZoneInfo("Europe/Helsinki")).date()


def fontti(nimi, koko):
    return ImageFont.truetype(f"fontit/{nimi}.ttf", koko)


def euro(n):
    return f"{n:,}".replace(",", "\u00a0") + " €"


def haku(d):
    """Varauslinkistä menopäivä ja päivä, jona hinta löytyi."""
    m = re.search(r"/search/[A-Z]{3}(\d\d)(\d\d)", d["l"])
    s = re.search(r"search_date=(\d\d)(\d\d)(\d{4})", d["l"])
    if not m or not s:
        return None
    meno = dt.date(TAMA.year, int(m[2]), int(m[1]))
    if meno < TAMA:
        meno = meno.replace(year=TAMA.year + 1)
    return meno, dt.date(int(s[3]), int(s[2]), int(s[1]))


class Kuva:
    def __init__(self, kohde, varit):
        ylä, self.vari = varit[kohde]
        self.k = Image.new("RGB", (W, H), ylä)
        self.k.paste(Image.open(f"taustat/{kohde}.png").convert("RGB"), (0, H - 567))
        self.d = ImageDraw.Draw(self.k)
        # merkki: sama ympyrä ja hintakäyrä kuin sivustolla
        r = 27
        x, y = M + r, 76 + r
        iso = Image.new("RGB", (r * 8 + 24, r * 8 + 24), ylä)
        p = ImageDraw.Draw(iso)
        c = iso.width / 2
        if self.vari == "#ffffff":
            p.ellipse([0, 0, iso.width - 1, iso.width - 1], fill="#ffffff")
        p.ellipse([c - r * 4, c - r * 4, c + r * 4, c + r * 4], fill="#0d2f38")
        u = r * 8 / 46
        pist = [(c + (a - 23) * u, c + (b - 23) * u) for a, b in ((8, 15), (17, 20), (24, 17), (31, 29), (37, 32))]
        p.line(pist, fill="#a5dcec", width=int(4 * u), joint="curve")
        q = pist[-1]
        p.ellipse([q[0] - 4.5 * u, q[1] - 4.5 * u, q[0] + 4.5 * u, q[1] + 4.5 * u], fill="#d4301a")
        iso = iso.resize((r * 2 + 6, r * 2 + 6), Image.LANCZOS)
        self.k.paste(iso, (x - r - 3, y - r - 3))
        self.t(M + 2 * r + 16, y, "Lähtöhinta", "otsikko", 42, anchor="lm")

    def t(self, x, y, s, f, koko, leveys=None, **k):
        """Teksti, joka pienenee tarvittaessa annettuun leveyteen."""
        while leveys and koko > 24 and self.d.textlength(s, fontti(f, koko)) > leveys:
            koko -= 2
        self.d.text((x, y), s, font=fontti(f, koko), fill=k.pop("fill", self.vari), **k)
        return koko

    def talleta(self, nimi):
        self.k.save(f"{KANSIO}/{nimi}.jpg", quality=88, optimize=True)


def tarjous(j, x, varit):
    kohde = j["kohteet"][x["to"]][0]
    d = x["d"][0]
    k = Kuva(kohde, varit)
    k.t(M, 262, j["kentat"][x["a"]][0], "otsikko", 58, anchor="ls")
    k.t(M, 372, x["to"], "otsikko", 112, W - 2 * M, anchor="ls")
    k.t(M, 622, euro(x["p"]), "otsikko", 250, W - 2 * M, anchor="ls")
    k.t(M, 700, f"Meno-paluu {d['v']}", "otsikko", 50, W - 2 * M, anchor="ls")
    k.t(M, 758, d.get("s", x["s"]), "teksti", 42, anchor="ls")
    k.talleta(f"{j['kentat'][x['a']][1]}-{kohde}-{x['p']}")


def erot(j):
    """Kohteet, joihin pääsee suunnilleen samaan aikaan selvästi halvemmalla muualta kuin Helsingistä tai päinvastoin."""
    reitit = {}
    for x in j["lennot"]:
        for d in x["d"]:
            h = haku(d)
            if h and (TAMA - h[1]).days <= IKA and h[0] > TAMA + dt.timedelta(days=5):
                reitit.setdefault(x["to"], {}).setdefault(x["a"], []).append((d["p"], h[0], d["v"], d.get("s", x["s"])))
    ulos = []
    for to, r in reitit.items():
        if "HEL" not in r:
            continue
        paras = None
        for a in r:
            if a in ("HEL", "LLA", "UME", "SFT", "KRN"):
                continue
            for o in r[a]:
                lahella = [q for q in r["HEL"] if abs((q[1] - o[1]).days) <= ERO_PAIVAT]
                if not lahella:
                    continue
                hel = min(lahella)
                (pa, p), (ka, c) = sorted([(a, o), ("HEL", hel)], key=lambda z: z[1][0])
                if c[0] >= p[0] * ERO_SUHDE and c[0] - p[0] >= ERO_EUROT:
                    e = {"to": to, "a": pa, "p": p[0], "v": p[2], "s": p[3], "a2": ka, "p2": c[0], "v2": c[2], "s2": c[3]}
                    # kotimaan kenttä kiinnostaa enemmän kuin Tukholma tai Tallinna
                    e["pisteet"] = round((c[0] - p[0]) / c[0] + (.25 if pa in ("TMP", "TKU", "OUL", "RVN") else 0), 3)
                    if not paras or e["pisteet"] > paras["pisteet"]:
                        paras = e
        if paras:
            ulos.append(paras)
    return sorted(ulos, key=lambda e: -e["pisteet"])


def vertailu(j, e, varit):
    kohde, _, nimi = j["kohteet"][e["to"]][:3]
    k = Kuva(kohde, varit)
    k.t(M, 262, f"Sama {nimi.split(',')[0]},", "otsikko", 84, W - 2 * M, anchor="ls")
    k.t(M, 352, "eri lähtökenttä", "otsikko", 84, W - 2 * M, anchor="ls")
    for y, a, p, v, s, halpa in ((410, e["a"], e["p"], e["v"], e["s"], 1), (586, e["a2"], e["p2"], e["v2"], e["s2"], 0)):
        k.d.rounded_rectangle([M, y, W - M, y + 156], 24, fill="#ffffff")
        k.t(M + 36, y + 68, j["kentat"][a][0], "otsikko", 52, 520, fill="#0d2f38", anchor="ls")
        k.t(M + 36, y + 120, f"{v} {s.lower()}", "teksti", 34, 520, fill="#3f5a62", anchor="ls")
        k.t(W - M - 36, y + 80, euro(p), "otsikko", 104, 330, fill="#d4301a" if halpa else "#0d2f38", anchor="rm")
    k.talleta(f"ero-{kohde}-{e['p']}-{e['p2']}")


def main():
    j = json.load(open("lennot.json"))
    varit = json.load(open("taustat/varit.json"))
    shutil.rmtree(KANSIO, ignore_errors=True)
    os.makedirs(KANSIO)
    n = 0
    for x in j["lennot"]:
        kohde, hyva = j["kohteet"][x["to"]][:2]
        h = haku(x["d"][0])
        if kohde in varit and h and x["p"] <= hyva * 1.15 and (TAMA - h[1]).days <= 5:
            tarjous(j, x, varit)
            n += 1
    e = [x for x in erot(j) if j["kohteet"][x["to"]][0] in varit][:20]
    for x in e:
        vertailu(j, x, varit)
    json.dump({"paivitetty": j["paivitetty"], "erot": e}, open(f"{KANSIO}/kuvat.json", "w"), ensure_ascii=False, indent=1)
    print(f"{n} tarjouskuvaa, {len(e)} vertailua")


if __name__ == "__main__":
    main()
