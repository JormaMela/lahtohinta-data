# Hakee Sembon lento+hotelli-paketit Adtractionin tuotesyötteestä ja tallentaa ne tiedostoon paketit.json.
# Syöte päivittyy kerran päivässä. Hinta on yhdeltä hengeltä, kun kaksi aikuista matkustaa yhdessä.
import datetime, json, re, sys, urllib.request, xml.etree.ElementTree as ET
SYOTE = "https://adtraction.com/productfeed.htm?type=feed&format=XML&encoding=UTF8&epi=0&zip=0&cdelim=tab&tdelim=singlequote&sd=0&flat=0&apid=1970764006&asid=2147549337&gsh=1&pfid=3420"
VAHINTAAN = 15        # jos kelvollisia paketteja on vähemmän, vanha lista jätetään ennalleen
YHDEN_YON_KATTO = 220 # euroa: yhden yön matkoista näytetään vain edulliset
# Syötteen nimi: (näytettävä nimi, tyyppi, osoitteessa vaadittu sana, kohteen lentokentät).
# Vain nämä julkaistaan. Mukana ei ole kokonaisia maita, ja osoitteen tarkistus pudottaa väärään paikkaan vievät linkit.
K, R, T, M = "kaupunki", "ranta", "talvi", "kauko"
KOHTEET = {
 "Gran Canaria": ("Gran Canaria", R, "gran-canaria", "LPA"), "Playa de Palma": ("Playa de Palma, Mallorca", R, "playa-de-palma", "PMI"),
 "Billund": ("Billund", K, "billund", "BLL"), "Rooma": ("Rooma", K, "rooma", "FCO CIA"), "Pariisi": ("Pariisi", K, "pariisi", "CDG ORY BVA"),
 "Ateena": ("Ateena", K, "ateena", "ATH"), "Berliini": ("Berliini", K, "berliini", "BER"), "Göteborg": ("Göteborg", K, "goteborg", "GOT"),
 "Phuket": ("Phuket", M, "phuket", "HKT"), "New York City": ("New York", M, "new-york", "JFK EWR LGA"), "Lontoo": ("Lontoo", K, "lontoo", "LHR LGW STN LTN LCY SEN"),
 "Arona": ("Arona, Teneriffa", R, "arona", "TFS TFN"), "Oslo": ("Oslo", K, "oslo", "OSL TRF"), "Dubrovnik": ("Dubrovnik", R, "dubrovnik", "DBV"),
 "Porto": ("Porto", K, "porto", "OPO"), "Wien": ("Wien", K, "wien", "VIE BTS"), "Gdansk": ("Gdańsk", K, "gdansk", "GDN"), "Protaras": ("Protaras", R, "protaras", "LCA PFO"),
 "Agadir": ("Agadir", R, "agadir", "AGA"), "Barcelona": ("Barcelona", K, "barcelona", "BCN GRO REU"), "Kusadasi": ("Kuşadası", R, "kusadasi", "ADB"),
 "Milano": ("Milano", K, "milano", "MXP LIN BGY"), "Marseille": ("Marseille", K, "marseille", "MRS"), "Rodos": ("Rodos", R, "rhodos", "RHO"),
 "Tukholma": ("Tukholma", K, "tukholma", "ARN BMA NYO"), "Krabi": ("Krabi", M, "krabi", "KBV"), "Las Vegas": ("Las Vegas", M, "las-vegas", "LAS"),
 "Edinburgh": ("Edinburgh", K, "edinburgh", "EDI"), "Puerto de la Cruz": ("Puerto de la Cruz, Teneriffa", R, "puerto-de-la-cruz", "TFS TFN"),
 "Split": ("Split", R, "split", "SPU"), "Funchal": ("Funchal, Madeira", R, "funchal", "FNC"), "Salzburg": ("Salzburg", K, "salzburg", "SZG"),
 "Krakova": ("Krakova", K, "krakova", "KRK KTW"), "Marrakech": ("Marrakech", K, "marrakech", "RAK"), "Madrid": ("Madrid", K, "madrid", "MAD"),
 "Kööpenhamina": ("Kööpenhamina", K, "koopenhamina", "CPH"), "Italian Alps": ("Senales, Alpit", T, "senales", "VRN INN BZO"), "Cannes": ("Cannes", R, "cannes", "NCE"),
 "Korfu": ("Korfu", R, "korfu", "CFU"), "Hampuri": ("Hampuri", K, "hamburg", "HAM"), "Malmö": ("Malmö", K, "malmo", "MMX CPH"), "Koh Samui": ("Koh Samui", M, "koh-samui", "USM"),
 "Miami": ("Miami", M, "miami", "MIA FLL"), "Glasgow": ("Glasgow", K, "glasgow", "GLA"), "Las Palmas de Gran Canaria": ("Las Palmas, Gran Canaria", R, "las-palmas", "LPA"),
 "Bergen": ("Bergen", K, "bergen", "BGO"), "Zadar": ("Zadar", R, "zadar", "ZAD"), "Zell am See": ("Zell am See", T, "zell-am-see", "SZG"),
 "Kolobrzeg": ("Kołobrzeg", R, "kolobrzeg", ""), "Fuengirola": ("Fuengirola", R, "fuengirola", "AGP"), "Aarhus": ("Aarhus", K, "aarhus", "AAR BLL"),
 "Cinque Terre ympäristöineen": ("Cinque Terre", R, "cinque-terre", "PSA GOA"), "Antibes": ("Antibes", R, "antibes", "NCE"), "Kos": ("Kos", R, "kos-", "KGS"),
 "München": ("München", K, "munchen", "MUC"), "Takua Pa": ("Khao Lak", M, "khao-lak", "HKT"), "Orlando": ("Orlando", M, "orlando", "MCO SFB"),
 "Puerto Rico": ("Puerto Rico, Gran Canaria", R, "puerto-rico-gran-canaria", "LPA"), "Poreč": ("Poreč", R, "porec", "PUY"), "Kitzbuehel": ("Kitzbühel", T, "kitzbuhel", "INN SZG"),
 "Sopot": ("Sopot", R, "sopot", "GDN"), "Salou": ("Salou", R, "salou", "REU BCN"), "Praha": ("Praha", K, "praha", "PRG"), "Budapest": ("Budapest", K, "budapest", "BUD"),
 "Lissabon": ("Lissabon", K, "lissabon", "LIS"), "Amsterdam": ("Amsterdam", K, "amsterdam", "AMS"), "Dublin": ("Dublin", K, "dublin", "DUB"), "Venetsia": ("Venetsia", K, "venetsia", "VCE TSF"),
 "Firenze": ("Firenze", K, "firenze", "FLR PSA"), "Napoli": ("Napoli", K, "napoli", "NAP"), "Nizza": ("Nizza", R, "nizza", "NCE"), "Malaga": ("Malaga", R, "malaga", "AGP"),
 "Alicante": ("Alicante", R, "alicante", "ALC"), "Benidorm": ("Benidorm", R, "benidorm", "ALC"), "Torremolinos": ("Torremolinos", R, "torremolinos", "AGP"), "Valencia": ("Valencia", K, "valencia", "VLC"),
 "Dubai": ("Dubai", M, "dubai", "DXB DWC"), "Bangkok": ("Bangkok", M, "bangkok", "BKK DMK"), "Riika": ("Riika", K, "riika", "RIX"), "Istanbul": ("Istanbul", K, "istanbul", "IST SAW"),
 "Alanya": ("Alanya", R, "alanya", "AYT GZP"), "Antalya": ("Antalya", R, "antalya", "AYT"), "Side": ("Side", R, "side", "AYT"), "Playa del Inglés": ("Playa del Inglés, Gran Canaria", R, "playa-del-ingles", "LPA"),
}
MAAT = {"espanja": "Espanja", "kanariansaaret": "Espanja", "italia": "Italia", "tanska": "Tanska", "kreikka": "Kreikka", "saksa": "Saksa", "ranska": "Ranska", "norja": "Norja", "ruotsi": "Ruotsi",
 "itavalta": "Itävalta", "puola": "Puola", "kypros": "Kypros", "marokko": "Marokko", "turkki": "Turkki", "thaimaa": "Thaimaa", "yhdysvallat": "Yhdysvallat", "britannia": "Iso-Britannia", "portugali": "Portugali",
 "kroatia": "Kroatia", "tsekki": "Tšekki", "unkari": "Unkari", "alankomaat": "Alankomaat", "hollanti": "Alankomaat", "irlanti": "Irlanti", "latvia": "Latvia", "malta": "Malta", "arabiemiirikunnat": "Arabiemiirikunnat"}
