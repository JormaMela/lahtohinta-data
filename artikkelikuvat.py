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
H = "Lentojen meno-paluuhinnat yhdelle, 1.1.2027"
piirra("lennot-bangkok-pattaya", "bangkok", ["Mistä halvimmalla", "Bangkokiin?"], [("Helsingistä", "2.–16. marraskuuta", "615 €"), ("Tukholmasta", "samat päivät", "645 €"), ("Tallinnasta", "samat päivät", "693 €")], H)
piirra("lennot-new-york-miami", "miami", ["Miamiin halvemmalla", "naapurimaasta"], [("Tukholmasta", "6.–20. huhtikuuta", "483 €"), ("Tallinnasta", "samat päivät", "538 €"), ("Helsingistä", "samat päivät", "716 €")], H)
piirra("kaukolennot-pohjoisesta", "new-york", ["Pohjoisesta", "New Yorkiin"], [("Luulajasta", "14.–21. huhtikuuta", "569 €"), ("Rovaniemeltä", "samat päivät, erilliset liput", "848 €"), ("Oulusta", "samat päivät", "880 €")], H)
piirra("lennot-italiaan", "rooma", ["Mistä halvimmalla", "Roomaan?"], [("Tukholmasta", "8.–15. toukokuuta, suora", "182 €"), ("Tallinnasta", "samat päivät, erilliset liput", "220 €"), ("Helsingistä", "samat päivät, suora", "280 €")], H)
