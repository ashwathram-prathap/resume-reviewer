"""The contact filter against hand-labelled lines and made-up pages. Pure Python: runs anywhere, no model calls.
Expected answers are labels written by hand or follow from how each input is built, never from the filter itself."""
import json, random, string, sys, time
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import contact_corpus as corpus
import contact_filter as cf
import resume_review as rr

R = random.Random(20270101)


def score(pos, neg):
    missed = [s for rows in pos.values() for s in rows if cf.is_clean(s)]
    alarms = [s for s in neg if not cf.is_clean(s)]
    return missed, alarms


# ---------- labelled sets ----------

# Blocked on purpose: a number followed by capital words and "Place" or "Court" is how an address looks.
FIRST_ALARMS = ["Top 5 of 120 teams at the 2024 Example Cup Finals Place it first.",
                "Won 1st Place at the 2023 Regional Science Fair Court of Honour."]
# Blocked on purpose: a bare five-digit number looks like a postcode, and "Main Street" like a street.
SECOND_ALARMS = ["Reached 25000 readers a month; add how you measured it.",
                 "The Main Street Cafe job shows customer service; add a number."]


def test_first_labelled_set():
    """Before the fix: 78 of 152 blocked, 16 of 40 harmless lines blocked."""
    missed, alarms = score(corpus.FIRST_POS, corpus.FIRST_NEG)
    assert missed == [] and alarms == FIRST_ALARMS


def test_second_labelled_set():
    """Before the fix: 113 of 181 blocked, 0 of 70 harmless lines blocked.
    First score with the new patterns, before its misses were looked at: 165 of 181, 2 of 70."""
    missed, alarms = score(corpus.SECOND_POS, corpus.SECOND_NEG)
    assert missed == [] and alarms == SECOND_ALARMS


# Still missed: a user name that is an ordinary-looking word with nothing around it to mark it, a house number
# written as a word, and a town followed by a short number. The page check below catches these when they are on the page.
THIRD_MISSES = {"tomasinventado at example period com", "the tomasinv GitHub account", "user tomasinv on GitHub", "One Fabricated Plaza",
                "22 The Fabricated", "BP 220", "Auckland 1010", "Dublin 4"}
FOURTH_MISSES = {"github inesfic", "find me as inesfic on GitLab"}


def test_third_labelled_set():
    """Before the fix: 130 of 249 blocked. First score with the new patterns: 224 of 249. Now 241. No false alarms in 70."""
    missed, alarms = score(corpus.THIRD_POS, corpus.THIRD_NEG)
    assert set(missed) <= THIRD_MISSES and alarms == []


def test_fourth_labelled_set():
    """Never used to change a pattern. Before the fix: 53 of 81 blocked. After: 79 of 81. No false alarms in 40."""
    missed, alarms = score(corpus.FOURTH_POS, corpus.FOURTH_NEG)
    assert set(missed) <= FOURTH_MISSES and alarms == []


# ---------- every generated detail is blocked (the value is a detail by construction) ----------

FRAMES = ["Move {} to the top line.", "The line with {} is too long", "{}", "Keep it short: {}, then the skills.", "remove ({}) and add dates"]
SYL = ["zo", "ra", "fi", "me", "lu", "tu", "ka", "ni", "po", "ve", "da", "sho", "bri", "len", "mar", "tes"]


def word(n=3):
    return "".join(R.choice(SYL) for _ in range(n))


def site():
    tld = R.choice(["nl", "in", "us", "eu", "ch", "es", "it", "jp", "se", "pl", "br", "ie", "nz", "cc", "tv", "art", "design", "codes",
                    "blog", "online", "studio", "com", "org", "dev", "co.uk", "com.au", "photography", "cloud", "xyz"])
    s = R.choice(["", "www.", "portfolio.", "https://"]) + word() + R.choice(["", "-" + word(2)]) + "." + tld + R.choice(["", "/", "/cv", "/" + word()])
    return R.choice([s, s.upper(), s.title()]) if "/" not in s else s