RUOKA = {"RO": "ei aterioita", "BB": "aamiainen", "HB": "puolihoito", "FB": "täysihoito", "AI": "all inclusive"}


def lue(xml, tanaan):
    ulos, pois = [], []
    for item in ET.fromstring(xml).iter("item"):
        d = {c.tag.split("}")[-1]: (c.text or "").strip() for c in item}
        nimi = d.get("title", "")
        try:
            if nimi not in KOHTEET:
                raise ValueError("ei listalla")
            nakyva, tyyppi, sana, kentat = KOHTEET[nimi]
            linkki = d["link"]
            m = re.fullmatch(r"https://do\.sembo\.fi/t/t\?[^\s\"'<>]+&url=https://www\.sembo\.fi/matkakohde/([a-z0-9-]+)\?airport=HEL[^\s\"'<>]*", linkki)
            if not m:
                raise ValueError("outo linkki")
            polku = m[1]
            if sana not in polku:
                raise ValueError("linkki vie muualle: " + polku)
            if d.get("availability") not in ("in_stock", "in stock"):
                raise ValueError("loppu")
            h = re.fullmatch(r"(\d+(?:\.\d+)?) EUR", d.get("sale_price") or d["price"])
            hinta = int(float(h[1]) + 0.999)   # ylöspäin, ettei näytetty hinta ole todellista halvempi
            lahto = datetime.date.fromisoformat(d["custom_label_0"])
            yot = int(d["custom_label_1"])
            if lahto <= tanaan or not 1 <= yot <= 21 or not 20 <= hinta <= 3000:
                raise ValueError("päivä, yöt tai hinta")
            if yot == 1 and hinta > YHDEN_YON_KATTO:
                raise ValueError("yksi yö, kallis")
            r = re.fullmatch(r"HEL-([A-Z]{3})", d.get("custom_label_3", ""))
            haettu = re.search(r"haettu (\d\d)/(\d\d)/(\d{4})", d.get("custom_label_4", ""))
            if "2 yhdessä matkustavalle" not in d.get("custom_label_4", ""):
                raise ValueError("hinta ei ole kahden matkustajan mukaan")
            slug = re.sub(r"[^a-z0-9]+", "-", sana).strip("-")
            ulos.append({"to": nakyva, "maa": MAAT.get(polku.split("-")[-1], ""), "t": tyyppi, "p": hinta, "v": lahto.isoformat(), "y": yot,
                "r": RUOKA.get(d.get("custom_label_2", ""), ""), "s": "suora lento" if r and r[1] in kentat.split() else "lento vaihdolla" if r and kentat else "",
                "h": f"{int(haettu[1])}.{int(haettu[2])}." if haettu else "", "l": linkki.replace("&url=", f"&epi=paketti-{slug}&url=", 1)})
        except (ValueError, KeyError, TypeError) as e:
            pois.append(f"{nimi}: {e}")
    return sorted(ulos, key=lambda x: x["p"]), pois


if __name__ == "__main__":
    xml = urllib.request.urlopen(urllib.request.Request(SYOTE, headers={"User-Agent": "Lahtohinta/1.0 (+https://www.lahtohinta.site)"}), timeout=90).read()
    lista, pois = lue(xml, datetime.date.today())
    print(len(lista), "pakettia\nPois:\n" + "\n".join(pois))
    if len(lista) < VAHINTAAN:
        sys.exit("Liian vähän paketteja, vanha lista jää voimaan")
    with open("paketit.json", "w") as f:
        json.dump({"paivitetty": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"), "paketit": lista}, f, ensure_ascii=False, indent=0)
