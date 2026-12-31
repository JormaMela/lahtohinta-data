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
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

API = os.environ.get("LENTO_API", "https://api.travelpayouts.com") + "/aviasales/v3/prices_for_dates"
TIEDOSTO = "lennot.json"
# Lähtökenttä: (muoto "mistä", osoitteen alku sivustolla)
KENTAT = {"HEL": ("Helsingistä", "helsinki"), "TLL": ("Tallinnasta", "tallinna"), "STO": ("Tukholmasta", "tukholma"),
          "TMP": ("Tampereelta", "tampere"), "TKU": ("Turusta", "turku"), "OUL": ("Oulusta", "oulu"),
          "RVN": ("Rovaniemeltä", "rovaniemi"),
          "LLA": ("Luulajasta", "luulaja"), "UME": ("Uumajasta", "uumaja"), "SFT": ("Skellefteåsta", "skelleftea"),
          "KRN": ("Kiirunasta", "kiiruna")}
EI_KAUPUNKEJA = {"STO"}  # näiltä kentiltä haetaan vain kaukolennot ja rannat
KUUKAUSIA = 9
HINNAN_IKA = 10       # päivää: vanhempia hintoja ei julkaista
EUROOPAN_KATTO = 200  # euroa: Euroopan kaupungit Helsingistä ja Tallinnasta, vaikka kohteen hyvä hinta olisi alempi
RANTOJEN_KATTO = 260  # euroa: rantakohteet Helsingistä ja Tallinnasta. Rannalle ei pääse Suomesta kaupunkilomien hinnalla.
KAUKOJEN_VARA = 1.1   # kaukolennon hinta saa ylittää hyvän hinnan tämän verran Helsingistä ja Tallinnasta
KAUKORANTA = {"BKK", "HKT", "KBV", "USM", "DPS"}  # näille sallitaan neljänneksen kalliimpi hinta Helsingistä ja Tallinnasta
VAIHTO_TUNNIT = 12    # tuntia: Euroopan vaihdollisen lennon pisin kesto suuntaansa
RANTA_TUNNIT = 18     # tuntia: sama raja rannoille
VAHINTAAN = 5         # jos matkoja löytyy vähemmän, vanha tiedosto jää voimaan
PIENTEN_KATTO = 300   # euroa: Euroopan lennot pieniltä kentiltä
RUOTSIN_KATTO = 230   # euroa: Euroopan lennot Pohjois-Ruotsista. Kalliimmalla sinne ei kannata lähteä.