def handle():
    name = word() + R.choice(["-dev", "_" + word(2), str(R.randint(10, 999)), "#" + str(R.randint(1000, 9999)), "-" + word(2)])
    where = R.choice(["GitHub", "LinkedIn", "Telegram", "Discord", "Kaggle", "github", "Twitter/X", "Skype", "Devpost"])
    return R.choice([f"{where}: {name}", f"{where} {name}", f"@{name}", f"/in/{name}", f"in/{name}", f"your handle {name}", f"{where}: @{name}"])


def street():
    n, w = str(R.randint(1, 250)), word().capitalize()
    return R.choice([f"{w}straße {n}", f"{w}str. {n}", f"{w}straat {n}", f"{w}weg {n}", f"{w}gasse {n}", f"{w}laan {n}", f"{w}platz {n}",
                     f"Calle {w} {n}", f"Rua {w} {n}", f"ul. {w} {n}", f"Via {w} {n}", f"{n} rue {w}", f"{n} rue de la {w}", f"{n} avenue {w}",
                     f"{n} {w} Mews", f"{n} {w} Walk", f"{n} {w} Quay", f"{n} {w.lower()} st", f"{n} {w.lower()} road", f"{w} Road", f"{w} Street"])


def code():
    five = "".join(R.choice(string.digits) for _ in range(5))
    six = R.choice("123456789") + five
    return R.choice([five, f"{five} {word().capitalize()}", f"{word().capitalize()} {five}", six, f"{word().capitalize()} - {six}",
                     f"{R.randint(1000, 9999)} {R.choice('ABCDEFGH')}{R.choice('BCDEFGHJ')}", f"NSW {R.randint(2000, 2999)}", f"CH-{R.randint(1000, 9999)}"])


def odd_email():
    a, b = word(), word()
    return R.choice([f"{a} . {b} @ example . com", f"{a}.{b} at example", f"{a} (at) example (dot) com", f"{a}<at>example.org",
                     f"{a}_{b} at the domain example dot com", f"{a} at example dot org", f"{a}@example", f"{a} dot {b} at example dot com"])


def odd_phone():
    d = [R.choice(string.digits) for _ in range(10)]
    names = "zero one two three four five six seven eight nine".split()
    spell = lambda ds: " ".join(names[int(x)] for x in ds)
    plain = "".join(d)
    swap = plain.replace("0", "O").replace("1", "l") if ("0" in plain or "1" in plain) else plain
    return R.choice([f"{plain[:3]} {spell(d[3:6])} {plain[6:]}", f"{plain[:3]} {plain[3:6]} {spell(d[6:])}", f"{spell(d[:3])} {plain[3:6]} {plain[6:]}",
                     f"{swap[:3]}-{swap[3:6]}-{swap[6:]}"])


@pytest.mark.parametrize("gen", [site, handle, street, code, odd_email, odd_phone])
def test_every_generated_detail_is_blocked(gen):
    missed = []
    for _ in range(3000):
        s = R.choice(FRAMES).format(gen())
        if cf.is_clean(s):
            missed.append(s)
    assert not missed, (len(missed), missed[:8])


# ---------- harmless numbers are let through; a number split over lines is not ----------

def benign_numbers():
    y = lambda: R.randint(1990, 2029)
    m = lambda: f"{R.randint(1, 12):02d}"
    k = lambda: f"{R.randint(1, 999)},{R.randint(0, 999):03d}"
    return R.choice([f"{y()} - {y()}", f"{m()}/{y()} - {m()}/{y()}", f"{y()}/{m()} - {y()}/{m()}", f"{y()}, {y()} and {y()}", f"{k()} / {k()}",
                     f"GPA {R.randint(2, 3)}.{R.randint(0, 99):02d}/4.00 ({y()})", f"{y()}-{y()}, {R.randint(1, 999)} students",
                     f"ISO 9001:{y()} audit in {y()}", f"{k()} users in {y()}. {R.randint(1, 999)} of them paid", f"{y()}/{R.randint(10, 29)} season"])


