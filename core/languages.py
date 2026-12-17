"""Catálogo mundial de idiomas (ISO 639-3) con metadatos curados.

Incluye los 7.923 idiomas del catálogo iso-codes instalado en el sistema y
metadatos útiles (nombre nativo, nombre en español, locale BCP-47, voz Edge
sugerida y alias de búsqueda) para los idiomas más estudiados. Cualquier otro
idioma funciona igual: se resuelve por su código ISO o su nombre.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from typing import Any

CATALOG_PATH = Path(__file__).resolve().parent / "languages.json"

# alpha3: (native, spanish name, bcp47, edge voice hint, aliases, popular order)
_CURATED: dict[str, tuple[str, str, str, str, tuple[str, ...], int]] = {
    "eng": ("English", "Inglés", "en-US", "en-US-AvaNeural", ("ingles", "inglés", "english"), 1),
    "spa": ("Español", "Español", "es-ES", "es-ES-ElviraNeural", ("castellano", "spanish"), 2),
    "rus": ("Русский", "Ruso", "ru-RU", "ru-RU-SvetlanaNeural", ("ruso", "russian", "русский", "russkiy"), 3),
    "bel": ("Беларуская", "Bielorruso", "be-BY", "", ("bielorruso", "belaruso", "byelorussian", "belarusian", "белорусский", "беларуская", "bielo ruso", "bielorrusa"), 4),
    "ukr": ("Українська", "Ucraniano", "uk-UA", "uk-UA-PolinaNeural", ("ucraniano", "ukrainian"), 5),
    "fra": ("Français", "Francés", "fr-FR", "fr-FR-DeniseNeural", ("frances", "francés", "french"), 6),
    "deu": ("Deutsch", "Alemán", "de-DE", "de-DE-KatjaNeural", ("aleman", "alemán", "german"), 7),
    "por": ("Português", "Portugués", "pt-BR", "pt-BR-FranciscaNeural", ("portugues", "portugués", "portuguese"), 8),
    "ita": ("Italiano", "Italiano", "it-IT", "it-IT-ElsaNeural", ("italian",), 9),
    "ara": ("العربية", "Árabe", "ar-SA", "ar-SA-ZariyahNeural", ("arabe", "árabe", "arabic"), 10),
    "zho": ("中文", "Chino mandarín", "zh-CN", "zh-CN-XiaoxiaoNeural", ("chino", "mandarin", "chinese"), 11),
    "yue": ("粵語", "Cantonés", "zh-HK", "zh-HK-HiuMaanNeural", ("cantonés", "cantonês", "cantonese"), 12),
    "jpn": ("日本語", "Japonés", "ja-JP", "ja-JP-NanamiNeural", ("japones", "japonés", "japanese"), 13),
    "kor": ("한국어", "Coreano", "ko-KR", "ko-KR-SunHiNeural", ("coreano", "korean"), 14),
    "hin": ("हिन्दी", "Hindi", "hi-IN", "hi-IN-SwaraNeural", ("hindi",), 15),
    "urd": ("اردو", "Urdu", "ur-PK", "", ("urdu",), 16),
    "ben": ("বাংলা", "Bengalí", "bn-IN", "bn-IN-TanishaaNeural", ("bengali", "bengalí"), 17),
    "pan": ("ਪੰਜਾਬੀ", "Punyabí", "pa-IN", "", ("punjabi", "punyabi", "punyabí"), 18),
    "mar": ("मराठी", "Maratí", "mr-IN", "mr-IN-AarohiNeural", ("marathi", "maratí"), 19),
    "guj": ("ગુજરાતી", "Guyaratí", "gu-IN", "gu-IN-DhwaniNeural", ("gujarati", "guyaratí"), 20),
    "tam": ("தமிழ்", "Tamil", "ta-IN", "ta-IN-PallaviNeural", ("tamil", "támil"), 21),
    "tel": ("తెలుగు", "Telugu", "te-IN", "te-IN-ShrutiNeural", ("telugu", "télugu"), 22),
    "kan": ("ಕನ್ನಡ", "Canarés", "kn-IN", "kn-IN-SapnaNeural", ("kannada", "canarés"), 23),
    "mal": ("മലയാളം", "Malabar", "ml-IN", "ml-IN-SobhanaNeural", ("malayalam", "malabar"), 24),
    "sin": ("සිංහල", "Cingalés", "si-LK", "si-LK-ThiliniNeural", ("sinhala", "cingalés"), 25),
    "nep": ("नेपाली", "Nepalí", "ne-NP", "ne-NP-HemkalaNeural", ("nepali", "nepalí"), 26),
    "fas": ("فارسی", "Persa", "fa-IR", "", ("persa", "farsi", "persian"), 27),
    "tur": ("Türkçe", "Turco", "tr-TR", "tr-TR-EmelNeural", ("turco", "turkish"), 28),
    "heb": ("עברית", "Hebreo", "he-IL", "he-IL-HilaNeural", ("hebreo", "hebrew"), 29),
    "vie": ("Tiếng Việt", "Vietnamita", "vi-VN", "vi-VN-HoaiMyNeural", ("vietnamita", "vietnamese"), 30),
    "tha": ("ไทย", "Tailandés", "th-TH", "th-TH-PremwadeeNeural", ("tailandes", "tailandés", "thai"), 31),
    "ind": ("Bahasa Indonesia", "Indonesio", "id-ID", "id-ID-GadisNeural", ("indonesio", "indonesian"), 32),
    "msa": ("Bahasa Melayu", "Malayo", "ms-MY", "ms-MY-YasminNeural", ("malayo", "malay"), 33),
    "fil": ("Filipino", "Filipino", "fil-PH", "fil-PH-BlessicaNeural", ("tagalo", "tagalog", "filipino"), 34),
    "tgl": ("Tagalog", "Tagalo", "fil-PH", "fil-PH-BlessicaNeural", ("tagalo", "tagalog"), 35),
    "swa": ("Kiswahili", "Suajili", "sw-KE", "sw-KE-ZuriNeural", ("swahili", "suajili", "kiswahili"), 36),
    "amh": ("አማርኛ", "Amárico", "am-ET", "am-ET-MekdesNeural", ("amarico", "amárico", "amharic"), 37),
    "hau": ("Harshen Hausa", "Hausa", "ha-NG", "", ("hausa",), 38),
    "yor": ("Èdè Yorùbá", "Yoruba", "yo-NG", "", ("yoruba", "yorubá"), 39),
    "ibo": ("Igbo", "Igbo", "ig-NG", "", ("igbo",), 40),
    "zul": ("isiZulu", "Zulú", "zu-ZA", "zu-ZA-ThandoNeural", ("zulu", "zulú"), 41),
    "afr": ("Afrikaans", "Afrikáans", "af-ZA", "af-ZA-AdriNeural", ("afrikaans", "afrikáans"), 42),
    "nld": ("Nederlands", "Neerlandés", "nl-NL", "nl-NL-ColetteNeural", ("holandes", "holandés", "neerlandes", "neerlandés", "dutch"), 43),
    "pol": ("Polski", "Polaco", "pl-PL", "pl-PL-ZofiaNeural", ("polaco", "polish"), 44),
    "ces": ("Čeština", "Checo", "cs-CZ", "cs-CZ-VlastaNeural", ("checo", "czech"), 45),
    "slk": ("Slovenčina", "Eslovaco", "sk-SK", "sk-SK-ViktoriaNeural", ("eslovaco", "slovak"), 46),
    "hun": ("Magyar", "Húngaro", "hu-HU", "hu-HU-NoemiNeural", ("hungaro", "húngaro", "hungarian"), 47),
    "ron": ("Română", "Rumano", "ro-RO", "ro-RO-AlinaNeural", ("rumano", "romanian"), 48),
    "bul": ("Български", "Búlgaro", "bg-BG", "bg-BG-KalinaNeural", ("búlgaro", "bulgaro", "bulgarian"), 49),
    "hrv": ("Hrvatski", "Croata", "hr-HR", "hr-HR-GabrijelaNeural", ("croata", "croatian"), 50),
    "srp": ("Српски", "Serbio", "sr-RS", "sr-RS-SophieNeural", ("serbio", "serbian"), 51),
    "slv": ("Slovenščina", "Esloveno", "sl-SI", "sl-SI-PetraNeural", ("esloveno", "slovenian"), 52),
    "mkd": ("Македонски", "Macedonio", "mk-MK", "", ("macedonio", "macedonian"), 53),
    "sqi": ("Shqip", "Albanés", "sq-AL", "sq-AL-AnilaNeural", ("albanes", "albanés", "albanian"), 54),
    "ell": ("Ελληνικά", "Griego", "el-GR", "el-GR-AthinaNeural", ("griego", "greek"), 55),
    "hye": ("Հայերեն", "Armenio", "hy-AM", "", ("armenio", "armenian"), 56),
    "kat": ("ქართული", "Georgiano", "ka-GE", "ka-GE-EkaNeural", ("georgiano", "georgian"), 57),
    "aze": ("Azərbaycan dili", "Azerbaiyano", "az-AZ", "az-AZ-BanuNeural", ("azerbaiyano", "azerbaijani"), 58),
    "kaz": ("Қазақ тілі", "Kazajo", "kk-KZ", "kk-KZ-AigulNeural", ("kazajo", "kazakh"), 59),
    "uzb": ("Oʻzbekcha", "Uzbeko", "uz-UZ", "uz-UZ-MadinaNeural", ("uzbeko", "uzbek"), 60),
    "mon": ("Монгол хэл", "Mongol", "mn-MN", "mn-MN-YesuiNeural", ("mongol", "mongolian"), 61),
    "khm": ("ខ្មែរ", "Jemer", "km-KH", "km-KH-SreymomNeural", ("khemer", "jemer", "khmer"), 62),
    "mya": ("မြန်မာဘာသာ", "Birmano", "my-MM", "my-MM-NilarNeural", ("burmese", "birmano", "myanmar"), 63),
    "lao": ("ລາວ", "Lao", "lo-LA", "lo-LA-KeomanyNeural", ("laosiano", "lao"), 64),
    "swe": ("Svenska", "Sueco", "sv-SE", "sv-SE-SofieNeural", ("sueco", "swedish"), 65),
    "dan": ("Dansk", "Danés", "da-DK", "da-DK-ChristelNeural", ("danes", "danés", "danish"), 66),
    "fin": ("Suomi", "Finés", "fi-FI", "fi-FI-NooraNeural", ("fines", "finés", "finnish"), 67),
    "nor": ("Norsk", "Noruego", "nb-NO", "nb-NO-PernilleNeural", ("noruego", "norwegian"), 68),
    "nob": ("Norsk bokmål", "Noruego bokmål", "nb-NO", "nb-NO-PernilleNeural", ("noruego", "norwegian"), 69),
    "isl": ("Íslenska", "Islandés", "is-IS", "is-IS-GudrunNeural", ("islandes", "islandés", "icelandic"), 70),
    "gle": ("Gaeilge", "Irlandés", "ga-IE", "ga-IE-OrlaNeural", ("irlandes", "irlandés", "irish"), 71),
    "cym": ("Cymraeg", "Galés", "cy-GB", "cy-GB-NiaNeural", ("gales", "galés", "welsh"), 72),
    "eus": ("Euskara", "Euskera", "eu-ES", "eu-ES-AinhoaNeural", ("vasco", "euskera", "basque"), 73),
    "cat": ("Català", "Catalán", "ca-ES", "ca-ES-AlbaNeural", ("catalan", "catalán", "valenciano"), 74),
    "glg": ("Galego", "Gallego", "gl-ES", "gl-ES-SabelaNeural", ("gallego", "galician"), 75),
    "lat": ("Latina", "Latín", "la", "", ("latin", "latín"), 76),
    "epo": ("Esperanto", "Esperanto", "eo", "", ("esperanto",), 77),
    "mlt": ("Malti", "Maltés", "mt-MT", "mt-MT-GraceNeural", ("maltes", "maltés", "maltese"), 78),
    "ltz": ("Lëtzebuergesch", "Luxemburgués", "lb-LU", "", ("luxemburgues", "luxemburgués", "luxembourgish"), 79),
    "bod": ("བོད་སྐད་", "Tibetano", "bo", "", ("tibetano", "tibetan"), 80),
    "lit": ("Lietuvių", "Lituano", "lt-LT", "lt-LT-OnaNeural", ("lituano", "lithuanian"), 81),
    "lav": ("Latviešu", "Letón", "lv-LV", "lv-LV-EveritaNeural", ("leton", "letón", "latvian"), 82),
    "est": ("Eesti", "Estonio", "et-EE", "et-EE-AnuNeural", ("estonio", "estonian"), 83),
}

# Build the catalog once at import time: alpha3 -> {alpha3, name, alpha2}.
_RAW: dict[str, dict[str, str]] = {}
try:
    for row in json.loads(CATALOG_PATH.read_text(encoding="utf-8")):
        if isinstance(row, list) and len(row) >= 3 and row[0]:
            _RAW[str(row[0])] = {
                "alpha3": str(row[0]),
                "name": str(row[1] or row[0]),
                "alpha2": str(row[2] or "").lower(),
            }
except Exception:
    _RAW = {}

if not _RAW:
    _RAW = {
        "eng": {"alpha3": "eng", "name": "English", "alpha2": "en"},
        "spa": {"alpha3": "spa", "name": "Spanish", "alpha2": "es"},
        "rus": {"alpha3": "rus", "name": "Russian", "alpha2": "ru"},
        "bel": {"alpha3": "bel", "name": "Belarusian", "alpha2": "be"},
    }

_POPULAR_IDS = [
    key
    for key, _ in sorted(
        ((k, v) for k, v in _CURATED.items() if v[5] > 0),
        key=lambda item: item[1][5],
    )
]

# Extra ISO entries that share a popular language's identity.
_ALIASES = {
    "fil": ("tgl",),
    "tgl": ("fil",),
    "nob": ("nor",),
    "nor": ("nob",),
    "zho": ("cmn",),
    "cmn": ("zho",),
}


def _fold(text: str) -> str:
    raw = unicodedata.normalize("NFKD", str(text or ""))
    raw = "".join(ch for ch in raw if not unicodedata.combining(ch))
    return " ".join(raw.casefold().split())


def _entry(alpha3: str) -> dict[str, Any]:
    alpha3 = str(alpha3 or "").strip().lower()
    raw = _RAW.get(alpha3) or {"alpha3": alpha3, "name": alpha3, "alpha2": ""}
    curated = _CURATED.get(alpha3)
    code = raw["alpha2"] or alpha3
    if curated:
        native, es_name, bcp47, voice_hint, aliases, _ = curated
        return {
            "id": alpha3,
            "code": code,
            "alpha3": alpha3,
            "name": raw["name"],
            "native": native,
            "es": es_name,
            "bcp47": bcp47 or code,
            "voice": voice_hint,
            "popular": alpha3 in _POPULAR_IDS,
            "_aliases": tuple(aliases),
        }
    return {
        "id": alpha3,
        "code": code,
        "alpha3": alpha3,
        "name": raw["name"],
        "native": raw["name"],
        "es": raw["name"],
        "bcp47": code,
        "voice": "",
        "popular": False,
        "_aliases": (),
    }


def _public(entry: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in entry.items() if not key.startswith("_")}


def count() -> int:
    return len(_RAW)


def default_language() -> dict[str, Any]:
    return _public(_entry("eng"))


def popular(limit: int | None = None) -> list[dict[str, Any]]:
    items = [_public(_entry(alpha3)) for alpha3 in _POPULAR_IDS if alpha3 in _RAW]
    return items[:limit] if limit else items


def is_english(language: Any) -> bool:
    if not isinstance(language, dict):
        language = resolve(language) or {}
    return language.get("id") == "eng" or language.get("code") == "en" or language.get("alpha3") == "eng"


def _build_index() -> list[tuple[dict[str, Any], list[str]]]:
    index: list[tuple[dict[str, Any], list[str]]] = []
    for alpha3 in _RAW:
        entry = _entry(alpha3)
        terms = [
            alpha3,
            entry["code"],
            entry["name"],
            entry["native"],
            entry["es"],
            *entry["_aliases"],
        ]
        index.append((entry, [_fold(term) for term in terms if term]))
    return index


_INDEX: list[tuple[dict[str, Any], list[str]]] | None = None


def search(query: str = "", limit: int = 60) -> list[dict[str, Any]]:
    global _INDEX
    query = str(query or "").strip()
    try:
        limit = max(1, min(int(limit), 200))
    except (TypeError, ValueError):
        limit = 60
    if not query:
        items = popular(limit)
        if len(items) < limit:
            seen = {item["id"] for item in items}
            for alpha3 in sorted(_RAW):
                if alpha3 in seen:
                    continue
                items.append(_public(_entry(alpha3)))
                if len(items) >= limit:
                    break
        return items

    if _INDEX is None:
        _INDEX = _build_index()
    folded = _fold(query)
    ranked: list[tuple[int, int, str, dict[str, Any]]] = []
    for entry, terms in _INDEX:
        best: int | None = None
        for term in terms:
            if not term:
                continue
            if term == folded:
                score = 0
            elif term.startswith(folded):
                score = 1
            elif folded in term:
                score = 2
            else:
                continue
            if best is None or score < best:
                best = score
            if best == 0:
                break
        if best is not None:
            ranked.append(
                (
                    best,
                    0 if entry["popular"] else 1,
                    entry["name"].casefold(),
                    entry,
                )
            )
    ranked.sort(key=lambda item: (item[0], item[1], item[2]))

    # Allow searching by alpha-3 code or exact name even if the language is not
    # in the main index for some reason.
    seen: set[str] = set()
    results: list[dict[str, Any]] = []
    for _, _, _, entry in ranked:
        if entry["id"] in seen:
            continue
        seen.add(entry["id"])
        results.append(_public(entry))
        if len(results) >= limit:
            break
    return results


def resolve(value: Any) -> dict[str, Any] | None:
    """Resuelve un idioma desde un id/código/nombre o un dict guardado."""
    if value is None or value == "":
        return None
    if isinstance(value, dict):
        for key in ("id", "alpha3", "code", "name", "native"):
            candidate = str(value.get(key) or "").strip()
            if not candidate:
                continue
            found = resolve(candidate)
            if found:
                return found
        if value.get("id") or value.get("code"):
            ident = str(value.get("id") or value.get("code") or "").strip().lower()
            code = str(value.get("code") or ident).strip().lower()
            return {
                "id": ident,
                "code": code,
                "alpha3": ident if len(ident) == 3 else code,
                "name": str(value.get("name") or ident),
                "native": str(value.get("native") or value.get("name") or ident),
                "es": str(value.get("es") or value.get("name") or ident),
                "bcp47": str(value.get("bcp47") or code),
                "voice": str(value.get("voice") or ""),
                "popular": False,
            }
        return None

    text = str(value).strip()
    if not text:
        return None
    lowered = text.casefold()
    if lowered in _RAW:
        return _public(_entry(lowered))
    if lowered in _CURATED:
        return _public(_entry(lowered))

    # alpha2 / fast exact matches
    for alpha3, raw in _RAW.items():
        if raw["alpha2"] and raw["alpha2"] == lowered:
            return _public(_entry(alpha3))
    folded = _fold(text)
    for alpha3, raw in _RAW.items():
        if _fold(raw["name"]) == folded:
            return _public(_entry(alpha3))
    for alpha3 in _POPULAR_IDS:
        if alpha3 not in _RAW:
            continue
        entry = _entry(alpha3)
        if any(_fold(term) == folded for term in (entry["native"], entry["es"], *entry["_aliases"])):
            return _public(entry)
    results = search(text, limit=5)
    return results[0] if results else None


def storage_entry(language: Any) -> dict[str, Any]:
    entry = resolve(language) or default_language()
    return {
        "id": entry["id"],
        "code": entry["code"],
        "alpha3": entry["alpha3"],
        "name": entry["name"],
        "native": entry["native"],
        "es": entry["es"],
        "bcp47": entry["bcp47"],
    }
