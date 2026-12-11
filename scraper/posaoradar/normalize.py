"""Text normalisation (prd.md §6.1) and parsers for dates, experience and salary.

Every matching rule runs on *normalised* text: Cyrillic transliterated to Latin, diacritics
folded, lower-cased, punctuation replaced by spaces. The original text is kept for display.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta

from posaoradar.models import SNIPPET_MAX, Salary

# --- 1. Transliteration and folding ---------------------------------------------------------

# Serbian Cyrillic -> Latin. Folding then turns "đ" into "dj", "š" into "s" and so on.
_CYRILLIC = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "ђ": "đ", "е": "e", "ж": "ž",
    "з": "z", "и": "i", "ј": "j", "к": "k", "л": "l", "љ": "lj", "м": "m", "н": "n",
    "њ": "nj", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "ћ": "ć", "у": "u",
    "ф": "f", "х": "h", "ц": "c", "ч": "č", "џ": "dž", "ш": "š",
}  # fmt: skip
_CYRILLIC_TABLE = str.maketrans(_CYRILLIC)

_NOT_WORD_CHARS = re.compile(r"[^a-z0-9#+.~]+")
_DIGIT_RANGE_DASH = re.compile(r"(?<=\d)\s*[-–—]\s*(?=\d)")
_DECIMAL_COMMA = re.compile(r"(?<=\d),(?=\d)")


def transliterate(text: str) -> str:
    """Serbian Cyrillic to Latin. Latin input passes through unchanged."""
    return text.lower().translate(_CYRILLIC_TABLE)


def fold_diacritics(text: str) -> str:
    """č/ć -> c, š -> s, ž -> z, đ -> dj. Works on already lower-cased text."""
    text = text.replace("đ", "dj")
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def normalize_text(text: str) -> str:
    """The §6.1 pipeline: transliterate, fold, lower-case, collapse whitespace and punctuation.

    ``#``, ``+`` and ``.`` survive (``c#``, ``c++``, ``.net``). A dash between two digits
    survives as ``~`` so that ranges such as "3-5 godina" stay readable.
    """
    text = transliterate(text)
    text = fold_diacritics(text)
    text = _DECIMAL_COMMA.sub(".", text)
    text = _DIGIT_RANGE_DASH.sub("~", text)
    text = _NOT_WORD_CHARS.sub(" ", text)
    return " ".join(text.split())


# --- 2. Term matching ------------------------------------------------------------------------


@dataclass(frozen=True)
class Term:
    """One config term compiled to a regular expression.

    ``programer`` matches at the start of a word (so "programera" matches too).
    ``=qa`` must be a whole word.
    """

    label: str
    pattern: re.Pattern[str]

    def found_in(self, normalized_text: str) -> bool:
        return self.pattern.search(normalized_text) is not None


def compile_term(raw: str) -> Term:
    whole_word = raw.startswith("=")
    body = normalize_text(raw.removeprefix("="))
    if not body:
        raise ValueError(f"empty term: {raw!r}")
    pattern = r"(?<![a-z0-9])" + re.escape(body)
    if whole_word:
        pattern += r"(?![a-z0-9])"
    return Term(label=body, pattern=re.compile(pattern))


def compile_terms(raw_terms: list[str]) -> list[Term]:
    return [compile_term(t) for t in raw_terms]


def matching_terms(normalized_text: str, terms: list[Term]) -> list[str]:
    """Labels of all terms that occur in the (already normalised) text."""
    return [t.label for t in terms if t.found_in(normalized_text)]


# --- 3. Dates and deadlines (FR-11) ---------------------------------------------------------

_DMY = re.compile(r"(?<!\d)(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{4})(?!\d)")
_DO_DM = re.compile(r"\bdo\s+(\d{1,2})/(\d{1,2})(?!\d|/)", re.IGNORECASE)

_NUMBER_WORDS: dict[str, int] = {
    "jedan": 1, "jedna": 1, "jedno": 1, "jednu": 1, "dva": 2, "dve": 2, "tri": 3,
    "cetiri": 4, "pet": 5, "sest": 6, "sedam": 7, "osam": 8, "devet": 9, "deset": 10,
    "jedanaest": 11, "dvanaest": 12, "trinaest": 13, "cetrnaest": 14, "petnaest": 15,
    "sesnaest": 16, "sedamnaest": 17, "osamnaest": 18, "devetnaest": 19, "dvadeset": 20,
    "trideset": 30,
}  # fmt: skip
_WORDS_ALTERNATION = "|".join(sorted(_NUMBER_WORDS, key=len, reverse=True))
_NUM = rf"(?:\d+(?:\.\d+)?|{_WORDS_ALTERNATION})"

_RELATIVE_DEADLINE = re.compile(
    rf"\brok\b[^.]{{0,120}}?\b(?P<n>{_NUM})\s+(?:radnih\s+)?dana?\s+od\s+dana\s+"
    r"(?:objavljivanja|oglasavanja|objave)"
)


def parse_number(token: str) -> float | None:
    """A digit string ("2", "1.5") or a normalised Serbian number word ("osam") to a number."""
    token = token.strip()
    if token in _NUMBER_WORDS:
        return float(_NUMBER_WORDS[token])
    try:
        return float(token)
    except ValueError:
        return None


def parse_dmy(text: str) -> date | None:
    """First ``25.12.2026`` / ``25.12.2026.`` style date in the text, or None if invalid."""
    match = _DMY.search(text)
    if match is None:
        return None
    day, month, year = (int(g) for g in match.groups())
    try:
        return date(year, month, day)
    except ValueError:
        return None


def parse_dmy_range(text: str) -> tuple[date | None, date | None]:
    """``07.12.2026. - 07.01.2027.`` -> (publication, deadline)."""
    found: list[date] = []
    for match in _DMY.finditer(text):
        day, month, year = (int(g) for g in match.groups())
        try:
            found.append(date(year, month, day))
        except ValueError:
            continue
    first = found[0] if len(found) >= 1 else None
    second = found[1] if len(found) >= 2 else None
    return first, second


def parse_deadline(text: str, today: date, published: date | None = None) -> date | None:
    """Deadline from Serbian wording: ``25.12.2026.``, ``do 19/12`` or "rok ... osam dana".

    ``today`` fills in the missing year of ``do 19/12`` (a deadline is never far in the past).
    ``published`` is the base for relative deadlines ("osam dana od dana objavljivanja").
    """
    full = parse_dmy(text)
    if full is not None:
        return full
    short = _DO_DM.search(text)
    if short is not None:
        day, month = int(short.group(1)), int(short.group(2))
        for year in (today.year, today.year + 1):
            try:
                candidate = date(year, month, day)
            except ValueError:
                return None
            if candidate >= today - timedelta(days=180):
                return candidate
        return None
    relative = _RELATIVE_DEADLINE.search(normalize_text(text))
    if relative is not None and published is not None:
        days = parse_number(relative.group("n"))
        if days is not None:
            return published + timedelta(days=int(days))
    return None


# --- 4. Required experience (§6.5) ----------------------------------------------------------

_EXPERIENCE_WORDS = re.compile(r"iskustv|experience|\bstaz")
_YEARS = re.compile(
    rf"(?<![a-z0-9])(?P<n1>{_NUM})(?P<plus>\+)?(?:~(?P<n2>{_NUM}))?\s*"
    r"(?P<unit>godin\w*|god\b|years?|yrs?|mesec\w*|months?)"
)
_NO_EXPERIENCE = re.compile(
    r"\bbez (?:radnog )?iskustva|\bno (?:prior |previous )?experience"
    r"|\bwithout (?:prior )?experience|iskustvo nije (?:neophodno|potrebno|bitno|obavezno)"
    r"|iskustv\w* nije (?:neophodn|potrebn|bitn|obavezn)|nije potrebn\w* (?:radno )?iskustvo"
    r"|experience (?:is )?not required|\bnije (?:bitno|vazno)\b"
)
_WINDOW = 80


def parse_required_years(text: str) -> float | None:
    """Minimum experience in years, or None if the text states none.

    Several mentions: the smallest wins (recall first: "2 years Java, 5 desirable" is 2).
    "no experience" wording means 0. Months count as a fraction of a year.
    A number only counts when "experience" appears within 80 characters of it.
    """
    norm = normalize_text(text)
    if _NO_EXPERIENCE.search(norm):
        return 0.0
    candidates: list[float] = []
    for match in _YEARS.finditer(norm):
        window = norm[max(0, match.start() - _WINDOW) : match.end() + _WINDOW]
        if _EXPERIENCE_WORDS.search(window) is None:
            continue
        low = parse_number(match.group("n1"))
        if low is None:
            continue
        if match.group("unit").startswith(("mesec", "month")):
            low = low / 12
        candidates.append(round(low, 2))
    return min(candidates) if candidates else None


# --- 5. Salary (FR-12) ----------------------------------------------------------------------

_CURRENCIES = {
    "eur": "EUR", "€": "EUR", "evra": "EUR", "evro": "EUR", "rsd": "RSD", "din": "RSD",
    "dinara": "RSD", "usd": "USD", "$": "USD", "gbp": "GBP", "chf": "CHF",
}  # fmt: skip
_AMOUNT = r"\d[\d.,\s]*\d|\d"
_CUR = r"eur|€|evra|evro|rsd|dinara|din\.?|usd|\$|gbp|chf"
_SALARY_AFTER = re.compile(
    rf"(?P<a>{_AMOUNT})\s*(?:[-–]|do|to)?\s*(?P<b>{_AMOUNT})?\s*(?P<cur>{_CUR})(?![a-z])",
    re.IGNORECASE,
)
_SALARY_BEFORE = re.compile(
    rf"(?P<cur>€|\$|eur|usd|gbp|chf|rsd)\s*(?P<a>{_AMOUNT})(?:\s*[-–]\s*(?P<b>{_AMOUNT}))?",
    re.IGNORECASE,
)


def parse_amount(token: str) -> float | None:
    """``1.500`` -> 1500, ``1,500.50`` -> 1500.5, ``1500,5`` -> 1500.5, ``2 000`` -> 2000."""
    token = token.strip().replace(" ", "")
    if not token:
        return None
    if "," in token and "." in token:
        decimal_sep = "," if token.rfind(",") > token.rfind(".") else "."
        thousands_sep = "." if decimal_sep == "," else ","
        token = token.replace(thousands_sep, "").replace(decimal_sep, ".")
    elif "," in token or "." in token:
        sep = "," if "," in token else "."
        head, _, tail = token.rpartition(sep)
        if len(tail) == 3 and head.replace(sep, "").isdigit():
            token = token.replace(sep, "")
        else:
            token = head.replace(sep, "") + "." + tail
    try:
        return float(token)
    except ValueError:
        return None


def parse_salary(text: str) -> Salary | None:
    """Range, currency, net/gross and period when the ad publishes a salary."""
    if not text.strip():
        return None
    lowered = fold_diacritics(transliterate(text))
    match = _SALARY_AFTER.search(lowered) or _SALARY_BEFORE.search(lowered)
    if match is None:
        return None
    low = parse_amount(match.group("a"))
    high = parse_amount(match.group("b") or "")
    if low is None:
        return None
    if high is not None and high < low:
        low, high = high, low
    currency_key = match.group("cur").rstrip(".")
    net: bool | None = None
    if re.search(r"\bneto\b|\bnet\b", lowered):
        net = True
    elif re.search(r"\bbruto\b|\bgross\b", lowered):
        net = False
    period: str | None = None
    if re.search(r"mesec|month|/mo\b", lowered):
        period = "month"
    elif re.search(r"godisnje|year|annual|/god", lowered):
        period = "year"
    elif re.search(r"\bsat\b|hour|po satu", lowered):
        period = "hour"
    return Salary(
        min=low,
        max=high if high is not None else low,
        currency=_CURRENCIES.get(currency_key, currency_key.upper()),
        net=net,
        period=period,
    )


# --- 6. Snippets: a public feed must not carry contact details (§7.5) -----------------------

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?<![\w.])(?:\+|00|0)\d[\d\s/()-]{6,}\d(?![\w.])")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
_URL = re.compile(r"https?://\S+|www\.\S+")


def sanitize_snippet(text: str, max_len: int = SNIPPET_MAX) -> str:
    """Whitespace-collapsed text without sentences that hold e-mail addresses or phone numbers.

    The result is at most ``max_len`` characters and cut at a word boundary.
    """
    kept: list[str] = []
    for part in _SENTENCE_SPLIT.split(text):
        sentence = part.strip()
        if not sentence or _EMAIL.search(sentence) or _PHONE.search(sentence):
            continue
        kept.append(_URL.sub("", sentence).strip())
    cleaned = " ".join(" ".join(kept).split())
    if len(cleaned) <= max_len:
        return cleaned
    cut = cleaned[: max_len - 1]
    if " " in cut:
        cut = cut[: cut.rfind(" ")]
    return cut.rstrip(" ,;:-") + "…"