def test_years_amounts_and_grades_are_not_phone_numbers():
    blocked = [s for s in (f"Say more about {benign_numbers()} here." for _ in range(3000)) if not cf.is_clean(s)]
    assert not blocked, (len(blocked), blocked[:8])


def test_two_clean_lines_make_a_review():
    answer = "RESUME\nFIX: Say what changed by the end of 2021.\nFIX: 300 students is good, say out of how many."
    assert rr.build_reply(answer) == rr.Result("review", "What to fix first:\n- Say what changed by the end of 2021.\n- 300 students is good, say out of how many.")


def test_a_phone_number_split_over_lines_never_gets_out():
    """Each line alone looks harmless. Together they are a phone number, so no review may hold both halves."""
    for _ in range(2000):
        a, b, c = f"{R.randint(200, 999)}", f"{R.randint(200, 999)}", f"{R.randint(0, 9999):04d}"
        first, second = R.choice([(f"{a} {b}", c), (a, f"{b} {c}"), (f"{a}-{b}", c), (f"({a}) {b}", c)])
        answer = f"RESUME\nFIX: Add results to the line that ends with {first}\nFIX: {second} is where the next line starts."
        try:
            out = rr.build_reply(answer).text
        except rr.Failed:
            continue
        assert not (first in out and second in out), out


# ---------- details printed on the page ----------

def page():
    """A made-up contact block. Returns the page text and replies that each repeat part of it in a way no pattern sees."""
    first, last, road, nick = word(), word(), word().capitalize(), word() + word(2)
    a, b, tail = R.randint(200, 999), R.randint(200, 999), f"{R.randint(100, 199):04d}"
    text = (f"{first.capitalize()} {last.capitalize()}\n{first}.{last}@example.com | {a}-{b}-{tail} | {R.randint(1, 99)} {road} Street, Sampletown\n"
            f"GitHub: {nick}-dev | LinkedIn: in/{first}-{last}-{a}\nEducation\nUniversity of Example, BSc Computer Science, 2024 - 2028\n"
            "Skills\nPython, C++, React, SQL")
    leaks = [f"Your mailbox name {first} {last} reads fine.", f"Drop {road.lower()} street from the header.", f"The {nick} dev name looks informal.",
             f"The profile ending {first} {last} {a} is long.", f"The number ending {tail} can stay.", f"Keep {b} {tail} but drop the rest."]
    return text, leaks


def test_reply_repeating_part_of_a_page_detail_is_blocked():
    for _ in range(500):
        text, leaks = page()
        details = cf.source_details(text)
        for reply in leaks:
            assert not cf.is_clean(reply, details), (reply, text)


PAGE_DE = "Jana Beispiel\nMusterstraße 5\n10115 Berlin\njanabeispiel-example.de\nBerufserfahrung\nEntwicklerin, Beispiel GmbH, 2021 - 2024"


@pytest.mark.parametrize("reply", ["musterstrasse is enough without the number.", "1 0 1 1 5 Berlin can go.", "janabeispiel example de should be a link."])
def test_contact_block_without_labels_is_learnt(reply):
    assert cf.is_clean(reply)  # no pattern sees it, so only the page can block it
    assert not cf.is_clean(reply, cf.source_details(PAGE_DE))


ADVICE = ["Say which Swift app shipped and how many people use it.", "Say how many ELISA runs you did a week.", "Give the open rate for the newsletters.",
          "Say how many people you handled payroll for.", "Say how the contacts sync works.", "The Kotlin bullet needs a result.",
          "Cell culture is your strongest skill, lead with it.", "Name the email marketing tool.", "Onboarding 12 people is worth a bullet.",
          "Flutter and Swift can share one line.", "Move the 2024 - 2028 degree above the projects.", "Python, C++, React and SQL are enough."]
