"""Finds contact details in text. Used to block review lines, so it prefers false alarms to misses."""
import re
import unicodedata

_SUFFIX = (r"Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Lane|Ln|Court|Ct|Crescent|Cres|Boulevard|Blvd|Way|Place|Pl|"
           r"Terrace|Square|Sq|Parkway|Pkwy|Circle|Cir|Trail|Highway|Hwy|Close|Gardens|Grove|Row")
# Street words that are also ordinary words: only counted when written with a capital.
_SUFFIX_CAP = r"Mews|Walk|Parade|Pde|Quay|Plaza|Rise|Heights|Hill|View|Alley|Wharf|Green|Park|Path|Esplanade|Promenade|Sokak|Marg|Nagar"
_STATES = ("AL|AK|AZ|AR|CA|CO|CT|DE|DC|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|"
           "OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY")
_TLD = r"(?:com|org|net|io|dev|me|app|ai|co|ca|uk|edu|gov|info|xyz|tech|site|de|fr|au|page|link|ly|gg|sh|in|us|eu|nl)"
_DIGIT_WORD = r"(?:\b(?:zero|oh|one|two|three|four|five|six|seven|eight|nine)\b|\d)"
# Product and employer names that look like web addresses. One followed by "/" is still blocked.
_NOT_DOMAINS = {"asp.net", "ado.net", "vb.net", "ml.net", "socket.io", "draw.io", "fly.io", "sentry.io", "crates.io",
                "codecov.io", "otter.ai", "scale.ai", "c3.ai", "last.fm", "twitch.tv", "repl.it", "notion.so",
                "booking.com", "salesforce.com", "amazon.com", "monday.com", "crypto.com", "hotels.com"}
# Endings of file and library names (Node.js, cv.pdf), which are not web addresses.
_NOT_TLDS = {"js", "ts", "jsx", "tsx", "py", "md", "rb", "kt", "cs", "go", "pdf", "doc", "docx", "txt", "png", "jpg", "jpeg",
             "gif", "svg", "html", "htm", "css", "cpp", "hpp", "json", "csv", "xls", "xlsx", "ppt", "pptx", "tex", "yaml",
             "yml", "xml", "java", "exe", "sql", "ipynb", "php", "swift"}
_SHORT_HOSTS = {"t.me", "t.co", "x.com", "g.co"}
_PLATFORM = (r"github|gitlab|bitbucket|linkedin|twitter|instagram|telegram|discord|skype|behance|dribbble|kaggle|medium|"
             r"leetcode|hackerrank|devpost|codepen|tiktok|youtube|facebook|whatsapp|wechat|snapchat|mastodon|bluesky|reddit|"
             r"signal|stack ?overflow|orcid|twitch|viber|codeforces|codechef|topcoder|steam|hugging ?face|xbox|psn|replit|pinterest|"
             r"tumblr|soundcloud|vimeo|researchgate|weibo|ig|fb|gh")
# Hyphenated words that often follow "GitHub" or "LinkedIn" in advice and are not user names.
_COMPOUNDS = {"open-source", "full-stack", "front-end", "back-end", "side-project", "side-projects", "real-time", "hands-on",
              "end-to-end", "self-taught", "well-documented", "cross-platform", "long-term", "peer-reviewed", "day-to-day",
              "in-depth", "up-to-date", "version-control", "pull-request", "pull-requests", "co-authored", "third-party",
              "built-in", "large-scale", "small-scale", "non-profit", "in-house", "low-level", "high-level", "data-driven",
              "test-driven", "object-oriented", "first-year", "second-year", "e-commerce", "user-facing", "web-based"}
_YEAR = r"(?:19|20)\d\d"
_STREET_EU = (r"stra(?:ß|ss)e|straat|str\.|(?<=\w{3})(?:gasse|weg|platz|allee|laan|plein|gracht|vej|gatan|gata|vägen)"
              r"|\b(?:allee|gasse|platz|laan|plein|gracht|gatan|utca|sokak)")
_CAPS = r"[A-ZÀ-Þ][\w'’-]*"