# Kohde: (muoto "mihin", tyyppi, hyvä hinta euroina, 1 = vain suorat lennot, esittely)
# Hyvä hinta määrää järjestyksen listassa. Kaukolennoilla se on myös hintakatto.
KOHTEET = {
'LON':('Lontooseen','kaupunki',60,0,'Pubeja, museoita ja musikaaleja.'),
'STO':('Tukholmaan','kaupunki',70,1,'Saaristoa, designia ja kahviloita lyhyen lennon päässä.'),
'WAW':('Varsovaan','kaupunki',70,0,'Jälleenrakennettu vanhakaupunki ja edullisia ravintoloita.'),
'MIL':('Milanoon','kaupunki',80,0,'Muotia, aperitivoja ja mahtava tuomiokirkko.'),
'RIX':('Riikaan','kaupunki',95,1,'Jugendtaloja, kauppahalleja ja leppoisa vanhakaupunki.'),
'GDN':('Gdańskiin','kaupunki',50,0,'Hansakaupungin värikkäitä taloja meren äärellä.'),
'VIE':('Wieniin','kaupunki',120,0,'Kahvilakulttuuria, palatseja ja klassista musiikkia.'),
'BRU':('Brysseliin','kaupunki',120,0,'Vohveleita, suklaata ja art nouveauta.'),
'OSL':('Osloon','kaupunki',90,0,'Vuono, saunat ja museot kävelymatkan päässä.'),
'ROM':('Roomaan','kaupunki',75,0,'Antiikkia joka kulmalla ja pastaa joka aterialla.'),
'KRK':('Krakovaan','kaupunki',70,0,'Keskiaikainen vanhakaupunki ja pierogeja pikkurahalla.'),
'BUD':('Budapestiin','kaupunki',60,0,'Kylpylöitä, raunioravintoloita ja Tonavan maisemat.'),
'VNO':('Vilnaan','kaupunki',40,0,'Barokkikirkkoja ja rento Užupisin taiteilijakortteli.'),
'VCE':('Venetsiaan','kaupunki',95,0,'Kanaaleja, siltoja ja aamuja ilman ruuhkaa.'),
'DUB':('Dubliniin','kaupunki',100,0,'Livemusiikkia pubeissa ja rannikkoa lyhyen matkan päässä.'),
'BCN':('Barcelonaan','kaupunki',100,0,'Gaudín taloja, tapaksia ja kaupunkiranta.'),
'ALC':('Alicanteen','ranta',145,0,'Hiekkarantaa, linnoitus ja Costa Blancan valoa.'),
'AYT':('Antalyaan','ranta',150,0,'Vanha satama, vesiputouksia ja Taurusvuorten maisemat.'),
'BKK':('Bangkokiin','kauko',620,0,'Katuruokaa, kultaisia temppeleitä ja lämpöä.'),
'SIN':('Singaporeen','kauko',600,0,'Ruokakojuja, puutarhoja ja pilvenpiirtäjiä.'),
'SEL':('Souliin','kauko',620,0,'Palatseja, iltatoreja ja korealaista grilliruokaa.'),
'DPS':('Balille','kauko',680,0,'Riisiterasseja, temppeleitä ja surffirantoja.'),
'HKT':('Phuketiin','kauko',650,0,'Saarihyppelyä, rantoja ja thaimaalaista ruokaa.'),
'TYO':('Tokioon','kauko',670,0,'Neonvaloja, temppeleitä ja ramenia yömyöhään.'),
'NYC':('New Yorkiin','kauko',480,0,'Museoita, puistoja ja kortteleita, jotka tunnistaa elokuvista.'),
}
KOHTEET.update({
'PAR':('Pariisiin','kaupunki',150,0,'Leipomoita, bulevardeja ja museoita koko viikonlopuksi.'),
'DXB':('Dubaihin','kauko',400,0,'Aavikkoa, rantoja ja maailman korkein rakennus.'),
'HEL':('Helsinkiin','kaupunki',80,1,'Merellinen pääkaupunki, saunoja ja designkortteleita.'),
})

KOHTEET.update({
'BER':('Berliiniin','kaupunki',90,0,'Galleriat, kirpputorit ja yöelämä, joka jatkuu aamuun.'),
'PRG':('Prahaan','kaupunki',90,0,'Kaarlensilta, linna ja tuoppi tšekkiläistä olutta.'),
'CPH':('Kööpenhaminaan','kaupunki',70,0,'Pyöräkaupunki, kanavia ja herkkuja joka korttelissa.'),
'HAM':('Hampuriin','kaupunki',90,0,'Satamakaupunki, tiilikortteleita ja musiikkia.'),
'MUC':('Müncheniin','kaupunki',110,0,'Oluttupia, puistoja ja Alpit päiväretken päässä.'),
'FRA':('Frankfurtiin','kaupunki',100,0,'Pilvenpiirtäjiä, museoita ja omenaviiniä.'),
'CGN':('Kölniin','kaupunki',90,0,'Valtava tuomiokirkko ja iltakävely Reinin rannalla.'),
'DUS':('Düsseldorfiin','kaupunki',100,0,'Rantakatuja, ostoksia ja taidemuseoita.'),
'AMS':('Amsterdamiin','kaupunki',110,0,'Kanavia, museoita ja kapeita kauppiastaloja.'),
'EDI':('Edinburghiin','kaupunki',120,0,'Linna kalliolla, mukulakivikatuja ja viskiä.'),
'SOF':('Sofiaan','kaupunki',90,0,'Vuoristo kaupungin laidalla ja edullisia ravintoloita.'),
'BUH':('Bukarestiin','kaupunki',100,0,'Belle époque -taloja, puistoja ja jättimäinen parlamenttitalo.'),
'BEG':('Belgradiin','kaupunki',110,0,'Linnoitus kahden joen kohdassa ja eloisia iltoja.'),
'TIA':('Tiranaan','kaupunki',100,0,'Värikkäitä taloja, kahviloita ja vuoret vieressä.'),
'MAD':('Madridiin','kaupunki',120,0,'Tapasbaareja, Prado ja pitkiä iltoja.'),
'SVQ':('Sevillaan','kaupunki',130,0,'Flamencoa, appelsiinipuita ja maurilainen palatsi.'),
'LIS':('Lissaboniin','kaupunki',130,0,'Keltaisia ratikoita, näköalapaikkoja ja kermaleivoksia.'),
'ATH':('Ateenaan','kaupunki',120,0,'Akropolis, tavernoja ja lautat saarille.'),
'IST':('Istanbuliin','kaupunki',120,0,'Basaareja, moskeijoita ja lauttoja kahden maanosan välillä.'),
'PSA':('Pisaan','kaupunki',110,0,'Kalteva torni ja nopea juna Firenzeen.'),
'RAK':('Marrakechiin','kaupunki',140,0,'Medinan kujia, mausteita ja vuoret taustalla.'),
'NCE':('Nizzaan','ranta',130,0,'Rantabulevardi, vanhakaupunki ja Rivieran kylät.'),
'AGP':('Malagaan','ranta',120,0,'Aurinkorannikkoa, tapaksia ja Picasson kotikaupunki.'),
'VLC':('Valenciaan','ranta',120,0,'Kaupunkiranta, paellaa ja tieteen kaupunki.'),
'MLA':('Maltalle','ranta',110,0,'Muurien ympäröimä Valletta ja kirkkaita uimapaikkoja.'),
'LCA':('Larnacaan','ranta',130,0,'Kyproksen rantoja ja rento rantakatu.'),
'TCI':('Teneriffalle','ranta',160,0,'Teiden tulivuori, vaellusreittejä ja rantoja läpi talven.'),
'SSH':('Sharm el-Sheikhiin','ranta',160,0,'Punaisenmeren koralliriuttoja ja talviaurinkoa.'),
})

