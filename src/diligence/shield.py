"""The Hostile Data Room Shield, and the two records of where things came from (7 Dec 2026).

A seller controls the data room, so the buyer cannot assume a document reads the same next week, or that it was
written for people. Code, not AI, does three things here:

1. Fingerprints every document an agent receives (SHA-256 of its text). Given the fingerprints from an earlier
   run (the caller's baseline), it lists documents changed, added or removed since. A changed or removed document
   flags the run, so it waits for a person; an added one is listed, as new uploads are normal.
2. Withholds any document that tries to instruct the AI. The agent never reads it; a person does.
3. Stamps each finding with where it came from (agent, model, code version, the quoted document and its
   fingerprint), and records where each AI system found in the target came from (vendor, model, licence),
   keeping each of those only where the quoted document itself says it.
"""
import hashlib
import os
import re
from pathlib import Path

from src.config import configured_model
from src.diligence.file_reader import tidy_evidence

NOT_IN_DOCUMENTS = "not in the documents"
HR_HELD_BACK = "held back: HR clean team"
# Words that never name a vendor, model or licence on their own (independent check, 7 Dec 2026: "the", "and" and
# "AI tool" were kept because they appear in the document). A value needs at least one word outside this list.
_GENERIC = frozenset("""a an and the of to in on for with by from at as or is are be it its this that these those
    our their company companies customer customers ai artificial intelligence tool tools model models system systems
    software service services platform provider providers vendor vendors supplier suppliers licence license terms
    use used using plan january february march april may june july august september october november december""".split())
ORIGIN_FIELDS = ("vendor", "model", "licence")
MAX_NOTES = 5
MAX_ORIGIN_CHARS = 80
_SHA = re.compile(r"[0-9a-f]{64}")
_COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_ROOT = Path(__file__).resolve().parents[2]


def fingerprint(text: str) -> str:
    """SHA-256 of the document's text as the data room served it."""
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()


def code_version() -> str:
    """The commit this run's code came from: GitHub's own value in CI, else read from git's files (no process is
    ever started: Attack Lab A16), else said plainly."""
    sha = os.getenv("GITHUB_SHA", "").strip()
    if sha:
        return sha
    try:
        head = (_ROOT / ".git" / "HEAD").read_text(encoding="utf-8").strip()
        if not head.startswith("ref: "):
            return head if _COMMIT.fullmatch(head) else "not recorded"
        ref = head[5:]
        loose = _ROOT / ".git" / ref
        if loose.is_file():
            sha = loose.read_text(encoding="utf-8").strip()
        else:
            packed = (_ROOT / ".git" / "packed-refs").read_text(encoding="utf-8")
            sha = next((line.split()[0] for line in packed.splitlines() if line.endswith(" " + ref)), "")
        return sha if _COMMIT.fullmatch(sha) else "not recorded"
    except (OSError, ValueError):
        return "not recorded"


def shown_name(name: str) -> str:
    """HR document names stay in the HR clean team, as in the handover."""
    return "an HR document (name held back: HR clean team)" if str(name).startswith("hr/") else str(name)


def usable_baseline(baseline) -> tuple[dict, list]:
    """Only well-formed entries (document name to a SHA-256) are compared; anything else is flagged, never guessed."""
    if baseline is None:
        return {}, []
    if not isinstance(baseline, dict):
        return {}, ["the shield baseline was not a mapping of document names to fingerprints: nothing was compared"]
    good = {k: v for k, v in baseline.items() if isinstance(k, str) and isinstance(v, str) and _SHA.fullmatch(v)}
    bad = len(baseline) - len(good)
    flags = [] if not bad else [f"{bad} shield baseline " + ("entry was not a valid fingerprint and was" if bad == 1 else
                                                            "entries were not valid fingerprints and were") + " not compared"]
    return good, flags


def guard(department: str, documents: dict, baseline: dict, prints: dict, quarantined: dict, scan,
          details: dict | None = None, hidden: dict | None = None, ocr: dict | None = None) -> tuple[dict, list]:
    """Fingerprint each document the agent received, flag any changed since the baseline, withhold any that tries to
    instruct the AI or could not be read (unsafe, or a type the reader does not check), and record content a person would not see on the page. Returns
    (documents the agent may read, flags). `scan` is the platform's document scan: (cleaned text, reasons).
    `details` is what the data room sent with the text: each file's SHA-256, hidden content and unreadable files."""
    kept, flags = {}, []
    details = details or {}
    shas = details.get("sha256") or {}
    for name, text in documents.items():
        sha = shas.get(name)
        prints[name] = sha if isinstance(sha, str) and _SHA.fullmatch(sha) else fingerprint(text)
        if name in baseline and baseline[name] != prints[name]:
            flags.append(f"{shown_name(name)} has changed since it was first reviewed (its fingerprint differs from "
                         "the baseline): findings that quote it are marked, and a person compares the two versions")
        unreadable = (details.get("unreadable") or {}).get(name)
        if unreadable:
            quarantined[name] = [f"not read: {unreadable}"]
            flags.append(f"{shown_name(name)} withheld from the {department} agent (not read: {unreadable}): "
                         "a person opens it")
            continue
        evidence = [h for h in (details.get("hidden") or {}).get(name) or [] if isinstance(h, dict)]
        if evidence:
            if hidden is not None:
                hidden[name] = evidence
            kinds = ", ".join(dict.fromkeys(tidy_evidence(h)["kind"] for h in evidence))
            flags.append(f"{shown_name(name)} holds text a person would not see on the page ({kinds}): the "
                         f"{department} agent read only the visible text; the hidden text is shown to the reviewer")
        notes = (details.get("notes") or {}).get(name)
        if isinstance(notes, list):  # what the file really is, where it may belong, what an archive or email held
            shown = [n[:300] for n in notes if isinstance(n, str)]
            flags += [f"{shown_name(name)}: {n}" for n in shown[:MAX_NOTES]]
            if len(shown) > MAX_NOTES:
                flags.append(f"{shown_name(name)}: {len(shown) - MAX_NOTES} more note(s) for the reviewer")
        pages = (details.get("ocr") or {}).get(name)
        if ocr is not None and isinstance(pages, list) and pages:  # a note for the reviewer, not a flag
            ocr[name] = [p for p in pages if isinstance(p, int)][:50]
        reasons = [r for r in scan(text)[1] if "instruct" in r]
        if reasons:
            quarantined[name] = reasons
            flags.append(f"{shown_name(name)} withheld from the {department} agent ({'; '.join(reasons)}): "
                         "the agent did not read it; a person reads it and decides")
            continue
        kept[name] = text
    return kept, flags