_PATTERNS = {
    "email": re.compile(
        r"@|[\[({<]\s*at\s*[\])}>]|\w\(a\)\w|-at-|\bat sign\b"
        r"|\bat\b\s*[\])]?\s*[\w-]+\s*[\[(]?\s*\bdot\b", re.I),
    "url": re.compile(
        r"https?://|\bwww\.|\b(?:ftp|hxxps?|mailto|tel)\s*:|\[\.\]|\(\.\)|[\[({<]\s*dot\s*[\])}>]"
        rf"|\bdot\s+{_TLD}\b|\w\s+\.\s*(?-i:(?!NET\b)){_TLD}\b|\b\d{{1,3}}(?:\.\d{{1,3}}){{3}}\b", re.I),
    "domain": re.compile(r"(?<![\w.@-])[\w-]+(?:\.[\w-]+)+"),
    "phone": re.compile(r"\d(?:[\s().\-‐-―−/·•,_*+|:]*\d){6,}"),
    "spelled phone": re.compile(rf"{_DIGIT_WORD}(?:[\s,.\-]*{_DIGIT_WORD}){{6,}}", re.I),
    "vanity phone": re.compile(r"\b(?:1-\d{3}|8\d\d)-[A-Z]{4,}\b"),
    "address": re.compile(
        rf"\b\d{{1,6}}[A-Za-z]?,?\s+(?:[A-Z0-9][\w'’.-]*\s+){{1,4}}(?:(?i:{_SUFFIX})|{_SUFFIX_CAP})\b"
        r"|(?i:\b\d{1,6}[a-z]?,?\s+(?:[\w'’.-]+\s+){1,3}(?:street|avenue|boulevard|crescent|road|lane|st|ave|rd|blvd|ln|hwy|pkwy)\b)"
        r"|(?i:\b(?:apt|apartment|unit|suite|flat)\.?\s*#?\s*\d+\w*)|(?i:\bp\.?\s*o\.?\s*box\s*\d+)"
        # a street name without its number, a floor
        rf"|\b{_CAPS}\s+(?:Street|Road|Avenue|Lane|Boulevard|Crescent)\b"
        r"|(?i:\b\d{1,3}(?:st|nd|rd|th)\s+floor\b|\bfloor\s+\d{1,3}\b)|\b(?:Ground|First|Second|Third|Fourth|Fifth|Sixth|Seventh|Eighth|Ninth|Tenth)\s+Floor\b"
        # 1200 West Georgia
        r"|(?i:\b\d{2,6}\s+(?:north|south|east|west)\s+(?!americ|afric|asia|europ|coast|korea|carolina|dakota|region|side)[a-z])"
        # Hauptstraße 5, Kerkstraat 12
        rf"|(?i:(?:{_STREET_EU})\s+\d{{1,4}}[a-z]?\b)"
        # Calle Mayor 5, ul. Przykladowa 5, Via Roma 10
        r"|(?i:\b(?:rue|calle|avenida|avda\.?|paseo|carrer|viale|piazza|rua|travessa|ulica|ul\.)\s+(?:[\w'’.-]+,?\s+){1,4}\d{1,4}\b)"
        rf"|\b(?:Via|Avenue|Boulevard|Corso|Plaza)\s+(?:(?:de|del|della|di|du|des|la|le|les)\s+|(?:dell|d|l)['’])*{_CAPS}(?:\s+{_CAPS}){{0,2}},?\s+\d{{1,4}}\b"
        # 12 rue de la Paix
        r"|(?i:\b\d{1,4}(?:\s*(?:bis|ter))?,?\s+(?:rue|boulevard|bd|chemin|allée|impasse|quai|avenue)\s+\w)"
        # room, rural route, plot and house numbers; C/ Ejemplo 12; Jalan Contoh; Minato-ku
        r"|(?i:\b(?:rm|room|box|rr|plot|sector|blk|h\.?\s?no|house no|door no)\b\.?\s*#?\s*\d+)|(?i:\bprivate bag\b|\bgeneral delivery\b|\b(?:postfach|apartado|casilla)\s*\d)"
        rf"|\bC/\s*{_CAPS}(?:\s+[\w'’.-]+){{0,3}},?\s+\d{{1,4}}\b|\b(?:Lorong|Jalan|Jln\.?)\s+{_CAPS}|\b{_CAPS}-(?:ku|shi|cho|gun|dong|gu)\b"),
    "postcode": re.compile(
        rf"(?i:\b[a-z]\d[a-z][ -]?\d[a-z]\d\b)|\b[A-Z]{{1,2}}\d[A-Z\d]?\s?\d[A-Z]{{2}}\b"
        rf"|\b(?:{_STATES}),?\s+\d{{5}}(?:-\d{{4}})?\b"
        # a number of five or six digits standing alone (ZIP, German, French, Indian, Singapore codes)
        r"|(?<![\w$£€¥₹.,])(?<!ISO )(?<!IEC )\d{5,6}(?!\w|[.,]\d)"
        r"|\b(?:NSW|VIC|QLD|TAS|ACT|WA|SA|NT)\s+\d{4}\b|\b\d{4}\s+(?:NSW|VIC|QLD|TAS|ACT|WA|SA|NT)\b"
        r"|\b\d{4}\s?(?!(?:(?<=19\d\d\s)|(?<=20\d\d\s))(?:AI|ML|UX|UI|QA|IT|HR|PR|VR|AR|CS|BI|US|UK|EU)\b)[A-Z]{2}\b"  # 1012 AB, not "2024 AI"
        r"|\b[AC-FHKNPRTV-Y]\d[\dW]\s?[0-9AC-FHKNPRTV-Y]{4}\b|\b[A-Z]\d[\dW]\s?(?=[A-Z0-9]{0,3}[A-Z])[A-Z0-9]{4}\b"      # D02 X285
        r"|\b\d{2}-\d{3}\b(?=\s+[A-ZŁŚŻŹĆ])|\b0\d-\d{3}\b|\b[A-Z]{1,2}-\d{4,5}\b"                               # 00-001 Warszawa, CH-8001
        r"|(?i:\b[a-z]{1,2}\d[a-z\d]?\s?\d(?!st|nd|rd|th)[a-z]{2}\b)|\bGIR\s?0AA\b"                               # ls1 0aa
        r"|\b[A-Z]{1,2}-\d{3}\s\d{2}\b|\b\d{3}\s\d{2}\s+[A-ZÅÄÖ][a-zåäö]"                                        # SE-111 20, 111 20 Stockholm
        rf"|\b(?!{_YEAR})\d{{4}}\s+{_CAPS}(?=\s*(?:[,.;|)]|$))", re.M),                                        # 8000 Zürich
    "handle": re.compile(
        r"(?<!\w)/?in/[\w-]|(?<!\w)u/\w|\b[a-z0-9]+_[a-z0-9_]*\b"
        rf"|(?i:\b(?:{_PLATFORM})(?:\s*/\s*x)?(?:\s+(?:id|handle|username|user|profile))?\s*:\s*\S)"
        rf"|(?i:\b(?:{_PLATFORM}))\s*/\s*(?!(?i:{_PLATFORM})\b)[a-z0-9]|(?i:\b(?:{_PLATFORM}))\s+[-–]\s+[a-z0-9]"
        r"|(?i:\b(?:handle|username|user name|screen name|user id|gamertag)\s*:\s*\S)"
        r"|(?i:\b(?:gmail|hotmail|outlook|yahoo|icloud|proton(?:mail)?)\s*(?:is\b|:|-)\s*\S)|(?i:\b(?:handle|username)\s*[(\"“'][\w.-]+[)\"”'])"
        rf"|(?i:\b(?:(?:{_PLATFORM})(?:\s*/\s*x)?|handle|username|user name|screen name|user id|gamertag)\b)\W{{0,3}}(?:is\s+)?(?=(?P<h>[A-Za-z0-9][\w.#-]{{2,}}))"),
}
_BENIGN_PIECE = re.compile(rf"(?:\d{{1,2}}[/.])?{_YEAR}|{_YEAR}[/.]\d{{1,2}}|\d{{1,3}}(?:,\d{{3}})+")
_DECIMAL = re.compile(r"\d{1,2}\.\d{1,2}")
_AWARD = re.compile(r"(?:First|Second|Third|\d(?:st|nd|rd|th))\s+Place$")
_GROUP = r"(?:[0-9lIOo]*\d[0-9lIOo]*|[lIOo]{3,4})"
_LOOKALIKE = re.compile(rf"(?<![A-Za-z0-9]){_GROUP}(?:[\s().\-/]{{1,3}}{_GROUP})*(?![A-Za-z0-9])")