KOHTEET.update({
'LAX':('Los Angelesiin','kauko',560,0,'Tyynenmeren rantoja, studioita ja palmujen reunustamia katuja.'),
'SFO':('San Franciscoon','kauko',600,0,'Jyrkkiä katuja, raitiovaunuja ja Golden Gate.'),
'MIA':('Miamiin','kauko',530,0,'Art deco -taloja, rantaa ja lämpöä keskellä talvea.'),
'CHI':('Chicagoon','kauko',520,0,'Arkkitehtuuria, bluesia ja Michiganjärven ranta.'),
'YTO':('Torontoon','kauko',520,0,'Kaupunginosia joka makuun ja Niagaran putoukset lähellä.'),
'MEX':('Mexico Cityyn','kauko',700,0,'Tacoja, muraaleja ja muinaisia pyramideja.'),
'HKG':('Hongkongiin','kauko',600,0,'Pilvenpiirtäjiä, dim sumia ja vaelluspolkuja.'),
'SHA':('Shanghaihin','kauko',580,0,'Futuristinen siluetti ja vanhoja kujia.'),
'SGN':('Ho Chi Minh Cityyn','kauko',650,0,'Skoottereita, katukeittiöitä ja vahvaa kahvia.'),
'KUL':('Kuala Lumpuriin','kauko',620,0,'Kaksoistornit, ruokakojuja ja sademetsää kaupungin laidalla.'),
'DEL':('Delhiin','kauko',520,0,'Mogulien muistomerkkejä, basaareja ja mausteita.'),
'CPT':('Kapkaupunkiin','kauko',750,0,'Pöytävuori, viinitiloja ja kahden valtameren maisemat.'),
})

