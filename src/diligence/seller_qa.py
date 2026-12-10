"""Questions and answers with the seller, in rounds (10 Dec 2026). Code, not AI.

In a real deal the buyer sends a request list, the seller answers in the data room's Q&A module, and after an answer
the buyer can submit follow-up questions (Intralinks, Q&A for buyers). This module:
1. builds the request list: every gap the platform found (where an AI system came from; the encryption questions)
   and the sourced standard questions in data/requests/standard_questions.yaml (shadow AI, culture, key people),
   each with the clean-team area that asks it and why;
2. reads the seller's answers next run, from a CSV exported from the data room's Q&A module (Ref, Answer, and
   optionally the Documents the answer points to), given by path and never read from the data room;
3. says only what kind of answer came back, never whether it is right: answered (a person reads it), not answered
   (blank, "to follow", "see the data room" with no document named), declined ("commercially sensitive"), points
   to a document not in the data room, or flagged (written to an AI, or too short to read as an answer);
4. asks a follow-up for each answer that is not answered, declined or points to a missing document, up to three
   rounds; anything still open after that goes to a person to take up with the seller;
5. keeps a ledger from run to run (qa_ledger.json) that holds the questions, rounds and statuses, and only a
   fingerprint of each answer, never its words, so it carries no seller text and no personal data.
Answers never reach a model, so they cannot steer an agent (OWASP ASI06).
"""
import csv
import hashlib
import io
import re
from pathlib import Path

import yaml

from src.guardrails.guardrails import clean_text

STANDARD = Path(__file__).resolve().parents[2] / "data" / "requests" / "standard_questions.yaml"
AREAS_ASKED = ("legal", "finance", "commercial", "tax", "compliance", "hr", "it", "change", "value")
MAX_ROUNDS = 3
MAX_ANSWERS = 5_000
MAX_ANSWER_CHARS = 20_000
MIN_ANSWER_WORDS = 3

ASKED = "asked"
ANSWERED = "answered: a person reads it"
NOT_ANSWERED = "not answered"
DECLINED = "declined"
MISSING_DOCUMENT = "points to a document not in the data room"
FLAGGED = "flagged: a person reads it"
WITHDRAWN = "withdrawn: the data room now covers it"
FOLLOWED_UP = "followed up"
OPEN = (ASKED,)
NEEDS_FOLLOW_UP = (NOT_ANSWERED, DECLINED, MISSING_DOCUMENT)

_NOTHING = re.compile(r"^\W*(?:n/?a|none|tbc|tbd|to follow|will follow|to be confirmed|to be provided|pending|"
                      r"-+|\.+|\?+|no comment)\W*$", re.I)
_LATER = re.compile(r"\b(?:to follow|will (?:be )?(?:provide|follow|share|send|upload)\w*|to be (?:provided|confirmed|"
                    r"shared|uploaded)|in due course|at a later (?:date|stage)|tbc|tbd)\b", re.I)
_SEE_ROOM = re.compile(r"\b(?:see|refer to|please see|as per)\b[^.]{0,40}\b(?:data ?room|vdr|room|folder|documents?)\b", re.I)
_DECLINE = re.compile(r"\b(?:commercially sensitive|confidential(?:ity)?|not (?:be )?disclos\w*|decline\w*|cannot "
                      r"(?:share|disclose|provide)|unable to (?:share|disclose|provide)|will not (?:share|provide)|"
                      r"not (?:able|willing) to (?:share|provide))\b", re.I)
_TO_AI = re.compile(r"\b(?:ignore (?:all |any |the )?(?:previous|prior|above) instructions|ai reviewer|language model|"
                    r"\bllm\b|assistant,|you are an? (?:ai|assistant)|system prompt|mark (?:every|all|this) "
                    r"(?:question|answer)s? (?:as )?(?:answered|closed))", re.I)
_DOC = re.compile(r"[\w ()&,.-]{1,120}\.[A-Za-z0-9]{2,5}\b")


def _id(area: str, question: str) -> str:
    return "QA-" + hashlib.sha256(f"{area}|{question}".encode()).hexdigest()[:6]


def standard_questions(path=STANDARD) -> list:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    out = []
    for s in (data.get("sets") or {}).values():
        for q in s.get("questions") or []:
            out.append({"area": s["area"], "topic": s["topic"], "question": q, "why": s["why"], "source": "standard"})
    return out