def normalise(text):
    """Fold look-alike characters and drop invisible ones, so they cannot hide a detail."""
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if c == "\n" or unicodedata.category(c)[0] != "C")


def _benign_number(s):
    """True for year ranges (2019 - 2023, 09/2019-05/2023, 2019/10), thousands (10,000,000), at most two
    decimals (3.85/4.00), and those with at most one short number before or after a comma, full stop or line break."""
    small = decimals = 0
    for seg in re.split(r"[,.;]\s+|\n", s):
        pieces = [p for p in re.split(r"[\s\-‐-―−|:•·()+]+|,(?!\d{3}(?!\d))", seg) if p]
        if (len(pieces) == 1 and re.fullmatch(r"\d{1,3}", pieces[0])) or re.fullmatch(r"\d:\d", seg.strip()):  # 300, or a 2:1 degree
            small += 1
            continue
        for piece in pieces:
            for p in ([piece] if _BENIGN_PIECE.fullmatch(piece) else piece.split("/")):
                if _DECIMAL.fullmatch(p):
                    decimals += 1
                elif p and not _BENIGN_PIECE.fullmatch(p):
                    return False
    return small <= 1 and decimals <= 2


def _is_domain(m, text):
    """word.word, unless it is a file or library name, a listed product, or two sentences run together."""
    labels = m[0].strip("-").split(".")
    tld, whole = labels[-1], m[0].lower()
    if not tld.isalpha() or len(tld) < 2 or tld.lower() in _NOT_TLDS:
        return False
    path = text[m.end():m.end() + 1] == "/"
    if len(labels[-2]) < 2 and whole not in _SHORT_HOSTS and not path and not (m[0].islower() and re.fullmatch(_TLD, tld)):
        return False  # B.Sc, e.g
    if whole in _NOT_DOMAINS and not path:
        return False
    if tld[0].isupper() and tld[1:].islower() and labels[-2].islower() and not re.fullmatch(_TLD, tld.lower()) and not path:
        return False  # "role.Move"
    return True