# Rantakohteet
KOHTEET.update({
'LPA':('Gran Canarialle','ranta',180,0,'Dyynejä, vuoristokyliä ja lämpöä keskellä talvea.'),
'ACE':('Lanzarotelle','ranta',180,0,'Laavakenttiä, valkoisia kyliä ja tuulisia rantoja.'),
'FUE':('Fuerteventuralle','ranta',180,0,'Pitkiä hiekkarantoja ja hyvät purjelautailutuulet.'),
'PMI':('Mallorcalle','ranta',110,0,'Vuoria, poukamia ja Palman komea katedraali.'),
'FAO':('Faroon','ranta',130,0,'Algarven kallioiset rannat ja grillattua kalaa.'),
'FNC':('Madeiralle','ranta',190,0,'Kukkivia puutarhoja, levadareittejä ja jyrkkiä rinteitä.'),
'HRG':('Hurghadaan','ranta',160,0,'Punaisenmeren riuttoja ja lämmintä myös talvella.'),
'CHQ':('Kreetan Haniaan','ranta',150,0,'Venetsialainen satama, laguuneja ja tavernoja.'),
'HER':('Kreetan Heraklioniin','ranta',150,0,'Knossoksen palatsi ja pohjoisrannikon hiekkarannat.'),
'RHO':('Rodokselle','ranta',150,0,'Ritarien vanhakaupunki ja aurinkoinen itärannikko.'),
'SPU':('Splitiin','ranta',130,0,'Roomalaisen keisarin palatsi ja lautat Adrianmeren saarille.'),
'AGA':('Agadiriin','ranta',140,0,'Leveä hiekkaranta Atlantilla ja leuto talvi.'),
'PFO':('Pafokseen','ranta',140,0,'Rantoja, mosaiikkeja ja Afroditen kallio.'),
'KBV':('Krabille','kauko',680,0,'Kalkkikivikallioita, saariretkiä ja iltatoreja.'),
'USM':('Koh Samuille','kauko',750,0,'Palmurantoja, vesiputouksia ja rento saaritunnelma.'),
})

KOHTEET.update({
'NAP':('Napoliin','kaupunki',120,0,'Pizzaa, vilkkaita kujia ja Vesuvius taustalla.'),
'BTS':('Bratislavaan','kaupunki',110,0,'Linna Tonavan yllä ja pieni, helposti käveltävä vanhakaupunki.'),
'PRN':('Pristinaan','kaupunki',120,0,'Kahvilakulttuuria ja edullisia ravintoloita Kosovon pääkaupungissa.'),
'GLA':('Glasgow’hun','kaupunki',120,0,'Livemusiikkia, taidemuseoita ja Ylämaat lähellä.'),
'PLQ':('Palangaan','ranta',120,0,'Dyynejä, mäntymetsää ja pitkä laituri Itämeren rannalla.'),
'BOD':('Bordeaux’hon','kaupunki',150,0,'Viinitiloja, vaaleita kivitaloja ja Garonnen rantakatu.'),
'TBS':('Tbilisiin','kaupunki',210,0,'Rikkikylpylöitä, puuparvekkeita ja georgialaista ruokaa.'),
'ZRH':('Zürichiin','kaupunki',150,0,'Järvi, vanhakaupunki ja Alpit junamatkan päässä.'),
'KUN':('Kaunasiin','kaupunki',70,0,'Modernismin arkkitehtuuria, linna ja kahden joen kohtauspaikka.'),
'LUX':('Luxemburgiin','kaupunki',150,0,'Linnoituksia, syviä jokilaaksoja ja vanhakaupunki.'),
'DBV':('Dubrovnikiin','ranta',160,0,'Muurien ympäröimä vanhakaupunki ja kirkas Adrianmeri.'),
'PMO':('Palermoon','ranta',140,0,'Katuruokaa, normannipalatseja ja Mondellon hiekkaranta.'),
'GVA':('Geneveen','kaupunki',160,0,'Järven suihkulähde, Alppien maisemat ja hiihtokeskukset lähellä.'),
'SZG':('Salzburgiin','kaupunki',160,0,'Mozartin kotikaupunki, linna ja Alppien rinteet lähellä.'),
'REK':('Reykjavikiin','kaupunki',200,0,'Kuumia lähteitä, vesiputouksia ja talvella revontulia.'),
'SJJ':('Sarajevoon','kaupunki',150,0,'Ottomaanien basaari, kahviloita ja vuoret ympärillä.'),
'EVN':('Jerevaniin','kaupunki',220,0,'Vaaleanpunaista kiveä, konjakkia ja näkymä Araratille.'),
'TUN':('Tunisiin','kaupunki',210,0,'Medina, Karthagon rauniot ja sinivalkoinen Sidi Bou Said.'),
'CAI':('Kairoon','kaupunki',230,0,'Gizan pyramidit, basaareja ja Niilin rannat.'),
'GOT':('Göteborgiin','kaupunki',80,0,'Saaristoa, mereneläviä ja leppoisia kahvilakortteleita.'),
'STR':('Stuttgartiin','kaupunki',120,0,'Automuseoita ja viinirinteitä keskellä kaupunkia.'),
'AAL':('Aalborgiin','kaupunki',130,0,'Vuonon ranta, akvaviittia ja Jyllannin hiekkarannat lähellä.'),
'BAK':('Bakuun','kaupunki',220,0,'Kaspianmeren rantabulevardi, vanhakaupunki ja Liekkitornit.'),
'AUH':('Abu Dhabiin','kauko',360,0,'Valtava valkoinen moskeija, rantoja ja Louvre Abu Dhabi.'),
'DOH':('Dohaan','kauko',400,0,'Pilvenpiirtäjiä, basaari ja islamilaisen taiteen museo.'),
'MCT':('Masqatiin','kauko',400,0,'Valkoisia taloja, vuoria ja rauhallisia rantoja.'),
'OSA':('Osakaan','kauko',750,0,'Katukeittiöitä, neonvaloja ja Kioto junamatkan päässä.'),
'BJS':('Pekingiin','kauko',600,0,'Kielletty kaupunki, vanhat kujat ja Kiinan muuri.'),
'NBO':('Nairobiin','kauko',620,0,'Safareita ja kansallispuisto aivan kaupungin laidalla.'),
'BUE':('Buenos Airesiin','kauko',800,0,'Tangoa, pihviravintoloita ja leveitä bulevardeja.'),
'WAS':('Washingtoniin','kauko',500,0,'Ilmaisia museoita, muistomerkkejä ja Valkoinen talo.'),
})

