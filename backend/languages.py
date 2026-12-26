import json
import unicodedata
from pathlib import Path
from typing import Literal

LANGUAGES = json.loads(Path(__file__).with_name("languages.json").read_text(encoding="utf-8"))
LanguageCode = Literal[*LANGUAGES]


def normalize(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


PRODUCT_NAMES = {
    "Chocolate Cake": {"చాక్లెట్ కేకులు", "ಚಾಕಲೇಟ್ ಕೇಕ್", "চকোলেট কেক", "ଚକୋଲେଟ କେକ",
                       "चॉकलेट केक्स", "சாக்லேட் கேக்குகள்", "ചോക്ലേറ്റ് കേക്കുകൾ"},
    "Vanilla Cake": {"వెనిల్లా కేకులు", "वेनिला केक", "வனிலா கேக்"},
    "Milk Bun": {"మిల్క్ బన్స్", "मिल्क बन्स"},
    "Butter Biscuits": {"बटर बिस्किट", "బటర్ బిస్కెట్"},
}
UNIT_NAMES = {}
for language in LANGUAGES.values():
    for product, alias in language["products"].items():
        PRODUCT_NAMES[product].add(alias)
    for unit in ("kg", "piece"):
        UNIT_NAMES[normalize(language[unit])] = unit