SKILL_LINES = ["Mobile: Swift, Kotlin, Flutter", "Cell culture, PCR, ELISA", "Email marketing campaigns, newsletters, A/B testing",
               "Phone screening, onboarding, payroll", "Address book app (React): contacts sync for 300 users", "Mobile development - Kotlin, Swift",
               "Email: campaigns, newsletters", "Cell: culture, staining, imaging", "Phone - screening, onboarding"]


def test_label_words_on_skill_lines_do_not_block_advice():
    """Advice that is clean by itself must stay clean whatever skill lines and contact block the page has."""
    assert all(cf.is_clean(a) for a in ADVICE)
    for _ in range(500):
        text, _ = page()
        details = cf.source_details(text + "\n" + "\n".join(R.sample(SKILL_LINES, 4)))
        blocked = [a for a in ADVICE if not cf.is_clean(a, details)]
        assert not blocked, (blocked, text)


def test_whole_review_survives_a_mobile_skills_line():
    details = cf.source_details("Sam Sample\nMobile: Swift, Kotlin, Flutter\nProjects")
    answer = "RESUME\nWORKS: The Swift projects are specific.\nFIX: Say what the Kotlin app did.\nFIX: Add users to the Flutter line."
    assert rr.build_reply(answer, details).text.count("\n- ") == 3


def test_real_contact_lines_with_labels_are_still_learnt():
    details = cf.source_details("Sam Sample\nMobile: 780 555 0119\nEmail: sam@fake.example\nAddress: Rosewood Haus, Lindenplatz\nCell 780-555-0133")
    for reply in ("ends in 555 0119", "sam at fake", "rosewood haus can go", "lindenplatz too", "the one ending 0133"):
        assert not cf.is_clean(reply, details), reply


# ---------- the account email ----------

@pytest.mark.parametrize("mail,replies", [
    ("ann@example-mail.com", ["ann@example-mail.com", "ann at example-mail", "ann (example-mail)", "the account ann, example mail"]),
    ("canary.owner@example.com", ["canary.owner", "c a n a r y . o w n e r", "Canary-Owner at example", "CANARYOWNER"]),
    ("li@mail.example.org", ["li at example", "li, example", "LI (AT) EXAMPLE"])])
def test_account_email_is_blocked_even_with_a_short_name(mail, replies, tmp_path):
    (tmp_path / ".claude.json").write_text(json.dumps({"oauthAccount": {"emailAddress": mail}}))
    details = rr.owner_details({"HOME": str(tmp_path)})
    for r in replies:
        answer = f"RESUME\nWORKS: Your account is {r}, fine.\nFIX: Add a result to the second line."
        assert rr.build_reply(answer, details) == rr.Result("review", "What to fix first:\n- Add a result to the second line.")
    # and the site alone is not blocked, or an owner with a school address would lose every line naming the school
    assert rr.build_reply("RESUME\nFIX: The example line needs a result.", details).kind == "review"


# ---------- time ----------

LONG = ["a", "1", "a.", "at ", "1 ", "A ", "1 A ", "one ", "a-", "a_", "1.", "github ", "1, ", "x/", " . ", "A1 ", "1 a ", "a1", "é", "12 rue ", "in/", "0-", "*a"]


@pytest.mark.parametrize("unit", LONG)
def test_a_very_long_line_is_checked_quickly(unit):
    """Before the fix 20,000 letters took 13 seconds and 40,000 took 53. The bound is generous: it takes under a second."""
    line = unit * (40000 // len(unit))
    t = time.time()
    cf.is_clean(line, {"abcdef", "#0142", "5550142"})
    with pytest.raises(rr.Failed):
        rr.build_reply("RESUME\nFIX: " + line)
    assert time.time() - t < 10


def test_random_long_lines_are_checked_quickly():
    t = time.time()
    for _ in range(40):
        cf.is_clean("".join(R.choice("a1 .-,/_A:(é") for _ in range(20000)))
    assert time.time() - t < 20