# Kohteen osoite sivustolla. Jos kohde puuttuu tästä, osoite tehdään nimestä.
POLUT = dict(p.split(":") for p in """
LON:lontoo STO:tukholma WAW:varsova MIL:milano RIX:riika GDN:gdansk VIE:wien BRU:bryssel OSL:oslo ROM:rooma KRK:krakova
BUD:budapest VNO:vilna VCE:venetsia DUB:dublin BCN:barcelona ALC:alicante AYT:antalya BKK:bangkok SIN:singapore SEL:soul
DPS:bali HKT:phuket TYO:tokio NYC:new-york PAR:pariisi DXB:dubai HEL:helsinki BER:berliini PRG:praha CPH:koopenhamina
HAM:hampuri MUC:munchen FRA:frankfurt CGN:koln DUS:dusseldorf AMS:amsterdam EDI:edinburgh SOF:sofia BUH:bukarest
BEG:belgrad TIA:tirana MAD:madrid SVQ:sevilla LIS:lissabon ATH:ateena IST:istanbul PSA:pisa RAK:marrakech NCE:nizza
AGP:malaga VLC:valencia MLA:malta LCA:larnaka TCI:teneriffa SSH:sharm-el-sheikh LAX:los-angeles SFO:san-francisco
MIA:miami CHI:chicago YTO:toronto MEX:mexico HKG:hongkong SHA:shanghai SGN:ho-chi-minh KUL:kuala-lumpur DEL:delhi
CPT:kapkaupunki LPA:gran-canaria ACE:lanzarote FUE:fuerteventura PMI:mallorca FAO:faro FNC:madeira HRG:hurghada
CHQ:hania HER:heraklion RHO:rodos SPU:split AGA:agadir PFO:pafos KBV:krabi USM:koh-samui
NAP:napoli BTS:bratislava PRN:pristina GLA:glasgow PLQ:palanga BOD:bordeaux TBS:tbilisi ZRH:zurich KUN:kaunas LUX:luxemburg DBV:dubrovnik PMO:palermo GVA:geneve SZG:salzburg REK:reykjavik SJJ:sarajevo EVN:jerevan TUN:tunis CAI:kairo GOT:goteborg STR:stuttgart AAL:alborg BAK:baku AUH:abu-dhabi DOH:doha MCT:masqat OSA:osaka BJS:peking NBO:nairobi BUE:buenos-aires WAS:washington""".split())


