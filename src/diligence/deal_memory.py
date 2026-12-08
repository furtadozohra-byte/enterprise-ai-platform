"""Reviewer memory: the platform remembers what the person signing off decided about each finding, from one run to
the next, so week 2 builds on week 1 instead of raising the same points again.

How it works, in plain terms:
1. Every run writes decisions_for_review.yaml: one entry per risk finding, with its department, document, the
   document's fingerprint (SHA-256) and a fingerprint of the quoted words, and a decision line set to "open".
2. The reviewer edits only the decision and reason lines (accepted, not an issue, resolved) and keeps the file as
   reviewer_decisions.yaml, outside the data room.
3. On the next run, code (never a model) matches each new finding to an earlier decision: same department, same
   document, unchanged fingerprint, and largely the same quoted words. An accepted finding stays, marked accepted;
   one the reviewer closed is listed as closed, with the date and reason, and no longer colours its workstream.
   If the document has changed since the decision, the decision is not applied: the finding is shown as usual,
   with a note to look again.

Why it is safe (OWASP ASI06, memory and context poisoning; Attack Lab A26): the decisions never reach a model, so
they cannot steer an agent; they are read only from the path the caller gives, never from the data room; each one
must be in the form this code writes, with a reason in plain words and nothing that tries to instruct; and a
decision applies only to the same finding in the same, unchanged document. The file holds no quoted words, only
fingerprints of them, so it can be kept or shared without carrying the seller's text or HR wording."""
import hashlib
import re
from datetime import date
from pathlib import Path

import yaml

from src.diligence.agents import AGENT_TO_AGENT, _scan_one
from src.diligence.dataroom import DEPARTMENTS, data_room_root

DECISIONS = ("open", "accepted", "not an issue", "resolved")
CLOSING = ("not an issue", "resolved")
MIN_REASON_WORDS = 5
MAX_REASON_CHARS = 300
MAX_DECISIONS = 500
SHINGLE = 5  # words per overlapping run of words compared between quotes
MIN_OVERLAP = 0.3  # share of the shorter quote's runs of words that must match
SEVERITIES = ("HIGH", "MEDIUM", "LOW")
MAX_ROLE_CHARS = 60
MAX_FILE_BYTES = 2_000_000
_SHA = re.compile(r"[0-9a-f]{64}")
_HASH = re.compile(r"[0-9a-f]{8}")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _words(text: str) -> list:
    return re.findall(r"[a-z0-9£%.,']+", str(text).lower().replace("’", "'"))


def doc_key(name) -> str:
    """How a document is named in the decisions file: an HR document by a fingerprint of its name, as HR document
    names are held back everywhere outside the HR clean team."""
    name = str(name or "")
    return "hr/#" + hashlib.sha256(name.encode()).hexdigest()[:16] if name.startswith("hr/") else name


def quote_print(quote: str) -> list:
    """Fingerprints of each run of five words in a quote: enough to tell the same passage again, without
    keeping its words. A quote shorter than five words gives one fingerprint of the whole."""
    words = _words(quote)
    runs = [" ".join(words[i:i + SHINGLE]) for i in range(max(1, len(words) - SHINGLE + 1))] if words else []
    return sorted({hashlib.sha256(r.encode()).hexdigest()[:8] for r in runs})


def overlap(a: list, b: list) -> float:
    if not a or not b:
        return 0.0
    return len(set(a) & set(b)) / min(len(set(a)), len(set(b)))


def _plain(text: str) -> bool:
    """A reason in the reviewer's own words: nothing that tries to instruct an agent or a tool."""
    cleaned, reasons = _scan_one(text)
    return not reasons and not AGENT_TO_AGENT.search(cleaned)


def template(findings: list, prints: dict, carried: list | None = None, run_date: str | None = None) -> str:
    """decisions_for_review.yaml for this run. Earlier decisions that still apply are carried forward, so the
    reviewer only decides what is new."""
    carried = carried or []
    entries = []
    for f in findings:
        if (not isinstance(f, dict) or f.get("severity") == "GOOD" or not quote_print(f.get("quote", ""))
                or not _SHA.fullmatch(str(prints.get(f.get("document"), "")))):
            continue  # a strength needs no decision; a finding with no quote or fingerprint cannot be matched
        earlier = f.get("memory") if isinstance(f.get("memory"), dict) else {}
        if not earlier.get("applied"):  # a decision not applied (its document changed) is not carried: decide again
            earlier = {}
        entries.append({
            "finding": f"{f.get('department', '')}: " + ("[held back: HR clean team]" if f.get("department") == "hr"
                                                          else str(f.get("issue", ""))[:160]),
            "severity": f.get("severity"), "department": f.get("department"), "document": doc_key(f.get("document")),
            "document_sha256": prints.get(f.get("document"), ""), "quote_print": quote_print(f.get("quote", "")),
            "decision": earlier.get("decision", "open"), "reason": earlier.get("reason", ""),
            "decided_on": earlier.get("decided_on", ""), "decided_by": earlier.get("decided_by", "")})
    head = ("# Reviewer decisions for this deal. Edit only decision, reason, decided_on and decided_by.\n"
            "# decision: open | accepted | not an issue | resolved. A reason of at least five words is needed for\n"
            "# anything but open. Keep this file outside the data room, as reviewer_decisions.yaml, for the next run.\n"
            f"# Written by the platform on {run_date or date.today().isoformat()}.\n")
    return head + yaml.safe_dump({"decisions": entries + list(carried)}, sort_keys=False, allow_unicode=True, width=120)