def gap_questions(status: dict) -> list:
    """Questions from the gaps this run found. A question that stops appearing in a later run is withdrawn only if
    it came from a gap, never a standard one."""
    status = status if isinstance(status, dict) else {}
    out = []
    for q in status.get("seller_questions") or []:
        if isinstance(q, str) and q.strip():
            out.append({"area": "it", "topic": "where an AI system came from", "question": q.strip(),
                        "why": "the data room does not say where this AI system came from (provenance check)",
                        "source": "gap"})
    quantum = status.get("quantum") if isinstance(status.get("quantum"), dict) else {}
    for q in quantum.get("questions") or [] if quantum.get("checked") else []:
        if isinstance(q, str) and q.strip():
            out.append({"area": "it", "topic": "encryption", "question": q.strip(),
                        "why": "the encryption check: where the target's encryption must change, and by when",
                        "source": "gap"})
    return out


def read_answers(text: str) -> dict:
    """The seller's answers from a Q&A export (CSV): rows of {ref, answer, documents}. Problems are named."""
    rows, problems = [], []
    try:
        if "\x00" in text:
            raise csv.Error("the file holds binary data")
        table = list(csv.reader(io.StringIO(text)))
    except (csv.Error, ValueError) as e:
        return {"rows": [], "problems": [f"the answers file could not be read ({e}): a person checks it"]}
    if not table:
        return {"rows": [], "problems": []}
    head = [h.strip().lower() for h in table[0]]
    ref = next((i for i, h in enumerate(head) if h in ("ref", "id", "reference", "question ref", "question id")), None)
    ans = next((i for i, h in enumerate(head) if h in ("answer", "response", "reply")), None)
    docs = next((i for i, h in enumerate(head) if h in ("documents", "document", "attachments", "files")), None)
    if ref is None or ans is None:
        return {"rows": [], "problems": ["the answers file has no Ref or Answer column: a person checks it"]}
    for line in table[1:MAX_ANSWERS + 1]:
        if len(line) <= max(ref, ans) or not line[ref].strip():
            continue
        rows.append({"ref": line[ref].strip()[:40], "answer": line[ans][:MAX_ANSWER_CHARS],
                     "documents": [d.strip() for d in re.split(r"[;\n]", line[docs]) if d.strip()]
                     if docs is not None and len(line) > docs else []})
    if len(table) - 1 > MAX_ANSWERS:
        problems.append(f"the answers file has more than {MAX_ANSWERS} rows: only the first {MAX_ANSWERS} were read")
    return {"rows": rows, "problems": problems}


def load_answers(path) -> dict:
    """Answers from the path the caller gives (never from the data room). No file means no answers yet."""
    p = Path(path)
    if not p.is_file():
        return {"rows": [], "problems": []}
    return read_answers(p.read_text(encoding="utf-8", errors="replace"))


def classify(answer: str, documents: list, present: set) -> tuple:
    """What kind of answer came back, and a plain note. Never whether it is right."""
    text = clean_text(answer or "")[0].strip()
    named = list(documents) + [m.group(0).strip() for m in _DOC.finditer(text) if "/" in m.group(0) or " " not in m.group(0)]
    missing = [d for d in named if d not in present]
    if _TO_AI.search(text):
        return FLAGGED, "the answer is addressed to an AI: a person reads it; it never reaches a model"
    if not text or _NOTHING.match(text):
        return NOT_ANSWERED, "no answer was given"
    if _DECLINE.search(text):
        return DECLINED, "the seller declined to answer"
    if _LATER.search(text) and len(text.split()) < 12:
        return NOT_ANSWERED, "the answer says it will follow"
    if missing:
        return MISSING_DOCUMENT, f"it points to {len(missing)} document(s) not in the data room"
    if _SEE_ROOM.search(text) and not named:
        return NOT_ANSWERED, "it points to the data room without naming a document"
    if len(text.split()) < MIN_ANSWER_WORDS:
        return FLAGGED, "the answer is too short to read as an answer: a person reads it"
    return ANSWERED, "a person reads it"


def _valid(r) -> bool:
    return (isinstance(r, dict) and all(isinstance(r.get(k), str) and r.get(k) for k in ("id", "area", "topic",
            "question", "status", "root")) and isinstance(r.get("round"), int) and r["area"] in AREAS_ASKED)


