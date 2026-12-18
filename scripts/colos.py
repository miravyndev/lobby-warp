"""Cloudflare colo code -> country lookup.

The full map is fetched at run time from maintained public datasets; a
built-in map keeps the pipeline working when those sources are unreachable.
"""

from __future__ import annotations

import csv
import io
import json
import urllib.request

COLO_SOURCES = [
    ("csv", "https://raw.githubusercontent.com/Netrvin/cloudflare-colo-list/main/DC-Colos.csv"),
    ("json", "https://raw.githubusercontent.com/LufsX/Cloudflare-Data-Center-IATA-Code-list/main/cloudflare-iata-full.json"),
]

CC_NAMES = {
    "US": "United States", "CA": "Canada", "MX": "Mexico", "BR": "Brazil",
    "AR": "Argentina", "CL": "Chile", "CO": "Colombia", "PE": "Peru",
    "GB": "United Kingdom", "IE": "Ireland", "FR": "France", "DE": "Germany",
    "NL": "Netherlands", "BE": "Belgium", "LU": "Luxembourg", "CH": "Switzerland",
    "AT": "Austria", "IT": "Italy", "ES": "Spain", "PT": "Portugal",
    "SE": "Sweden", "NO": "Norway", "DK": "Denmark", "FI": "Finland",
    "IS": "Iceland", "PL": "Poland", "CZ": "Czechia", "SK": "Slovakia",
    "HU": "Hungary", "RO": "Romania", "BG": "Bulgaria", "GR": "Greece",
    "HR": "Croatia", "SI": "Slovenia", "RS": "Serbia", "BA": "Bosnia and Herzegovina",
    "ME": "Montenegro", "MK": "North Macedonia", "AL": "Albania", "XK": "Kosovo",
    "EE": "Estonia", "LV": "Latvia", "LT": "Lithuania", "UA": "Ukraine",
    "MD": "Moldova", "BY": "Belarus", "RU": "Russia", "TR": "Turkey",
    "CY": "Cyprus", "MT": "Malta", "GE": "Georgia", "AM": "Armenia",
    "AZ": "Azerbaijan", "KZ": "Kazakhstan", "IL": "Israel", "JO": "Jordan",
    "LB": "Lebanon", "AE": "United Arab Emirates", "QA": "Qatar", "KW": "Kuwait",
    "BH": "Bahrain", "OM": "Oman", "SA": "Saudi Arabia", "IQ": "Iraq",
    "IR": "Iran", "PK": "Pakistan", "IN": "India", "BD": "Bangladesh",
    "LK": "Sri Lanka", "NP": "Nepal", "CN": "China", "HK": "Hong Kong",
    "TW": "Taiwan", "JP": "Japan", "KR": "South Korea", "SG": "Singapore",
    "MY": "Malaysia", "TH": "Thailand", "VN": "Vietnam", "PH": "Philippines",
    "ID": "Indonesia", "AU": "Australia", "NZ": "New Zealand", "ZA": "South Africa",
    "EG": "Egypt", "MA": "Morocco", "TN": "Tunisia", "DZ": "Algeria",
    "NG": "Nigeria", "GH": "Ghana", "KE": "Kenya", "TZ": "Tanzania",
    "ET": "Ethiopia", "RW": "Rwanda", "UG": "Uganda", "AO": "Angola",
    "ZW": "Zimbabwe", "ZM": "Zambia", "BW": "Botswana", "NA": "Namibia",
    "SN": "Senegal", "CI": "Cote d'Ivoire", "CM": "Cameroon", "MU": "Mauritius",
    "RE": "Reunion", "MG": "Madagascar", "PR": "Puerto Rico",
    "DO": "Dominican Republic", "JM": "Jamaica", "TT": "Trinidad and Tobago",
    "CR": "Costa Rica", "PA": "Panama", "GT": "Guatemala", "UY": "Uruguay",
    "PY": "Paraguay", "BO": "Bolivia", "EC": "Ecuador", "VE": "Venezuela",
    "CU": "Cuba", "BS": "Bahamas", "BB": "Barbados", "CW": "Curacao",
    "GU": "Guam", "FJ": "Fiji", "PG": "Papua New Guinea",
}

