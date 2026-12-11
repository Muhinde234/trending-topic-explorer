"""Stage 3: label an article with one topic from its category names (lead paragraph as fallback).

Keyword lists were first written from the category names we scraped, then checked against
dictionaries. Lists marked CHECK still need a speaker of the language to read them: put
corrections here and re-run `python -m src.scrape --parse-only` (no network needed).

Rules
- Text is lower-cased and accents are removed (ọ́ -> o, ƙ -> k), so spelling variants match.
- A keyword matches at the start of a word: "siasa" matches "Siasa ya Kenya", not "wanasiasa"
  (we list "wanasiasa" itself).
- Each category votes for every topic it matches. "people" votes count half, so a footballer
  (sport + born in 1990) is "sport": we want what readers are interested in, not that it is
  a person. Ties go to the earlier topic in TOPICS.
"""
import re
import unicodedata

TOPICS = ["sport", "politics", "health", "education", "entertainment", "religion", "science",
          "people"]

# Every edition also uses these: many categories are English words or loanwords.
COMMON = {
    "sport": ["football", "soccer", "fifa", "uefa", "olymp", "athlet", "basketball", "tennis",
              "cricket", "boxing", "sport", "premier league", "la liga", "champions league",
              "afcon", "fc ", "club", "rugby", "cycling", "marathon"],
    "politics": ["politic", "president", "prime minister", "minister", "parliament", "election",
                 "government", "party", "war", "military", "army", "diplomat", "united nations", "navy", "naval", "warship",
                 "destroyer", "battle",
                 "african union", "governor", "monarch", "king", "queen", "colonial"],
    "health": ["health", "disease", "medicine", "medical", "virus", "hospital", "covid", "malaria",
               "hiv", "aids", "cholera", "ebola", "mpox", "cancer", "nutrition", "pandemic"],
    "education": ["education", "school", "university", "college", "exam", "student", "grammar",
                  "language", "alphabet", "literature", "dictionary"],
    "entertainment": ["music", "musician", "singer", "song", "album", "film", "movie", "actor",
                      "actress", "television", "tv series", "nollywood", "bongo flava", "rapper",
                      "hip hop", "afrobeat", "comedian", "dance", "game", "anime", "artist"],
    "religion": ["religion", "christian", "church", "islam", "muslim", "bible", "quran", "saint",
                 "pope", "catholic", "prophet", "god", "mosque", "ramadan", "christmas"],
    "science": ["science", "mathemat", "physics", "chemistry", "biology", "animal", "plant",
                "mammal", "bird", "insect", "astronom", "planet", "computer", "technology",
                "internet", "geology", "chemical", "element", "species", "integers",
                "numbers", "psychology"],
    "people": ["births", "deaths", "living people", "people from", "people"],
}