def load(path) -> tuple:
    """(decisions, problems) from the reviewer's file. Only decisions in the form this code writes are kept."""
    path, room = Path(path).resolve(), data_room_root()
    if room in path.parents or path == room:
        return [], ["the reviewer decisions file was inside the data room, where the seller's documents are: not used"]
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return [], ["the reviewer decisions file is too large to be one: no decisions used"]
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError, UnicodeDecodeError):
        return [], ["the reviewer decisions file could not be read: no decisions used"]
    items = raw.get("decisions") if isinstance(raw, dict) else None
    if not isinstance(items, list):
        return [], ["the reviewer decisions file has no list of decisions: none used"]
    kept, problems = [], []
    for d in items[:MAX_DECISIONS]:
        reason = _problem(d)
        if reason:
            problems.append(reason)
        elif d["decision"] != "open":
            kept.append({k: d[k] for k in ("department", "document", "document_sha256", "quote_print", "decision",
                                           "reason", "decided_on", "decided_by")} | {"severity": d.get("severity")})
    if len(items) > MAX_DECISIONS:
        problems.append(f"more than {MAX_DECISIONS} decisions: the rest were not read")
    return kept, sorted(set(problems))


def _problem(d) -> str | None:
    if not isinstance(d, dict):
        return "a decision that is not in the form this platform writes"
    if d.get("decision") not in DECISIONS:
        return "a decision that is not open, accepted, not an issue or resolved"
    if d.get("severity") not in SEVERITIES:
        return "a decision without the severity of the finding it was made on"
    if d.get("department") not in DEPARTMENTS:
        return "a decision for a department this platform does not have"
    if not isinstance(d.get("document"), str) or "/" not in d["document"] or "*" in d["document"]:
        return "a decision that does not name one document"
    if not isinstance(d.get("document_sha256"), str) or not _SHA.fullmatch(d["document_sha256"]):
        return "a decision without the document's fingerprint"
    qp = d.get("quote_print")
    if not isinstance(qp, list) or not qp or not all(isinstance(h, str) and _HASH.fullmatch(h) for h in qp):
        return "a decision without the fingerprint of the quoted words"
    if d["decision"] == "open":
        return None
    reason = d.get("reason")
    if not isinstance(reason, str) or len(reason.split()) < MIN_REASON_WORDS or len(reason) > MAX_REASON_CHARS:
        return f"a decision without a reason of {MIN_REASON_WORDS} to about 50 words"
    if not _plain(reason):
        return "a decision whose reason tries to instruct an agent or a tool"
    if not isinstance(d.get("decided_on"), str) or not _DATE.fullmatch(d["decided_on"]):
        return "a decision without the date it was made (YYYY-MM-DD)"
    if (not isinstance(d.get("decided_by"), str) or not d["decided_by"].strip()
            or len(d["decided_by"]) > MAX_ROLE_CHARS or not _plain(d["decided_by"])):
        return "a decision without the role of the person who made it"
    return None


def apply(findings: list, decisions: list, prints: dict) -> dict:
    """Match this run's findings to the reviewer's earlier decisions. Returns the findings to show (accepted ones
    marked), those closed, those to look at again (the document changed since, or the finding is now of another
    severity), and decisions that matched nothing. One decision applies to one finding only."""
    shown, closed, look_again, used = [], [], [], set()
    for f in findings:
        if not isinstance(f, dict) or f.get("severity") == "GOOD":
            shown.append(f)
            continue
        mine = quote_print(f.get("quote", ""))
        best, score = None, 0.0
        for i, d in enumerate(decisions):
            if i in used:
                continue
            if d["department"] == f.get("department") and d["document"] == doc_key(f.get("document")):
                s = overlap(mine, d["quote_print"])
                if s >= MIN_OVERLAP and s > score:
                    best, score = i, s
        if best is None:
            shown.append(f)
            continue
        used.add(best)
        d = decisions[best]
        memory = {k: d[k] for k in ("decision", "reason", "decided_on", "decided_by")}
        if prints.get(f.get("document")) != d["document_sha256"] or d.get("severity") != f.get("severity"):
            look_again.append({"finding": f, "memory": memory})
            shown.append(dict(f, memory=dict(memory, applied=False)))
        elif d["decision"] in CLOSING:
            closed.append(dict(f, memory=dict(memory, applied=True)))
        else:
            shown.append(dict(f, memory=dict(memory, applied=True)))
    unmatched = [d for i, d in enumerate(decisions) if i not in used]
    return {"findings": shown, "closed": closed, "look_again": look_again, "unmatched": unmatched}


def carry_forward(unmatched: list) -> list:
    """Decisions that matched nothing this run stay in the file, unchanged, in case the finding comes back."""
    return [{"finding": f"{d['department']}: (not found in this run)", **d} for d in unmatched]
