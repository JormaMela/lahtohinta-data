"""Artikkelien some-kuvat: kohde, otsikkorivit ja hinnat. Kirjoittaa kansioon artikkelit/."""
import json, os
from kuvat import Kuva, W, M
V = json.load(open("taustat/varit.json")); os.makedirs("artikkelit", exist_ok=True)
def piirra(nimi, kohde, otsikko, rivit, alaviite):
    k = Kuva(kohde, V)
    for i, o in enumerate(otsikko): k.t(M, 246 + i * 84, o, "otsikko", 78, W - 2 * M, anchor="ls")
    y = 246 + len(otsikko) * 84 - 46
    for i, (a, s, h) in enumerate(rivit):
        k.d.rounded_rectangle([M, y, W - M, y + 124], 22, fill="#ffffff")
        k.t(M + 34, y + 55, a, "otsikko", 46, 560, fill="#0d2f38", anchor="ls"); k.t(M + 34, y + 99, s, "teksti", 30, 590, fill="#3f5a62", anchor="ls")
        k.t(W - M - 34, y + 64, h, "otsikko", 84, 320, fill="#d4301a" if i == 0 else "#0d2f38", anchor="rm"); y += 138
    k.t(M, y + 34, alaviite, "teksti", 30, W - 2 * M, anchor="ls"); k.k.save(f"artikkelit/{nimi}.jpg", quality=90, optimize=True)
piirra("lennot-bangkok-pattaya", "bangkok", ["Bangkokiin Helsinki", "voittaa naapurit"], [("Helsingistä", "2.–16.11., lento", "615 €"), ("Tallinnasta", "samat päivät, lento 693 € + laiva", "733 €"), ("Tukholmasta", "samat päivät, 645 € + siirtymä", "733 €")], "Meno-paluu yhdelle, hinnat 1.1.2027")
piirra("lennot-new-york-miami", "new-york", ["New Yorkiin halvemmalla", "naapurimaasta"], [("Tallinnasta", "14.–21.4., lento 460 € + laiva", "500 €"), ("Tukholmasta", "samat päivät, 432 € + siirtymä", "520 €"), ("Helsingistä", "samat päivät, lento", "616 €")], "Meno-paluu yhdelle, hinnat 1.1.2027")
piirra("kaukolennot-pohjoisesta", "miami", ["Oulusta Miamiin:", "kolme reittiä"], [("Juna, laiva, Tallinna", "6.–20.4., siirtymät mukana", "638 €"), ("Juna ja Helsinki", "samat päivät, juna mukana", "776 €"), ("Oulun kentältä", "samat päivät, erilliset liput", "896 €")], "Meno-paluu yhdelle, hinnat 1.1.2027")