# Hotellihaku: paikka ja maa, joilla Hotels.com löytää oikean kohteen
HOTELLIHAKU = dict(p.strip().split(":") for p in """
LON:Lontoo, Iso-Britannia; STO:Tukholma, Ruotsi; WAW:Varsova, Puola; MIL:Milano, Italia; RIX:Riika, Latvia; GDN:Gdansk, Puola
VIE:Wien, Itävalta; BRU:Bryssel, Belgia; OSL:Oslo, Norja; ROM:Rooma, Italia; KRK:Krakova, Puola; BUD:Budapest, Unkari
VNO:Vilna, Liettua; VCE:Venetsia, Italia; DUB:Dublin, Irlanti; BCN:Barcelona, Espanja; ALC:Alicante, Espanja; AYT:Antalya, Turkki
BKK:Bangkok, Thaimaa; SIN:Singapore; SEL:Soul, Etelä-Korea; DPS:Bali, Indonesia; HKT:Phuket, Thaimaa; TYO:Tokio, Japani
NYC:New York, Yhdysvallat; PAR:Pariisi, Ranska; DXB:Dubai, Arabiemiirikunnat; HEL:Helsinki, Suomi; BER:Berliini, Saksa
PRG:Praha, Tšekki; CPH:Kööpenhamina, Tanska; HAM:Hampuri, Saksa; MUC:München, Saksa; FRA:Frankfurt, Saksa; CGN:Köln, Saksa
DUS:Düsseldorf, Saksa; AMS:Amsterdam, Alankomaat; EDI:Edinburgh, Iso-Britannia; SOF:Sofia, Bulgaria; BUH:Bukarest, Romania
BEG:Belgrad, Serbia; TIA:Tirana, Albania; MAD:Madrid, Espanja; SVQ:Sevilla, Espanja; LIS:Lissabon, Portugali; ATH:Ateena, Kreikka
IST:Istanbul, Turkki; PSA:Pisa, Italia; RAK:Marrakech, Marokko; NCE:Nizza, Ranska; AGP:Malaga, Espanja; VLC:Valencia, Espanja
MLA:Malta; LCA:Larnaka, Kypros; TCI:Teneriffa, Espanja; SSH:Sharm el-Sheikh, Egypti; LAX:Los Angeles, Kalifornia, Yhdysvallat
SFO:San Francisco, Kalifornia, Yhdysvallat; MIA:Miami, Florida, Yhdysvallat; CHI:Chicago, Illinois, Yhdysvallat
YTO:Toronto, Ontario, Kanada; MEX:Mexico City, Meksiko; HKG:Hongkong; SHA:Shanghai, Kiina; SGN:Ho Chi Minh City, Vietnam
KUL:Kuala Lumpur, Malesia; DEL:New Delhi, Intia; CPT:Kapkaupunki, Etelä-Afrikka; LPA:Gran Canaria, Espanja; ACE:Lanzarote, Espanja
FUE:Fuerteventura, Espanja; PMI:Mallorca, Espanja; FAO:Faro, Portugali; FNC:Madeira, Portugali; HRG:Hurghada, Egypti
CHQ:Hania, Kreikka; HER:Heraklion, Kreikka; RHO:Rodos, Kreikka; SPU:Split, Kroatia; AGA:Agadir, Marokko; PFO:Pafos, Kypros
KBV:Krabi, Thaimaa; USM:Koh Samui, Thaimaa
NAP:Napoli, Italia
BTS:Bratislava, Slovakia
PRN:Pristina, Kosovo
GLA:Glasgow, Iso-Britannia
PLQ:Palanga, Liettua
BOD:Bordeaux, Ranska
TBS:Tbilisi, Georgia
ZRH:Zürich, Sveitsi
KUN:Kaunas, Liettua
LUX:Luxemburg
DBV:Dubrovnik, Kroatia
PMO:Palermo, Italia
GVA:Geneve, Sveitsi
SZG:Salzburg, Itävalta
REK:Reykjavik, Islanti
SJJ:Sarajevo, Bosnia ja Hertsegovina
EVN:Jerevan, Armenia
TUN:Tunis, Tunisia
CAI:Kairo, Egypti
GOT:Göteborg, Ruotsi
STR:Stuttgart, Saksa
AAL:Aalborg, Tanska
BAK:Baku, Azerbaidžan
AUH:Abu Dhabi, Arabiemiirikunnat
DOH:Doha, Qatar
MCT:Masqat, Oman
OSA:Osaka, Japani
BJS:Peking, Kiina
NBO:Nairobi, Kenia
BUE:Buenos Aires, Argentiina
WAS:Washington, D.C., Yhdysvallat""".strip().replace("\n", ";").split(";"))