# code: (cc, city)
BUILTIN_COLOS = {
    # Europe
    "AMS": ("NL", "Amsterdam"), "ATH": ("GR", "Athens"), "BCN": ("ES", "Barcelona"),
    "BEG": ("RS", "Belgrade"), "TXL": ("DE", "Berlin"), "BHX": ("GB", "Birmingham"),
    "GLA": ("GB", "Glasgow"), "EDI": ("GB", "Edinburgh"), "MAN": ("GB", "Manchester"),
    "BOD": ("FR", "Bordeaux"), "BTS": ("SK", "Bratislava"), "BRU": ("BE", "Brussels"),
    "OTP": ("RO", "Bucharest"), "BUD": ("HU", "Budapest"), "KIV": ("MD", "Chisinau"),
    "CPH": ("DK", "Copenhagen"), "DUB": ("IE", "Dublin"), "ORK": ("IE", "Cork"),
    "DUS": ("DE", "Dusseldorf"), "FRA": ("DE", "Frankfurt"), "GVA": ("CH", "Geneva"),
    "GOT": ("SE", "Gothenburg"), "HAM": ("DE", "Hamburg"), "HEL": ("FI", "Helsinki"),
    "IST": ("TR", "Istanbul"), "ADB": ("TR", "Izmir"), "ESB": ("TR", "Ankara"),
    "SAW": ("TR", "Istanbul"), "KBP": ("UA", "Kyiv"), "LWO": ("UA", "Lviv"),
    "ODS": ("UA", "Odesa"), "DNK": ("UA", "Dnipro"), "HRK": ("UA", "Kharkiv"),
    "LIS": ("PT", "Lisbon"), "OPO": ("PT", "Porto"), "LJU": ("SI", "Ljubljana"),
    "LHR": ("GB", "London"), "LGW": ("GB", "London"), "LUX": ("LU", "Luxembourg"),
    "LYS": ("FR", "Lyon"), "MAD": ("ES", "Madrid"), "AGP": ("ES", "Malaga"),
    "VLC": ("ES", "Valencia"), "SVQ": ("ES", "Seville"), "ZAZ": ("ES", "Zaragoza"),
    "MRS": ("FR", "Marseille"), "MXP": ("IT", "Milan"), "LIN": ("IT", "Milan"),
    "MSQ": ("BY", "Minsk"), "DME": ("RU", "Moscow"), "SVO": ("RU", "Moscow"),
    "VKO": ("RU", "Moscow"), "LED": ("RU", "Saint Petersburg"), "SVX": ("RU", "Yekaterinburg"),
    "OVB": ("RU", "Novosibirsk"), "KJA": ("RU", "Krasnoyarsk"), "KZN": ("RU", "Kazan"),
    "MUC": ("DE", "Munich"), "LCA": ("CY", "Nicosia"), "OSL": ("NO", "Oslo"),
    "BGO": ("NO", "Bergen"), "TRD": ("NO", "Trondheim"), "SVG": ("NO", "Stavanger"),
    "PMO": ("IT", "Palermo"), "CDG": ("FR", "Paris"), "ORY": ("FR", "Paris"),
    "PRG": ("CZ", "Prague"), "PRN": ("XK", "Pristina"), "KEF": ("IS", "Reykjavik"),
    "RIX": ("LV", "Riga"), "FCO": ("IT", "Rome"), "SKP": ("MK", "Skopje"),
    "SOF": ("BG", "Sofia"), "VAR": ("BG", "Varna"), "ARN": ("SE", "Stockholm"),
    "MMX": ("SE", "Malmo"), "STR": ("DE", "Stuttgart"), "TLL": ("EE", "Tallinn"),
    "TBS": ("GE", "Tbilisi"), "SKG": ("GR", "Thessaloniki"), "HER": ("GR", "Heraklion"),
    "TIA": ("AL", "Tirana"), "MLA": ("MT", "Valletta"), "VIE": ("AT", "Vienna"),
    "SZG": ("AT", "Salzburg"), "VNO": ("LT", "Vilnius"), "WAW": ("PL", "Warsaw"),
    "WRO": ("PL", "Wroclaw"), "GDN": ("PL", "Gdansk"), "KTW": ("PL", "Katowice"),
    "POZ": ("PL", "Poznan"), "KRK": ("PL", "Krakow"), "ZAG": ("HR", "Zagreb"),
    "SPU": ("HR", "Split"), "DBV": ("HR", "Dubrovnik"), "ZRH": ("CH", "Zurich"),
    "BSL": ("CH", "Basel"), "TGD": ("ME", "Podgorica"), "SJJ": ("BA", "Sarajevo"),
    "INI": ("RS", "Nis"), "BRE": ("DE", "Bremen"), "CGN": ("DE", "Cologne"),
    "LEJ": ("DE", "Leipzig"), "NUE": ("DE", "Nuremberg"), "DRS": ("DE", "Dresden"),
    "HAJ": ("DE", "Hanover"), "NCE": ("FR", "Nice"), "TLS": ("FR", "Toulouse"),
    "LIL": ("FR", "Lille"), "NTE": ("FR", "Nantes"), "CLJ": ("RO", "Cluj"),
    "IAS": ("RO", "Iasi"), "TSR": ("RO", "Timisoara"), "INN": ("AT", "Innsbruck"),
    "LNZ": ("AT", "Linz"), "GCI": ("GB", "Guernsey"), "JER": ("GB", "Jersey"),
    "IOM": ("GB", "Isle of Man"), "BFS": ("GB", "Belfast"), "CWL": ("GB", "Cardiff"),
    "BRS": ("GB", "Bristol"), "LPL": ("GB", "Liverpool"), "NCL": ("GB", "Newcastle"),
    "LBA": ("GB", "Leeds"), "SOU": ("GB", "Southampton"), "ABZ": ("GB", "Aberdeen"),
    "SNN": ("IE", "Shannon"), "TUN": ("TN", "Tunis"), "ALG": ("DZ", "Algiers"),
    "ORN": ("DZ", "Oran"), "CZL": ("DZ", "Constantine"), "AAE": ("DZ", "Annaba"),
    # North America
    "IAD": ("US", "Ashburn"), "ATL": ("US", "Atlanta"), "AUS": ("US", "Austin"),
    "BGR": ("US", "Bangor"), "BOS": ("US", "Boston"), "BUF": ("US", "Buffalo"),
    "CLT": ("US", "Charlotte"), "ORD": ("US", "Chicago"), "CVG": ("US", "Cincinnati"),
    "CLE": ("US", "Cleveland"), "CMH": ("US", "Columbus"), "DFW": ("US", "Dallas"),
    "DEN": ("US", "Denver"), "DTW": ("US", "Detroit"), "RDU": ("US", "Durham"),
    "HNL": ("US", "Honolulu"), "IAH": ("US", "Houston"), "IND": ("US", "Indianapolis"),
    "JAX": ("US", "Jacksonville"), "MCI": ("US", "Kansas City"), "LAS": ("US", "Las Vegas"),
    "LAX": ("US", "Los Angeles"), "MEM": ("US", "Memphis"), "MIA": ("US", "Miami"),
    "MSP": ("US", "Minneapolis"), "BNA": ("US", "Nashville"), "EWR": ("US", "Newark"),
    "ORF": ("US", "Norfolk"), "ABQ": ("US", "Albuquerque"), "ANC": ("US", "Anchorage"),
    "PHX": ("US", "Phoenix"), "PHL": ("US", "Philadelphia"), "PIT": ("US", "Pittsburgh"),
    "PDX": ("US", "Portland"), "SLC": ("US", "Salt Lake City"), "SAT": ("US", "San Antonio"),
    "SEA": ("US", "Seattle"), "SFO": ("US", "San Francisco"), "SJC": ("US", "San Jose"),
    "STL": ("US", "St. Louis"), "TPA": ("US", "Tampa"), "MCO": ("US", "Orlando"),
    "SMF": ("US", "Sacramento"), "SAN": ("US", "San Diego"), "OMA": ("US", "Omaha"),
    "OKC": ("US", "Oklahoma City"), "TUL": ("US", "Tulsa"), "RNO": ("US", "Reno"),
    "BOI": ("US", "Boise"), "GEG": ("US", "Spokane"), "FSD": ("US", "Sioux Falls"),
    "MSN": ("US", "Madison"), "MKE": ("US", "Milwaukee"), "DSM": ("US", "Des Moines"),
    "LIT": ("US", "Little Rock"), "BHM": ("US", "Birmingham"), "MSY": ("US", "New Orleans"),
    "CHS": ("US", "Charleston"), "SAV": ("US", "Savannah"), "RIC": ("US", "Richmond"),
    "BWI": ("US", "Baltimore"), "ALB": ("US", "Albany"), "ROC": ("US", "Rochester"),
    "SYR": ("US", "Syracuse"), "PWM": ("US", "Portland"), "BTV": ("US", "Burlington"),
    "YYZ": ("CA", "Toronto"), "YUL": ("CA", "Montreal"), "YVR": ("CA", "Vancouver"),
    "YYC": ("CA", "Calgary"), "YEG": ("CA", "Edmonton"), "YOW": ("CA", "Ottawa"),
    "YHZ": ("CA", "Halifax"), "YWG": ("CA", "Winnipeg"), "YXE": ("CA", "Saskatoon"),
    "YQR": ("CA", "Regina"), "MEX": ("MX", "Mexico City"), "GDL": ("MX", "Guadalajara"),
    "MTY": ("MX", "Monterrey"), "QRO": ("MX", "Queretaro"), "CUN": ("MX", "Cancun"),
    "TIJ": ("MX", "Tijuana"), "GUA": ("GT", "Guatemala City"), "SJO": ("CR", "San Jose"),
    "PTY": ("PA", "Panama City"), "SJU": ("PR", "San Juan"), "SDQ": ("DO", "Santo Domingo"),
    "KIN": ("JM", "Kingston"), "HAV": ("CU", "Havana"), "NAS": ("BS", "Nassau"),
    "BGI": ("BB", "Bridgetown"), "POS": ("TT", "Port of Spain"),
    # South America
    "GRU": ("BR", "Sao Paulo"), "CGH": ("BR", "Sao Paulo"), "GIG": ("BR", "Rio de Janeiro"),
    "VCP": ("BR", "Campinas"), "POA": ("BR", "Porto Alegre"), "CWB": ("BR", "Curitiba"),
    "CNF": ("BR", "Belo Horizonte"), "BSB": ("BR", "Brasilia"), "SSA": ("BR", "Salvador"),
    "REC": ("BR", "Recife"), "FOR": ("BR", "Fortaleza"), "NAT": ("BR", "Natal"),
    "FLN": ("BR", "Florianopolis"), "MAO": ("BR", "Manaus"), "BEL": ("BR", "Belem"),
    "VIX": ("BR", "Vitoria"), "CAW": ("BR", "Campos"), "EZE": ("AR", "Buenos Aires"),
    "COR": ("AR", "Cordoba"), "MDZ": ("AR", "Mendoza"), "ROS": ("AR", "Rosario"),
    "SCL": ("CL", "Santiago"), "ARI": ("CL", "Arica"), "LIM": ("PE", "Lima"),
    "BOG": ("CO", "Bogota"), "MDE": ("CO", "Medellin"), "CLO": ("CO", "Cali"),
    "BAQ": ("CO", "Barranquilla"), "UIO": ("EC", "Quito"), "GYE": ("EC", "Guayaquil"),
    "CCS": ("VE", "Caracas"), "MVD": ("UY", "Montevideo"), "ASU": ("PY", "Asuncion"),
    "LPB": ("BO", "La Paz"), "VVI": ("BO", "Santa Cruz"), "GEO": ("GY", "Georgetown"),
    "CUR": ("CW", "Willemstad"), "PAP": ("HT", "Port-au-Prince"), "CAY": ("GF", "Cayenne"),
    # Asia
    "HKG": ("HK", "Hong Kong"), "TPE": ("TW", "Taipei"), "KHH": ("TW", "Kaohsiung"),
    "NRT": ("JP", "Tokyo"), "HND": ("JP", "Tokyo"), "KIX": ("JP", "Osaka"),
    "ITM": ("JP", "Osaka"), "NGO": ("JP", "Nagoya"), "FUK": ("JP", "Fukuoka"),
    "CTS": ("JP", "Sapporo"), "OKA": ("JP", "Okinawa"), "ICN": ("KR", "Seoul"),
    "GMP": ("KR", "Seoul"), "PUS": ("KR", "Busan"), "SIN": ("SG", "Singapore"),
    "KUL": ("MY", "Kuala Lumpur"), "PEN": ("MY", "Penang"), "BKI": ("MY", "Kota Kinabalu"),
    "JHB": ("MY", "Johor Bahru"), "KCH": ("MY", "Kuching"), "BKK": ("TH", "Bangkok"),
    "DMK": ("TH", "Bangkok"), "CNX": ("TH", "Chiang Mai"), "HKT": ("TH", "Phuket"),
    "HAN": ("VN", "Hanoi"), "SGN": ("VN", "Ho Chi Minh City"), "DAD": ("VN", "Da Nang"),
    "MNL": ("PH", "Manila"), "CEB": ("PH", "Cebu"), "CRK": ("PH", "Pampanga"),
    "CGY": ("PH", "Cagayan de Oro"), "CGK": ("ID", "Jakarta"), "DPS": ("ID", "Denpasar"),
    "SUB": ("ID", "Surabaya"), "KNO": ("ID", "Medan"), "UPG": ("ID", "Makassar"),
    "BOM": ("IN", "Mumbai"), "DEL": ("IN", "Delhi"), "BLR": ("IN", "Bengaluru"),
    "MAA": ("IN", "Chennai"), "HYD": ("IN", "Hyderabad"), "CCU": ("IN", "Kolkata"),
    "AMD": ("IN", "Ahmedabad"), "COK": ("IN", "Kochi"), "PNQ": ("IN", "Pune"),
    "JAI": ("IN", "Jaipur"), "LKO": ("IN", "Lucknow"), "CNN": ("IN", "Kannur"),
    "IXC": ("IN", "Chandigarh"), "BBI": ("IN", "Bhubaneswar"), "KHI": ("PK", "Karachi"),
    "LHE": ("PK", "Lahore"), "ISB": ("PK", "Islamabad"), "DAC": ("BD", "Dhaka"),
    "CGP": ("BD", "Chittagong"), "CMB": ("LK", "Colombo"), "KTM": ("NP", "Kathmandu"),
    "RGN": ("MM", "Yangon"), "PNH": ("KH", "Phnom Penh"), "VTE": ("LA", "Vientiane"),
    "BWN": ("BN", "Bandar Seri Begawan"), "ULN": ("MN", "Ulaanbaatar"),
    "PEK": ("CN", "Beijing"), "PKX": ("CN", "Beijing"), "PVG": ("CN", "Shanghai"),
    "SHA": ("CN", "Shanghai"), "CAN": ("CN", "Guangzhou"), "SZX": ("CN", "Shenzhen"),
    "CTU": ("CN", "Chengdu"), "CKG": ("CN", "Chongqing"), "HGH": ("CN", "Hangzhou"),
    "WUH": ("CN", "Wuhan"), "XIY": ("CN", "Xian"), "NKG": ("CN", "Nanjing"),
    "TSN": ("CN", "Tianjin"), "TAO": ("CN", "Qingdao"), "DLC": ("CN", "Dalian"),
    "XMN": ("CN", "Xiamen"), "FOC": ("CN", "Fuzhou"), "CSX": ("CN", "Changsha"),
    "KMG": ("CN", "Kunming"), "TNA": ("CN", "Jinan"), "HAK": ("CN", "Haikou"),
    "HRB": ("CN", "Harbin"), "SHE": ("CN", "Shenyang"), "CGQ": ("CN", "Changchun"),
    "NNG": ("CN", "Nanning"), "KWE": ("CN", "Guiyang"), "LHW": ("CN", "Lanzhou"),
    "TYN": ("CN", "Taiyuan"), "CGO": ("CN", "Zhengzhou"), "HYN": ("CN", "Taizhou"),
    "ACX": ("CN", "Xingyi"), "TEN": ("CN", "Tongren"), "AVA": ("CN", "Anshun"),
    "LYA": ("CN", "Luoyang"), "CGD": ("CN", "Changde"), "JXG": ("CN", "Jiaxing"),
    "FUO": ("CN", "Foshan"), "CZX": ("CN", "Changzhou"), "XNN": ("CN", "Xining"),
    "URC": ("CN", "Urumqi"), "INC": ("CN", "Yinchuan"), "HET": ("CN", "Hohhot"),
    "ALA": ("KZ", "Almaty"), "AKX": ("KZ", "Aktobe"), "NQZ": ("KZ", "Astana"),
    "FRU": ("KG", "Bishkek"), "DYU": ("TJ", "Dushanbe"), "TAS": ("UZ", "Tashkent"),
    "ASB": ("TM", "Ashgabat"), "GYD": ("AZ", "Baku"), "LLK": ("AZ", "Lankaran"),
    "EVN": ("AM", "Yerevan"), "AMM": ("JO", "Amman"), "BEY": ("LB", "Beirut"),
    "TLV": ("IL", "Tel Aviv"), "HFA": ("IL", "Haifa"), "DXB": ("AE", "Dubai"),
    "AUH": ("AE", "Abu Dhabi"), "SHJ": ("AE", "Sharjah"), "DOH": ("QA", "Doha"),
    "KWI": ("KW", "Kuwait City"), "BAH": ("BH", "Manama"), "MCT": ("OM", "Muscat"),
    "RUH": ("SA", "Riyadh"), "JED": ("SA", "Jeddah"), "DMM": ("SA", "Dammam"),
    "BGW": ("IQ", "Baghdad"), "BSR": ("IQ", "Basra"), "EBL": ("IQ", "Erbil"),
    "ISU": ("IQ", "Sulaymaniyah"),
    # Oceania
    "SYD": ("AU", "Sydney"), "MEL": ("AU", "Melbourne"), "BNE": ("AU", "Brisbane"),
    "PER": ("AU", "Perth"), "ADL": ("AU", "Adelaide"), "CBR": ("AU", "Canberra"),
    "OOL": ("AU", "Gold Coast"), "CNS": ("AU", "Cairns"), "HBA": ("AU", "Hobart"),
    "DRW": ("AU", "Darwin"), "AKL": ("NZ", "Auckland"), "CHC": ("NZ", "Christchurch"),
    "WLG": ("NZ", "Wellington"), "NAN": ("FJ", "Nadi"), "NOU": ("NC", "Noumea"),
    "PPT": ("PF", "Papeete"), "GUM": ("GU", "Guam"), "SPN": ("MP", "Saipan"),
    "POM": ("PG", "Port Moresby"), "APW": ("WS", "Apia"), "TBU": ("TO", "Nuku'alofa"),
    # Africa
    "JNB": ("ZA", "Johannesburg"), "CPT": ("ZA", "Cape Town"), "DUR": ("ZA", "Durban"),
    "NBO": ("KE", "Nairobi"), "MBA": ("KE", "Mombasa"), "LOS": ("NG", "Lagos"),
    "ABV": ("NG", "Abuja"), "KAN": ("NG", "Kano"), "ACC": ("GH", "Accra"),
    "ADD": ("ET", "Addis Ababa"), "CAI": ("EG", "Cairo"), "CMN": ("MA", "Casablanca"),
    "RAK": ("MA", "Marrakesh"), "DAR": ("TZ", "Dar es Salaam"), "EBB": ("UG", "Entebbe"),
    "KGL": ("RW", "Kigali"), "LAD": ("AO", "Luanda"), "MPM": ("MZ", "Maputo"),
    "HRE": ("ZW", "Harare"), "LUN": ("ZM", "Lusaka"), "GBE": ("BW", "Gaborone"),
    "WDH": ("NA", "Windhoek"), "DKR": ("SN", "Dakar"), "ABJ": ("CI", "Abidjan"),
    "DLA": ("CM", "Douala"), "MRU": ("MU", "Port Louis"), "RUN": ("RE", "Reunion"),
    "TNR": ("MG", "Antananarivo"), "JIB": ("DJ", "Djibouti"), "LFW": ("TG", "Lome"),
    "COO": ("BJ", "Cotonou"), "OUA": ("BF", "Ouagadougou"), "BZV": ("CG", "Brazzaville"),
    "FIH": ("CD", "Kinshasa"), "LBV": ("GA", "Libreville"), "KRT": ("SD", "Khartoum"),
}


