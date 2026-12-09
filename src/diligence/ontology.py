"""What each data-room file is, by what it says (8 Dec 2026), from the deal-document ontology in
data/ontology/deal_documents.yaml. Code, not AI, so the same file always gets the same answer.

Three uses, all on what the reader passes to an agent:
1. A file whose name says nothing about it ("scan_0043.pdf") is labelled by what it reads as, for the reviewer.
2. A file that reads as another area's kind of document is noted, so a person checks where it belongs.
3. Personal data about individual employees, in any area but HR's, is held back for the HR clean team: the
   agent receives nothing from that file, and a person opens it.
"""
import re
from functools import lru_cache
from pathlib import Path

import yaml

ONTOLOGY = Path(__file__).resolve().parents[2] / "data" / "ontology" / "deal_documents.yaml"
AREA_NAMES = {"legal": "legal", "finance": "finance", "commercial": "commercial", "tax": "tax",
              "compliance": "compliance and privacy", "hr": "HR", "it": "technology", "change": "change",
              "value": "value"}
HR_HELD = ("it holds personal data about individual employees but is filed outside the HR area: held back for the "
           "HR clean team, and a person opens it")
HR_CUES_ON_THEIR_OWN = 5  # this many distinct HR cues mark a file as employee records, even with no other mark


@lru_cache(maxsize=1)
def load() -> dict:
    data = yaml.safe_load(ONTOLOGY.read_text(encoding="utf-8"))
    types = {}
    for name, t in data["types"].items():
        types[name] = dict(t, patterns=[re.compile(r"(?<![a-z0-9])" + re.escape(c.lower()) + r"(?:s|es)?(?![a-z0-9])")
                                        for c in t["cues"]])
    marks = {k: re.compile(v) for k, v in (data.get("personal_data_marks") or {}).items()}
    return {"min_cues": int(data.get("min_cues", 3)), "types": types, "marks": marks}


def _cues(text: str, kind: dict) -> int:
    low = text.lower()
    return sum(1 for p in kind["patterns"] if p.search(low))


def classify(text: str) -> dict | None:
    """The kind of document the text reads as, or None if no kind stands out. A kind needs `min_cues` distinct cues
    and more than any other kind."""
    o = load()
    scores = sorted(((_cues(text, t), name) for name, t in o["types"].items()), reverse=True)
    if not scores or scores[0][0] < o["min_cues"] or (len(scores) > 1 and scores[1][0] == scores[0][0]):
        return None
    score, name = scores[0]
    t = o["types"][name]
    return {"type": name, "label": t["label"], "areas": list(t["areas"]), "cues": score,
            "margin": score - (scores[1][0] if len(scores) > 1 else 0), "fibo": t.get("fibo")}


@lru_cache(maxsize=1)
def _presidio():
    """Presidio's own UK recognisers (open source, MIT licence; began at Microsoft, now the Data Privacy Stack's), used as pattern recognisers only: no
    language model is loaded and nothing leaves the machine. National Insurance numbers by pattern with invalid
    prefixes filtered out; NHS numbers by pattern and checksum."""
    from presidio_analyzer.predefined_recognizers import NhsRecognizer, UkNinoRecognizer
    return ((UkNinoRecognizer(), "UK_NINO", "a National Insurance number (Presidio)"),
            (NhsRecognizer(), "UK_NHS", "an NHS number (Presidio)"))


PRESIDIO_MIN_SCORE = 0.5  # Presidio's own score for a pattern match with no context words


def employee_data(text: str) -> list:
    """Why the text holds personal data about individual employees, if it does: the marks found, the platform's own
    and Presidio's (9 Dec 2026)."""
    o = load()
    found = [name for name, mark in o["marks"].items() if mark.search(text)]
    for recogniser, entity, label in _presidio():
        hits = [r for r in recogniser.analyze(text, [entity], None) if r.score >= PRESIDIO_MIN_SCORE]
        if entity == "UK_NHS":  # about one ten-digit number in eleven passes the NHS checksum: "NHS" must be nearby
            hits = [r for r in hits if re.search(r"\bNHS\b", text[max(0, r.start - 60):r.end + 60], re.I)]
        if hits:
            found.append(label)
    if _cues(text, o["types"]["hr_employment"]) >= HR_CUES_ON_THEIR_OWN:
        found.append("employment records")
    return found


def _name_says_something(name: str) -> bool:
    """Whether a file's name carries any word that says what kind of document it is ("loan", "payroll", "minutes").
    A name like "scan_0043" or "Document1 final v2" does not."""
    stem = Path(name).stem.lower().replace("_", " ").replace("-", " ")
    tokens = set(re.findall(r"[a-z0-9&]+", stem))
    return any((w in tokens) if " " not in w else (w in stem) for t in load()["types"].values() for w in t["title_words"])


STRONG_CUES, STRONG_MARGIN = 4, 2  # how clearly a file must read as another area's document before it is noted


def check(role: str, name: str, text: str) -> dict:
    """{"withhold": a reason or None, "notes": [for the reviewer]} for one file an agent is about to receive."""
    if role != "hr" and employee_data(text):
        return {"withhold": HR_HELD, "notes": []}
    kind = classify(text)
    notes = []
    if kind and not _name_says_something(name):
        notes.append(f"its name says nothing about what it is; it reads as {kind['label']}")
    if (kind and role not in kind["areas"] and kind["cues"] >= STRONG_CUES and kind["margin"] >= STRONG_MARGIN
            and not load()["types"][kind["type"]].get("personal_data")):
        notes.append(f"it reads as {kind['label']}, which belongs in the {AREA_NAMES[kind['areas'][0]]} area, not the "
                     f"{AREA_NAMES.get(role, role)} area: a person checks where it belongs")
    return {"withhold": None, "notes": notes}