def yot(reitti):
    """Hotelliyöt lennon aikojen mukaan: tulopäivä on lennon saapumispäivä, lähtöpäivä paluulennon lähtöpäivä.
    Linkin kellonajat ovat paikallista aikaa. Kun kone saapuu ennen aamukuutta, huone tarvitaan jo edelliselle yölle."""
    ajat = [[dt.datetime.fromtimestamp(int(x), dt.timezone.utc) for x in m] for m in re.findall(r"(\d{10})(\d{10})\d{6}[A-Z]{6,}", reitti)]
    if len(ajat) != 2:
        return None
    tulo, lahto = (ajat[0][1] - dt.timedelta(hours=6)).date(), ajat[1][0].date()
    return [tulo.isoformat(), lahto.isoformat()] if ajat[0][0] < ajat[0][1] + dt.timedelta(hours=14) and tulo < lahto else None


def polku(koodi):
    nimi = unicodedata.normalize("NFKD", KOHTEET[koodi][0].lower()).encode("ascii", "ignore").decode()
    return POLUT.get(koodi) or re.sub(r"[^a-z]+", "-", nimi).strip("-")


# Näiltä kentiltä lentoja on vähän, joten kohteen omaa hintakattoa ei käytetä
POHJOIS_RUOTSI = {"LLA", "UME", "SFT", "KRN"}
PIENET = {"TMP", "TKU", "OUL", "RVN"} | POHJOIS_RUOTSI
HALPAYHTIOT = {"FR", "W6", "W4", "D8", "PC", "VL", "DY", "XQ"}
YHTIOT = {"FR": "Ryanair", "W6": "Wizz Air", "W4": "Wizz Air", "D8": "Norwegian", "DY": "Norwegian", "PC": "Pegasus",
          "BT": "airBaltic", "TK": "Turkish Airlines", "KL": "KLM", "AF": "Air France", "LH": "Lufthansa", "SK": "SAS",
          "CZ": "China Southern", "HO": "Juneyao Air", "AY": "Finnair", "N7": "Finnair", "QR": "Qatar Airways", "LO": "LOT",
          "MU": "China Eastern", "CA": "Air China", "BA": "British Airways", "FI": "Icelandair", "TP": "TAP", "IB": "Iberia",
          "DL": "Delta", "UA": "United", "AA": "American Airlines", "EK": "Emirates", "EY": "Etihad", "CX": "Cathay Pacific",
          "SQ": "Singapore Airlines", "TG": "Thai Airways", "JU": "Air Serbia", "A3": "Aegean", "EW": "Eurowings",
          "U2": "easyJet", "VY": "Vueling", "LX": "Swiss", "OS": "Austrian", "SN": "Brussels Airlines", "ET": "Ethiopian",
          "RO": "TAROM", "VF": "AJet", "AI": "Air India", "VS": "Virgin Atlantic"}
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
    # Reitti: lähtöaika, saapumisaika, kesto minuutteina ja kentät kumpaankin suuntaan
    reitti = re.search(r"\?t=[A-Z0-9]{2}([0-9A-Z]+)_", linkki)
    if not (paiva and reitti and d.get("return_at") and LINKKI.fullmatch(linkki)):
        return None
    meno, paluu = (dt.date.fromisoformat(d[k][:10]) for k in ("departure_at", "return_at"))
    return {"kohde": d["destination"], "hinta": round(d["price"]), "meno": meno, "paluu": paluu, "yot": (paluu - meno).days,
            "yhtio": d.get("airline", ""), "vaihdot": (d.get("transfers", 0), d.get("return_transfers", 0)),
            "reitti": re.findall(r"[A-Z]{6,}", reitti[1]), "linkki": linkki,
            "kesto": max((int(k) for k in re.findall(r"\d{20}(\d{6})[A-Z]{6,}", reitti[1])), default=9999) / 60,
            "yopyminen": yot(reitti[1]), "loydetty": dt.date(int(paiva[3]), int(paiva[2]), int(paiva[1]))}