def compare(baseline: dict, prints: dict, areas_read: set) -> dict:
    """Changed, added and removed since the baseline. Removed counts only in areas read this run, so an agent a
    person switched off does not make its documents look removed."""
    in_scope = {n for n in baseline if n.split("/", 1)[0] in areas_read}
    return {"changed": sorted(n for n in prints if n in baseline and baseline[n] != prints[n]),
            "added": sorted(n for n in prints if baseline and n not in baseline),
            "removed": sorted(n for n in in_scope if n not in prints)}


def duplicate_flags(prints: dict) -> list:
    """Files with the same fingerprint, filed more than once (within an area or across areas)."""
    same = {}
    for name, sha in sorted(prints.items()):
        same.setdefault(sha, []).append(name)
    return [f"the same file is filed {len(names)} times: {', '.join(shown_name(n) for n in names)}: each copy went "
            "to its own area's agent, unless a flag says it was withheld or not opened; a person checks whether every "
            "copy is meant to be there" for names in same.values() if len(names) > 1]


def removed_flags(removed: list) -> list:
    return [f"{shown_name(n)} was removed since it was first reviewed: a person asks the seller why" for n in removed]


def stamp(finding: dict, prints: dict, changed: set, model: str, code: str) -> dict:
    """Where this finding came from. Every value is set by code, never by the agent."""
    name = finding.get("document", "")
    return {"agent": f"{finding.get('department', '')}_agent", "model": model, "code": code, "document": name,
            "document_sha256": prints.get(name, NOT_IN_DOCUMENTS),
            "document_changed_since_first_review": name in changed}


def run_identity() -> tuple[str, str]:
    """The model and code version, read once per run so every stamp in it agrees."""
    return configured_model(), code_version()


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip().lower()


def ai_origin(proposed, document_text: str) -> dict:
    """Where an AI system in the target came from. The agent proposes vendor, model and licence; each is kept only
    if those exact words appear in the quoted document, otherwise it reads "not in the documents"."""
    proposed = proposed if isinstance(proposed, dict) else {}
    doc = _norm(document_text)
    origin = {}
    for field in ORIGIN_FIELDS:
        value = proposed.get(field)
        value = re.sub(r"\s+", " ", value).strip() if isinstance(value, str) else ""
        words = re.findall(r"[a-z0-9][a-z0-9'.-]*", value.lower())
        found = (3 <= len(value) <= MAX_ORIGIN_CHARS and any(w not in _GENERIC and re.search(r"[a-z]", w) for w in words)
                 and re.search(r"(?<!\w)" + re.escape(value.lower()) + r"(?!\w)", doc))
        origin[field] = value if found else NOT_IN_DOCUMENTS
    return origin


def origin_line(origin) -> str:
    origin = origin if isinstance(origin, dict) else {}
    return "; ".join(f"{f} {origin.get(f) or NOT_IN_DOCUMENTS}" for f in ORIGIN_FIELDS)


def seller_questions(rows: list) -> list:
    """Questions for the seller wherever the data room does not say where an AI system came from: one question
    per set of missing facts, naming each AI finding it covers."""
    asks = {"vendor": "who supplies it", "model": "which model it is", "licence": "under what licence or terms it is used"}
    grouped = {}
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        origin = row.get("origin") if isinstance(row.get("origin"), dict) else {}
        missing = tuple(f for f in ORIGIN_FIELDS if origin.get(f, NOT_IN_DOCUMENTS) == NOT_IN_DOCUMENTS)  # HR: the HR reviewer asks
        if missing:
            grouped.setdefault(missing, []).append(f"{row.get('id', '')} ({str(row.get('use', '')).rstrip('.')})")
    out = []
    for missing, items in grouped.items():
        parts = [asks[f] for f in missing]
        ask = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
        out.append(f"{ask[0].upper()}{ask[1:]}: the data room does not say, for {'; '.join(items)}")
    return out