KEYWORDS = {
    "en": {   # English (most words are in COMMON above)
        "sport": ["association football", "footballers", "national football team", "nfl", "nba",
                  "formula one", "grand prix", "olympic", "wrestl", "golf", "fifa world cup"],
        "politics": ["politicians", "heads of state", "elections in", "political parties",
                     "conflicts in", "wars involving", "assassinat", "senators", "ambassadors"],
        "health": ["diseases", "deaths from", "epidemics", "medical", "drugs", "disorders"],
        "education": ["universities", "schools in", "examinations", "academics", "languages of"],
        "entertainment": ["films", "television series", "singers", "rappers", "albums", "songs",
                          "video games", "actors", "actresses", "youtubers", "streamers",
                          "netflix", "anime", "comics", "musicians", "bands"],
        "religion": ["christianity", "islam", "religious", "churches", "bishops", "clergy",
                     "hinduism", "buddhism", "judaism", "theology", "holidays"],
        "science": ["software", "spacecraft", "nasa", "space", "artificial intelligence",
                    "companies", "inventions", "mathematicians", "physicists", "scientists"],
        "people": ["births", "deaths", "living people", "people from"],
    },
    "fr": {   # French
        "sport": ["football", "footballeur", "joueur", "joueuse", "sportif", "sportive",
                  "championnat", "coupe du monde", "jeux olympiques", "équipe", "tennis",
                  "basket-ball", "rugby", "cyclisme", "athlétisme", "boxe", "formule 1"],
        "politics": ["politique", "personnalité politique", "président", "ministre", "député",
                     "sénateur", "élection", "parti politique", "partis politiques", "gouvernement", "guerre", "militaire",
                     "bataille", "porte-avions", "destroyer", "navire de guerre", "marine",
                     "diplomate", "monarque", "roi", "reine", "conflit", "coup d'état"],
        "health": ["santé", "maladie", "médecine", "médical", "épidémie", "pandémie",
                   "virus", "cancer", "hôpital", "trouble"],
        "education": ["éducation", "enseignement", "université", "école", "lycée", "examen",
                      "baccalauréat", "langue", "linguistique", "littérature", "grammaire"],
        "entertainment": ["film", "série télévisée", "téléréalité", "chanteur", "chanteuse",
                          "rappeur", "musicien", "album", "chanson", "acteur", "actrice",
                          "jeu vidéo", "animateur", "humoriste", "youtubeur", "émission"],
        "religion": ["religion", "christianisme", "catholique", "église", "islam", "musulman",
                     "bible", "coran", "saint", "pape", "évêque", "fête religieuse", "noël"],
        "science": ["science", "mathématique", "physique", "chimie", "biologie", "espèce",
                    "animal", "plante", "astronomie", "informatique", "technologie", "logiciel",
                    "entreprise", "spatial"],
        "people": ["naissance", "décès", "personnalité"],
    },
    "sw": {   # Swahili
        "sport": ["michezo", "mpira", "vilabu", "wanasoka", "wachezaji", "klabu", "ligi",
                  "riadha", "mpira wa kikapu", "ndondi", "olimpiki", "timu ya taifa"],
        "politics": ["siasa", "wanasiasa", "marais", "rais", "serikali", "bunge", "wabunge",
                     "uchaguzi", "vyama vya siasa", "vita", "jeshi", "mawaziri", "waziri",
                     "wafalme", "mfalme", "ukoloni", "historia ya"],
        "health": ["afya", "magonjwa", "ugonjwa", "tiba", "dawa", "hospitali", "virusi",
                   "lishe", "anatomia", "mwili wa binadamu"],
        "education": ["elimu", "shule", "vyuo vikuu", "chuo kikuu", "mitihani", "sarufi",
                      "lugha", "fasihi", "isimu", "methali", "kamusi"],
        "entertainment": ["muziki", "wanamuziki", "waimbaji", "nyimbo", "albamu", "filamu",
                          "waigizaji", "bongo flava", "taarab", "michezo ya video", "televisheni",
                          "vichekesho", "wasanii", "sanaa"],
        "religion": ["dini", "ukristo", "uislamu", "biblia", "kurani", "watakatifu", "kanisa",
                     "makanisa", "manabii", "mitume", "mapapa", "msikiti", "imani"],
        "science": ["sayansi", "saikolojia", "hisabati", "fizikia", "kemia", "biolojia", "wanyama", "mimea",
                    "ndege", "samaki", "wadudu", "mamalia", "teknolojia", "kompyuta", "elementi",
                    "astronomia", "sayari", "jiolojia"],
        "people": ["waliozaliwa", "waliofariki", "watu walio hai", "watu wa", "watu kutoka"],
    },
    "rw": {   # Kinyarwanda (CHECK)
        "sport": ["imikino", "siporo", "umupira w'amaguru", "umupira wamaguru", "abakinnyi",
                  "amakipe", "ikipe", "shampiyona", "amagare", "basketball"],
        "politics": ["politiki", "abanyapolitiki", "perezida", "abaperezida", "leta",
                     "inteko", "amatora", "minisitiri", "intambara", "ingabo", "abami",
                     "umwami", "jenoside", "amateka"],
        "health": ["ubuzima", "indwara", "ubuvuzi", "imiti", "ibitaro", "virusi", "imirire"],
        "education": ["uburezi", "amashuri", "ishuri", "kaminuza", "ibizamini", "ururimi",
                      "indimi", "ubuvanganzo", "ikibonezamvugo", "imigani"],
        "entertainment": ["umuziki", "abahanzi", "umuhanzi", "indirimbo", "filime", "sinema",
                          "abakinnyi ba filime", "imbyino", "televiziyo", "ubugeni"],
        "religion": ["idini", "amadini", "ubukirisitu", "ubukristu", "isilamu", "bibiliya",
                     "kiliziya", "itorero", "abatagatifu", "imana", "abahanuzi"],
        "science": ["siyansi", "ubumenyi", "imibare", "ubugenge", "ubutabire", "ibinyabuzima",
                    "inyamaswa", "ibimera", "inyoni", "udukoko", "ikoranabuhanga", "mudasobwa",
                    "imibumbe"],
        "people": ["abantu", "abavutse", "bavutse", "abapfuye", "abakiriho"],
    },
    "rn": {   # Kirundi (CHECK)
        "sport": ["imikino", "umupira w'amaguru", "abakinyi", "amakipe", "ikipe", "siporo"],
        "politics": ["politike", "abanyapolitike", "prezida", "reta", "leta", "inama nshingamateka",
                     "amatora", "minisitiri", "intambara", "igisirikare", "abami", "umwami",
                     "kahise", "amateka"],
        "health": ["amagara", "indwara", "ubuvuzi", "imiti", "ibitaro", "virusi"],
        "education": ["amashure", "ishure", "kaminuza", "indimi", "ururimi", "ubwenge"],
        "entertainment": ["umuziki", "abahanzi", "indirimbo", "filime", "imbyino", "akaranga"],
        "religion": ["idini", "amadini", "ubukirisu", "isilamu", "bibiliya", "ekleziya",
                     "imana", "abera"],
        "science": ["siyanse", "ubumenyi", "imibare", "ibikoko", "ibimera", "inyoni",
                    "ubuhinga", "mudasobwa"],
        "people": ["abantu", "bavutse", "abavutse", "bapfuye"],
    },
    "ha": {   # Hausa (CHECK)
        "sport": ["wasanni", "wasan", "kwallon kafa", "'yan kwallo", "yan kwallo", "kungiyar kwallo",
                  "gasar", "dan wasa", "'yan wasa", "yan wasa"],
        "politics": ["siyasa", "'yan siyasa", "yan siyasa", "shugaban kasa", "shugabannin",
                     "gwamnati", "gwamna", "gwamnoni", "majalisa", "zabe", "minista", "yaki",
                     "soja", "sarakuna", "sarki", "masarauta", "tarihi"],
        "health": ["lafiya", "cututtuka", "cuta", "magani", "magunguna", "asibiti", "kiwon lafiya"],
        "education": ["ilimi", "makaranta", "makarantu", "jami'a", "jami'o'i", "jarrabawa",
                      "harshe", "harsuna", "adabi", "nahawu"],
        "entertainment": ["fina-finai", "fim", "kannywood", "nollywood", "jarumai", "jarumi",
                          "jaruma", "mawaka", "mawaki", "waka", "wakoki", "kade-kade",
                          "nishadi", "barkwanci"],
        "religion": ["addini", "addinai", "musulunci", "kiristanci", "littafi mai tsarki",
                     "alkur'ani", "annabawa", "annabi", "masallaci", "coci", "sahabbai", "malamai"],
        "science": ["kimiyya", "lissafi", "dabbobi", "tsirrai", "tsuntsaye", "kwari",
                    "fasaha", "kwamfuta", "taurari", "duniya"],
        "people": ["haifaffun", "mutane", "rayayyun mutane", "mutuwar"],
    },
    "yo": {   # Yoruba (CHECK)
        "sport": ["ere idaraya", "idaraya", "boolu", "agbaboolu", "elere", "olympiki"],
        "politics": ["oselu", "oloselu", "aare", "ijoba", "gomina", "asofin", "idibo", "ogun",
                     "oba", "awon oba", "itan", "minisita"],
        "health": ["ilera", "arun", "oogun", "ile iwosan", "isegun"],
        "education": ["eko", "ile-iwe", "ile iwe", "yunifasiti", "ile-eko giga", "ede",
                      "litireso", "idanwo"],
        "entertainment": ["orin", "olorin", "akorin", "film", "filmu", "osere", "nollywood",
                          "sinima", "ere onise", "telifisan", "ijo"],
        "religion": ["esin", "isilamu", "kristiani", "kirisiteni", "bibeli", "kurani",
                     "ijo aguda", "orisa", "ifa", "woli", "mosalasi"],
        "science": ["sayensi", "imo sayensi", "isiro", "eranko", "ewe", "eye", "kokoro",
                    "imo ero", "komputa", "isedale", "irawo"],
        "people": ["ojoibi", "awon eniyan", "eniyan", "iku", "awon eniyan alaaye"],
    },
    "am": {   # Amharic (CHECK)
        "sport": ["ስፖርት", "እግር ኳስ", "ተጫዋቾች", "አትሌት", "ሩጫ", "ኦሎምፒክ", "ክለብ"],
        "politics": ["ፖለቲካ", "ፖለቲከኞች", "ፕሬዝዳንት", "ጠቅላይ ሚኒስትር", "መንግሥት", "መንግስት",
                     "ምርጫ", "ጦርነት", "ሠራዊት", "ንጉሥ", "ነገሥታት", "ታሪክ", "ፓርቲ"],
        "health": ["ጤና", "በሽታ", "በሽታዎች", "ሕክምና", "መድሃኒት", "ሆስፒታል", "ቫይረስ"],
        "education": ["ትምህርት", "ትምህርት ቤት", "ዩኒቨርሲቲ", "ፈተና", "ቋንቋ", "ቋንቋዎች", "ሥነ ጽሑፍ",
                      "ሰዋስው", "ፊደል"],
        "entertainment": ["ሙዚቃ", "ዘፋኝ", "ዘፋኞች", "ዘፈን", "ፊልም", "ፊልሞች", "ተዋናይ", "ቴሌቪዥን",
                          "ድራማ", "ሥነ ጥበብ"],
        "religion": ["ሃይማኖት", "ሀይማኖት", "ክርስትና", "እስልምና", "ኦርቶዶክስ", "ቤተ ክርስቲያን",
                     "መጽሐፍ ቅዱስ", "ቅዱሳን", "ነቢያት", "መስጊድ", "ቁርአን", "እግዚአብሔር", "ገዳም"],
        "science": ["ሳይንስ", "ሒሳብ", "ሂሳብ", "ፊዚክስ", "ኬሚስትሪ", "ባዮሎጂ", "እንስሳት", "እፅዋት",
                    "አዕዋፍ", "ወፎች", "ቴክኖሎጂ", "ኮምፒዩተር", "ፕላኔት"],
        "people": ["ሰዎች", "የተወለዱ", "ልደቶች", "የሞቱ", "በሕይወት ያሉ"],
    },
    "so": {   # Somali (CHECK)
        "sport": ["ciyaaraha", "ciyaar", "kubadda cagta", "kubad", "ciyaaryahan", "ciyaartoy",
                  "orod", "kooxda"],
        "politics": ["siyaasad", "siyaasi", "siyaasiyiin", "madaxweyne", "ra'iisul wasaare",
                     "dowlad", "dawlad", "baarlamaan", "doorasho", "wasiir", "dagaal", "ciidan",
                     "boqor", "taariikh", "xisbi"],
        "health": ["caafimaad", "cudur", "cudurro", "daawo", "isbitaal", "fayras", "nafaqo"],
        "education": ["waxbarasho", "dugsi", "iskuul", "jaamacad", "imtixaan", "luqad", "af ",
                      "suugaan", "naxwe"],
        "entertainment": ["muusig", "hees", "heeso", "fanaan", "fanaaniin", "filim", "filimo",
                          "jilaa", "telefishan", "riwaayad", "maaweelo"],
        "religion": ["diin", "diinta", "islaam", "islaamka", "masiixi", "kitaab", "quraan",
                     "nabi", "nebi", "masaajid", "saxaabi", "culimo", "eebbe"],
        "science": ["saynis", "sayniska", "xisaab", "fiisigis", "kimistari", "bayoloji",
                    "xayawaan", "xoolo", "dhir", "shimbir", "teknoloji", "kombiyuutar", "meere",
                    "cilmi"],
        "people": ["dadka", "dhashay", "dhimasho", "dhintay", "dad nool"],
    },
    "zu": {   # Zulu (CHECK)
        "sport": ["ezemidlalo", "imidlalo", "ibhola", "ibhola lezinyawo", "abadlali", "iqembu",
                  "amaqembu"],
        "politics": ["ezombusazwe", "ezepolitiki", "ipolitiki", "usopolitiki", "osopolitiki",
                     "umongameli", "uhulumeni", "ukhetho", "iphalamende", "impi", "inkosi",
                     "amakhosi", "umlando", "undunankulu", "ungqongqoshe"],
        "health": ["ezempilo", "impilo", "izifo", "isifo", "umuthi", "imithi", "isibhedlela",
                   "igciwane"],
        "education": ["imfundo", "isikole", "izikole", "inyuvesi", "ulimi", "izilimi",
                      "uhlelo lolimi", "izincwadi", "ukuhlolwa"],
        "entertainment": ["umculo", "abaculi", "umculi", "izingoma", "ingoma", "amafilimu",
                          "ifilimu", "abalingisi", "umabonakude", "ubuciko", "imidlalo yaseshashalazini"],
        "religion": ["inkolo", "ezenkolo", "ubukristu", "ubukrestu", "ubuSulumane", "ibhayibheli",
                     "isonto", "amasonto", "abangcwele", "unkulunkulu", "umprofethi"],
        "science": ["isayensi", "isayense", "izibalo", "ifiziksi", "ikhemistri", "ibhayoloji",
                    "izilwane", "izitshalo", "izinyoni", "izinambuzane", "ubuchwepheshe",
                    "ikhompyutha", "amaplanethi"],
        "people": ["abantu", "abazalwa", "abazalwe", "abashona", "abaphilayo"],
    },
    "ig": {   # Igbo (CHECK)
        "sport": ["egwuregwu", "bọọlụ", "bolu", "ndị egwuregwu", "otu egwuregwu"],
        "politics": ["ndọrọ ndọrọ ọchịchị", "ọchịchị", "onye isi ala", "gọọmentị", "gomenti",
                     "gọvanọ", "ntuli aka", "agha", "ndị agha", "eze", "akụkọ ihe mere eme",
                     "mịnịsta"],
        "health": ["ahụike", "ahuike", "ọrịa", "oria", "ọgwụ", "ogwu", "ụlọ ọgwụ", "nri"],
        "education": ["mmụta", "agụmakwụkwọ", "ụlọ akwụkwọ", "mahadum", "asụsụ", "asusu",
                      "akwụkwọ", "ule"],
        "entertainment": ["egwu", "ndị egwu", "onye egwu", "abụ", "fim", "ihe nkiri", "nollywood",
                          "onye nkiri", "ndị nkiri", "telivishọn", "ekwe"],
        "religion": ["okpukpe", "okpukperechi", "nzukọ", "chọọchị", "ụka", "baịbụl", "bible",
                     "alakụba", "islam", "chukwu", "ndị nsọ", "onye amụma"],
        "science": ["sayensị", "sayensi", "mgbakọ na mwepụ", "anụmanụ", "anumanu", "osisi",
                    "nnụnụ", "ụmụ ahụhụ", "nkà na ụzụ", "kọmputa"],
        "people": ["ndị a mụrụ", "ọmụmụ", "ndị mmadụ", "mmadụ", "ndị nwụrụ"],
    },
    "ln": {   # Lingala (CHECK; many categories are French)
        "sport": ["masano", "lisano", "motópi", "motopi", "ndembo", "football", "sport", "équipe"],
        "politics": ["politiki", "politique", "mokonzi", "bakonzi", "guvernema", "gouvernement",
                     "pulezida", "président", "ministre", "bitumba", "etumba", "ebandeli", "histoire",
                     "lisolo"],
        "health": ["bokolongono", "bokono", "maladie", "nkisi", "lopitalo", "santé", "virus"],
        "education": ["boyekoli", "eteyelo", "iniversite", "université", "école", "lokota",
                      "minoko", "langue", "examen"],
        "entertainment": ["miziki", "musique", "bayembi", "moyembi", "loyembo", "nzembo", "filme",
                          "film", "chanteur", "acteur", "rumba"],
        "religion": ["losambo", "mangomba", "lingomba", "eklezya", "église", "biblia", "bible",
                     "nzambe", "islam", "catholique", "saint", "basantu"],
        "science": ["siansi", "science", "mathématique", "nyama", "banyama", "milona", "plante",
                    "ndeke", "animal", "informatique", "technologie"],
        "people": ["bato", "babotama", "naissance", "décès", "personnalité"],
    },
}