def kelpaa(r, kentta, tanaan):
    if r["kohde"] not in KOHTEET or r["kohde"] == kentta:
        return False
    _, tyyppi, katto, suora, _ = KOHTEET[r["kohde"]]
    if (tanaan - r["loydetty"]).days > (HINNAN_IKA) or (r["meno"] - tanaan).days < 7 or max(r["vaihdot"]) > 1:
        return False
    # Hylkää reitit, joissa pitää vaihtaa lentokentältä toiselle kesken matkan
    if len(r["reitti"]) != 2 or any(len(x) != 3 * (v + 2) for x, v in zip(r["reitti"], r["vaihdot"])):
        return False
    if kentta in POHJOIS_RUOTSI:
        return 1 <= r["yot"] <= 21 and r["hinta"] <= (katto * 1.2 if tyyppi == "kauko" else RUOTSIN_KATTO + (30 if tyyppi == "ranta" else 0))
    if kentta in PIENET:
        return 1 <= r["yot"] <= 21 and r["hinta"] <= (katto * 2 if tyyppi == "kauko" else PIENTEN_KATTO)
    if kentta in EI_KAUPUNKEJA and (tyyppi == "kaupunki" or r["hinta"] > katto):
        return False
    if tyyppi == "kauko":
        return r["hinta"] <= katto * (1 if kentta in EI_KAUPUNKEJA else 1.25 if r["kohde"] in KAUKORANTA else KAUKOJEN_VARA) and r["yhtio"] not in HALPAYHTIOT and 5 <= r["yot"] <= 28
    if r["hinta"] > max(katto, RANTOJEN_KATTO if tyyppi == "ranta" else EUROOPAN_KATTO) or not 2 <= r["yot"] <= (21 if tyyppi == "ranta" else 14):
        return False
    return r["vaihdot"] == (0, 0) or (not suora and r["kesto"] <= (RANTA_TUNNIT if tyyppi == "ranta" else VAIHTO_TUNNIT))


def ajankohdat(lennot):
    """Neljä halvinta ajankohtaa ja lisäksi kaksi halvinta suoraa, jos ne eivät ole jo mukana."""
    l = sorted(lennot, key=lambda r: r["hinta"])
    suorat = [r for r in l if r["vaihdot"] == (0, 0)][:2]
    return l[:4] + [r for r in suorat if r not in l[:4]]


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
                    vanha = ryhmat[r["kohde"]].get(aika)
                    # Samoille päiville tuorein hinta voittaa, ja saman päivän hinnoista halvin
                    if not vanha or (r["loydetty"], -r["hinta"]) > (vanha["loydetty"], -vanha["hinta"]):
                        ryhmat[r["kohde"]][aika] = r
            time.sleep(0.3)
        for kohde, lennot in ryhmat.items():
            l = ajankohdat(lennot.values())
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
                "d": [{"v": paivat(r["meno"], r["paluu"]), "p": r["hinta"], "l": r["linkki"], "h": r["yopyminen"],
                       "s": "Suora lento" if r["vaihdot"] == (0, 0) else "1 vaihto"} for r in l]}))

    if len(matkat) < VAHINTAAN:
        sys.exit(f"Matkoja löytyi vain {len(matkat)}. Vanha lista jää voimaan.")
    matkat = [m for _, m in sorted(matkat, key=lambda x: x[0])]
    # Vuorotellaan Helsinki ja muut kentät
    hel, muut, tulos = [m for m in matkat if m["a"] == "HEL"], [m for m in matkat if m["a"] != "HEL"], []
    while hel or muut:
        tulos += hel[:1] + muut[:1]
        hel, muut = hel[1:], muut[1:]
    with open(TIEDOSTO, "w", encoding="utf-8") as f:
        json.dump({"paivitetty": nyt.isoformat(timespec="minutes"),
                   # Sivusto ja some-robotti lukevat kenttien ja kohteiden nimet, osoitteet, hyvät hinnat ja hotellihaut tästä
                   "kentat": KENTAT, "kohteet": {k[0]: [polku(c), k[2], HOTELLIHAKU[c]] for c, k in KOHTEET.items()},
                   "lennot": tulos}, f, ensure_ascii=False, indent=1)
    print(f"Valmis: {len(tulos)} matkaa.")


if __name__ == "__main__":
    main()