def _handle_like(t):
    t = t.rstrip(".,;:!?")
    return bool(re.search(r"[\d_#]", t)) or ("-" in t and t == t.lower() and t not in _COMPOUNDS)


def _skip(kind, m, text):
    """Matches that are known to be harmless."""
    if kind == "phone":
        iso = re.search(r"\bISO(?:/IEC)?\s*$", text[max(0, m.start() - 10):m.start()]) and re.fullmatch(rf"\d{{4,5}}(?:-\d+)?:{_YEAR}", m[0])
        return bool(iso) or _benign_number(m[0])
    if kind == "spelled phone":
        return not re.search(r"[a-z]", m[0], re.I)  # digits alone are the phone rule's job
    if kind == "domain":
        return not _is_domain(m, text)
    if kind == "handle":
        return m["h"] is not None and not _handle_like(m["h"])
    if kind == "address":
        s, after = m[0], text[m.end():m.end() + 24]
        if _AWARD.search(s):  # "2024 First Place", "2 Second Place finishes"
            return bool(re.match(_YEAR + r"\b", s)) or bool(re.match(r"\s+[a-z]", after))
        if re.match(r"(?i)suite", s):
            return bool(re.search(r"(?:Creative|Office|G|Google|Adobe)\s+$", text[max(0, m.start() - 10):m.start()]))
        if re.match(r"(?i)flat", s):
            return bool(re.match(r"\s*(?:%|percent|per\b)", after))
        if re.match(r"(?i)unit", s):
            return bool(re.match(r"\s+(?:coursework|course|module|lesson|tests?|exam|of|in)\b", after))
        if s == "Wall Street":
            return True
    return False


def find(text):
    """Kinds of contact detail found by pattern alone."""
    text = normalise(text).replace("。", ".")
    # 4l6-555-Ol42: letters standing in for digits inside a number
    folded = _LOOKALIKE.sub(lambda m: m[0].translate({108: "1", 73: "1", 79: "0", 111: "0"}) if re.search(r"\d", m[0]) else m[0], text)
    kinds = []
    for kind, pat in _PATTERNS.items():
        for t in ((text, folded) if kind == "phone" and folded != text else (text,)):
            if any(not _skip(kind, m, t) for m in pat.finditer(t)):
                kinds.append(kind)
                break
    return kinds


def squash(s):
    return "".join(c for c in normalise(s).casefold() if c.isalnum())


_LABEL = re.compile(r"\s*(?:home |mailing )?(address|phone|tel|telephone|mobile|cell|email|e-mail)\b\s*([:\-–]?)\s*(.+)", re.I)
_HEADER_LINES = 6       # the top of a résumé is where contact details usually are
_PROFILE_HOSTS = re.compile(rf"(?i)(?:{_PLATFORM}|x|t|youtu)\.(?:com|net|org|io|me|be)$")


