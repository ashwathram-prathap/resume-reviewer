"""Finds contact details in text. Used to block review lines, so it prefers false alarms to misses."""
import re
import unicodedata

_SUFFIX = (r"Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Lane|Ln|Court|Ct|Crescent|Cres|Boulevard|Blvd|Way|Place|Pl|"
           r"Terrace|Square|Sq|Parkway|Pkwy|Circle|Cir|Trail|Highway|Hwy|Close|Gardens|Grove|Row")
_STATES = ("AL|AK|AZ|AR|CA|CO|CT|DE|DC|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|"
           "OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY")
_TLD = (r"(?:com|org|net|io|dev|me|app|ai|co|ca|uk|edu|gov|info|xyz|tech|site|de|fr|au|page|link|ly|gg|sh|"
        r"COM|ORG|NET|IO|DEV|ME|APP|AI|CO|CA|UK|EDU)")
_DOMAIN = rf"(?:[A-Za-z0-9-]+\.)+{_TLD}\b(?:/\S*)?"
_DIGIT_WORD = r"(?:zero|oh|one|two|three|four|five|six|seven|eight|nine|\d)"
# Product names that look like web addresses.
_NOT_DOMAINS = {"asp.net", "ado.net", "vb.net", "ml.net", "socket.io", "draw.io"}

_PATTERNS = {
    "email": re.compile(
        r"\S*@\S+|\S+\s*@\s*[\w-]+\.\w+"
        rf"|\S+\s*[\[(]?\s*\bat\b\s*[\])]?\s*(?:[\w-]+\s*[\[(]?\s*\bdot\b\s*[\])]?\s*\w+|{_DOMAIN})", re.I),
    "url": re.compile(rf"https?://\S+|\bwww\.\S+", re.I),
    "domain": re.compile(rf"(?<![\w.-]){_DOMAIN}"),
    "phone": re.compile(r"\d(?:[\s().\-‐-―−/·•,_*+|:]*\d){6,}"),
    "spelled phone": re.compile(rf"\b{_DIGIT_WORD}(?:[\s,.\-]+{_DIGIT_WORD}){{6,}}\b", re.I),
    "address": re.compile(
        rf"\b\d{{1,6}}[A-Za-z]?,?\s+(?:[A-Z0-9][\w'’.-]*\s+){{1,4}}(?i:{_SUFFIX})\b"
        r"|(?i:\b\d{1,6}[a-z]?,?\s+(?:[\w'’.-]+\s+){1,3}(?:street|avenue|boulevard|crescent|road|lane)\b)"
        r"|(?i:\b(?:apt|apartment|unit|suite|flat)\.?\s*#?\s*\d+\w*)|(?i:\bp\.?\s*o\.?\s*box\s*\d+)"),
    "postcode": re.compile(
        rf"(?i:\b[a-z]\d[a-z][ -]?\d[a-z]\d\b)|\b[A-Z]{{1,2}}\d[A-Z\d]?\s?\d[A-Z]{{2}}\b"
        rf"|\b(?:{_STATES}),?\s+\d{{5}}(?:-\d{{4}})?\b"),
}
_YEAR = r"(?:19|20)\d\d"
_BENIGN_PIECE = re.compile(rf"(?:\d{{1,2}}[/.])?{_YEAR}|\d{{1,3}}(?:,\d{{3}})+")


def normalise(text):
    """Fold look-alike characters and drop invisible ones, so they cannot hide a detail."""
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if c == "\n" or unicodedata.category(c)[0] != "C")


def _benign_number(s):
    """True for year ranges (2019 - 2023, 09/2019-05/2023) and thousands (10,000,000)."""
    pieces = re.split(r"[\s\-‐-―−|:•·()+]+|,(?!\d{3}(?!\d))", s)
    return all(_BENIGN_PIECE.fullmatch(p) for p in pieces if p)


def find(text):
    """Kinds of contact detail found by pattern alone."""
    text = normalise(text)
    kinds = []
    for kind, pat in _PATTERNS.items():
        for m in pat.finditer(text):
            if kind == "phone" and _benign_number(m[0]):
                continue
            if kind == "domain" and m[0].lower() in _NOT_DOMAINS:
                continue
            kinds.append(kind)
            break
    return kinds


def squash(s):
    return "".join(c for c in normalise(s).casefold() if c.isalnum())


def source_details(page_text):
    """Contact strings read from the page itself, squashed to letters and digits."""
    found = set()
    for line in normalise(page_text).split("\n"):
        labelled = re.match(r"\s*(?:home |mailing )?(?:address|phone|tel|mobile|cell|email|e-mail)\b\s*:?\s*(.+)", line, re.I)
        if labelled:
            line = labelled[1]
        elif not find(line):
            continue
        for part in re.split(r"[|•·;,\t]|\s{2,}", line):
            key = squash(part)
            if (find(part) or labelled or any(c.isdigit() for c in part)) and len(key) >= 5:
                found.add(key)
                digits = "".join(c for c in key if c.isdigit())
                if len(digits) >= 7:
                    found.add(digits[-7:])
    return found


def is_clean(text, details=frozenset()):
    """No contact pattern, and nothing copied from the page's own contact lines."""
    if find(text):
        return False
    squashed = squash(text)
    digits = "".join(c for c in squashed if c.isdigit())
    return not any(d in squashed or (d.isdigit() and d in digits) for d in details)