def normalise(text):
    """Lower-case, remove accents and tone marks, map hooked letters to plain ones."""
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return text.translate(str.maketrans("ƙɗɓƴɛɔŋ’ʼ`", "kdbyeon'''")).replace("_", " ")


def _patterns(edition):
    lists = {t: COMMON.get(t, []) + KEYWORDS.get(edition, {}).get(t, []) for t in TOPICS}
    return {t: re.compile(r"(?<!\w)(?:" + "|".join(re.escape(normalise(k)) for k in kws) + ")")
            for t, kws in lists.items() if kws}


_cache = {}


def votes(edition, texts):
    pats = _cache.setdefault(edition, _patterns(edition))
    score = dict.fromkeys(TOPICS, 0.0)
    for text in texts:
        t = normalise(text)
        for topic, pat in pats.items():
            if pat.search(t):
                score[topic] += 0.5 if topic == "people" else 1.0
    return score


def best(score):
    top = max(score.values())
    return next(t for t in TOPICS if score[t] == top) if top > 0 else None


def label(edition, categories, lead=""):
    """(topic, where it came from): from the categories, else the lead, else 'other'."""
    topic = best(votes(edition, categories))
    if topic:
        return topic, "categories"
    topic = best(votes(edition, [lead[:400]])) if lead else None
    return (topic, "lead") if topic else ("other", "none")