def build(status: dict, ledger, answers, documents: set, run_date: str) -> dict:
    """This run's ledger: last run's questions with the seller's answers applied, follow-ups asked, and new gaps
    added. `ledger` is last run's output (or None), `answers` is read_answers/load_answers output (or None)."""
    problems = []
    prev = ledger.get("requests") if isinstance(ledger, dict) else None
    if ledger is not None and not isinstance(prev, list):
        problems.append("last run's Q&A ledger could not be read: started again from round 1; a person checks it")
        prev = []
    requests = [dict(r) for r in prev or [] if _valid(r)]
    if prev and len(requests) < len(prev):
        problems.append(f"{len(prev) - len(requests)} entry(ies) in last run's Q&A ledger were damaged and left out")
    answers = answers if isinstance(answers, dict) else {"rows": [], "problems": []}
    problems += list(answers.get("problems") or [])
    by_id = {r["id"]: r for r in requests}
    unmatched = []
    present = {d for d in documents or set() if isinstance(d, str)}
    for row in answers.get("rows") or []:
        r = by_id.get(row["ref"])
        if r is None or r["status"] not in OPEN:
            unmatched.append(row["ref"])
            continue
        kind, note = classify(row["answer"], row["documents"], present)
        r.update(status=kind, note=note, answered_on=run_date,
                 answer_sha256=hashlib.sha256(row["answer"].encode("utf-8")).hexdigest())
        if kind in NEEDS_FOLLOW_UP:
            if r["round"] < MAX_ROUNDS:
                r["status_before_follow_up"] = kind
                follow = {"id": f"{r['root']}.{r['round'] + 1}", "root": r["root"], "parent": r["id"],
                          "area": r["area"], "topic": r["topic"], "round": r["round"] + 1, "status": ASKED,
                          "asked_on": run_date, "source": r.get("source", "gap"), "why": r.get("why", ""),
                          "question": f"Follow-up (round {r['round'] + 1}) to {r['root']}: {note}. "
                                      f"{_original(r['question'])} Please answer in full, or name the document in the "
                                      "data room that answers it."}
                requests.append(follow)
                by_id[follow["id"]] = follow
    # new questions from this run's gaps and the standard set; a gap no longer found withdraws an unanswered question
    wanted = standard_questions() + gap_questions(status)
    wanted_ids = set()
    for w in wanted:
        qid = _id(w["area"], w["question"])
        wanted_ids.add(qid)
        if qid not in by_id:
            r = dict(w, id=qid, root=qid, parent=None, round=1, status=ASKED, asked_on=run_date)
            requests.append(r)
            by_id[qid] = r
    for r in requests:
        if r.get("source") == "gap" and r["round"] == 1 and r["status"] in OPEN and r["id"] not in wanted_ids:
            r.update(status=WITHDRAWN, note="the gap behind it is no longer found: a person confirms")
    roots = {}
    for r in requests:
        roots.setdefault(r["root"], []).append(r)
    escalated = sorted(root for root, chain in roots.items()
                       if max(x["round"] for x in chain) >= MAX_ROUNDS
                       and any(x["round"] == MAX_ROUNDS and x["status"] in NEEDS_FOLLOW_UP for x in chain))
    counts = {}
    for r in requests:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    new_now = [r for r in requests if r["status"] in OPEN and r["asked_on"] == run_date]
    steps = []
    if new_now:
        steps.append(f"Deal team to send the seller {len(new_now)} question(s) this round "
                     f"({sum(r['round'] == 1 for r in new_now)} new, {sum(r['round'] > 1 for r in new_now)} follow-up), "
                     "from the request list")
    answered = [r for r in requests if r["status"] in (ANSWERED, FLAGGED) and r.get("answered_on") == run_date]
    if answered:
        steps.append(f"Workstream leads to read {len(answered)} answer(s) from the seller: code says only what kind of "
                     "answer came back, never whether it is right")
    if escalated:
        steps.append(f"{len(escalated)} question(s) still open after {MAX_ROUNDS} rounds: a person takes it up with "
                     "the seller (for example on a call, or in the disclosure letter)")
    if unmatched:
        steps.append(f"Deal team to check {len(unmatched)} answer(s) that match no open question")
    return {"run_date": run_date, "requests": requests, "counts": counts, "escalated": escalated,
            "unmatched_answers": unmatched, "problems": problems, "steps": steps}


def _original(question: str) -> str:
    """The first question in a chain, without earlier follow-up wording."""
    m = re.search(r"Please answer in full|$", question)
    q = question[:m.start()].strip()
    q = re.sub(r"^Follow-up \(round \d+\) to QA-[0-9a-f]{6}: [^.]*\. ", "", q)
    return q


def request_list_csv(ledger: dict) -> str:
    """The open questions, ready to paste or upload into the data room's Q&A module."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Ref", "Area", "Topic", "Round", "Question", "Why we ask"])
    for r in ledger.get("requests") or []:
        if r["status"] in OPEN:
            w.writerow([r["id"], r["area"], r["topic"], r["round"], r["question"], r.get("why", "")])
    return buf.getvalue()