def flag_emoji(cc: str) -> str:
    cc = (cc or "").upper()
    if len(cc) != 2 or not cc.isalpha() or cc == "XX":
        return "🌐"
    return "".join(chr(0x1F1E6 + ord(c) - 65) for c in cc)


def _builtin_map():
    out = {}
    for code, (cc, city) in BUILTIN_COLOS.items():
        out[code] = {"cc": cc, "city": city, "country": CC_NAMES.get(cc, cc)}
    return out


def _parse_csv(text):
    out = {}
    reader = csv.DictReader(io.StringIO(text))
    for row in reader:
        code = (row.get("colo") or "").strip().upper()
        cc = (row.get("cca2") or "").strip().upper()
        if len(code) == 3 and len(cc) == 2:
            out[code] = {
                "cc": cc,
                "city": (row.get("city") or "").strip(),
                "country": (row.get("country") or CC_NAMES.get(cc, cc)).strip(),
            }
    return out


def _parse_json(text):
    data = json.loads(text)
    out = {}
    if not isinstance(data, dict):
        return out
    for code, val in data.items():
        if not isinstance(val, dict):
            continue
        cc = (val.get("cca2") or "").strip().upper()
        place = (val.get("place") or val.get("name") or "").strip()
        city = place.split(",")[0].strip() if place else ""
        if len(code) == 3 and len(cc) == 2:
            out[code.upper()] = {
                "cc": cc,
                "city": city,
                "country": CC_NAMES.get(cc, val.get("country") or cc),
            }
    return out


def load_colo_map(timeout=15):
    """Built-in map, upgraded with the live public colo dataset when reachable."""
    result = _builtin_map()
    for kind, url in COLO_SOURCES:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "lobby-warp/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                text = resp.read().decode("utf-8", "replace")
            parsed = _parse_csv(text) if kind == "csv" else _parse_json(text)
            if len(parsed) > 100:
                result.update(parsed)
                return result
        except Exception:
            continue
    return result