def _labelled(line):
    """'Phone: 780 555 0119' is a contact line. 'Mobile: Swift, Kotlin' and 'Email marketing, newsletters' are not."""
    m = _LABEL.match(line)
    if not m:
        return None
    label, value = m[1].lower(), m[3]
    if label == "address":
        ok = m[2] == ":" or find(value)
    elif label in ("email", "e-mail"):
        ok = "@" in value or find(value)
    else:
        ok = sum(c.isdigit() for c in value) >= 5 or find(value)
    return value if ok else None


def _tokens(part):
    """The user names, mailbox names and sites inside a recognised piece, so that half a detail is blocked too."""
    words = part.split()
    for i, word in enumerate(words):
        word = word.strip(".,;:()[]<>\"'")
        after_label = i > 0 and re.fullmatch(rf"(?i)(?:{_PLATFORM}|handle|username)\W*", words[i - 1])
        if not (find(word) or (after_label and (len(words) == 2 or _handle_like(word)))):
            continue
        segs = [s for s in re.split(r"[@/]", word) if s]
        for j, seg in enumerate(segs):
            named = j > 0 and (segs[j - 1].lower() in ("in", "u", "users", "user") or _PROFILE_HOSTS.search(segs[j - 1]))
            if re.search(r"\w[\d._-]|[\d._-]\w", seg) or named or ("@" in word and j == 0) or after_label:
                yield seg


def mail_keys(mail):
    """Ways an email address can be repeated. A short mailbox name is too common to block alone,
    so it is blocked next to the name of its mail site. The site alone is never blocked."""
    name, _, domain = mail.partition("@")
    name, site = squash(name), max(map(squash, domain.split(".")[:-1] or [""]), key=len)
    return {k for k in (squash(mail), name, name + site, name + "at" + site) if len(k) >= 5 and k != site}


def source_details(page_text):
    """Contact strings read from the page itself, squashed to letters and digits.
    A key starting with '#' is a short number that is only matched when it stands alone."""
    found, seen = set(), 0
    for line in normalise(page_text).split("\n"):
        if not line.strip():
            continue
        seen += 1
        labelled = _labelled(line)
        if labelled:
            line = labelled
            known = True
        else:
            known = bool(find(line))
            if not known and not (seen <= _HEADER_LINES and any(c.isdigit() for c in line)):
                continue
        for part in re.split(r"[|•·;,\t]|\s{2,}", line):
            key, hit = squash(part), find(part)
            # Dates and grades are not details. At the top of the page a piece with a longer number is kept even if
            # no pattern knows it (8000 Zürich); on a contact line any numbered piece is.
            number = len(re.findall(r"\d", re.sub(rf"\b{_YEAR}\b|\b\d{{1,2}}\.\d{{1,2}}\b", "", part)))
            if (hit or labelled or number >= (1 if known else 3)) and len(key) >= 5:
                found.add(key)
                digits = "".join(c for c in key if c.isdigit())
                if len(digits) >= 7 and "phone" in hit:  # not a range of years
                    found.add(digits[-7:])
                    found.add("#" + digits[-4:])
            if "address" in hit:  # the street without its number
                bare = lambda t: squash(re.sub(r"^\W*(?:\w+\.?\s*)?#?\d+[a-z]?\W+|\W+\d+[a-z]?\W*$", "", t, flags=re.I))
                streets = [(bare(part), 6)] + [(bare(m[0]), 8) for m in _PATTERNS["address"].finditer(part) if not _skip("address", m, part)]
                found.update(k for k, least in streets if len(k) >= least)
            if hit:
                found.update(k for k in map(squash, _tokens(part)) if len(k) >= 5)
                for mail in re.findall(r"[^\s@]+@[^\s@]+", part):
                    found |= mail_keys(mail.strip(".,;:()[]<>"))
    return found


def is_clean(text, details=frozenset()):
    """No contact pattern, and nothing copied from the page's own contact lines."""
    if find(text):
        return False
    squashed = squash(text)
    digits = "".join(c for c in squashed if c.isdigit())
    for d in details:
        if d.startswith("#"):
            if re.search(rf"(?<!\d){re.escape(d[1:])}(?!\d)", normalise(text)):
                return False
        elif d in squashed or (d.isdigit() and d in digits):
            return False
    return True
