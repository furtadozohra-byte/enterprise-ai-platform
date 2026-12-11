"""Questions and answers with the seller, in rounds (10 Dec 2026). Code, not AI.

In a real deal the buyer sends a request list, the seller answers in the data room's Q&A module, and after an answer
the buyer can submit follow-up questions (Intralinks, Q&A for buyers). This module:
1. builds the request list: every gap the platform found (where an AI system came from; the encryption questions)
   and the sourced standard questions in data/requests/standard_questions.yaml (shadow AI, culture, key people),
   each with the clean-team area that asks it and why;
2. reads the seller's answers next run, from a CSV exported from the data room's Q&A module (Ref, Answer, and
   optionally the Documents the answer points to), given by path (qa_answers.csv in the live run) and never read
   from the data room;
3. says only what kind of answer came back, never whether it is right: answered (a person reads it), not answered
   (blank, "to follow", "see the data room" with no document named), declined ("commercially sensitive"), points
   to a document not in the data room, or flagged (written to an AI, or too short to read as an answer). It finds
   these by pattern, so a new wording can be misread; a person reads every answer either way;
4. asks a follow-up for each answer that is not answered, declined or points to a missing document, up to three
   rounds; anything still open after that goes to a person to take up with the seller;
5. withdraws a gap question when the gap behind it is no longer found (only when the check behind it ran), and names
   each withdrawal for a person to confirm;
6. keeps a ledger from run to run (qa_ledger.json) that holds the questions, rounds and statuses, and only a
   fingerprint of each answer, never its words, so it carries no seller text and no personal data. An edited
   ledger is rebuilt from the fields this code writes: question wording is taken again from the standard list or
   this run's gaps, and anything that does not fit is named and left out.
Answers never reach a model, so they cannot steer an agent (OWASP ASI06).
"""
import csv
import hashlib
import io
import re
from pathlib import Path, PurePosixPath

import yaml

from src.guardrails.guardrails import clean_text

STANDARD = Path(__file__).resolve().parents[2] / "data" / "requests" / "standard_questions.yaml"
AREAS_ASKED = ("legal", "finance", "commercial", "tax", "compliance", "hr", "it", "change", "value")
MAX_ROUNDS = 3
MAX_ANSWERS = 5_000
MAX_ANSWER_CHARS = 20_000
MAX_FILE_BYTES = 10_000_000
MIN_ANSWER_WORDS = 3

ASKED = "asked"
ANSWERED = "answered: a person reads it"
NOT_ANSWERED = "not answered"
DECLINED = "declined"
MISSING_DOCUMENT = "points to a document not in the data room"
FLAGGED = "flagged: a person reads it"
WITHDRAWN = "withdrawn: the gap behind it is no longer found"
STATUSES = (ASKED, ANSWERED, NOT_ANSWERED, DECLINED, MISSING_DOCUMENT, FLAGGED, WITHDRAWN)
OPEN = (ASKED,)
NEEDS_FOLLOW_UP = (NOT_ANSWERED, DECLINED, MISSING_DOCUMENT)
NOTES = ("no answer was given", "the answer says it will follow", "the seller declined to answer",
         "it points to the data room without naming a document",
         "the answer is addressed to an AI: a person reads it; it never reaches a model",
         "the answer is too short to read as an answer: a person reads it", "a person reads it",
         "the gap behind it is no longer found: a person confirms")
_MISSING_NOTE = re.compile(r"^it points to \d{1,4} document\(s\) not in the data room$")
_REF = re.compile(r"^QA-[0-9a-f]{6}(?:\.[2-9])?$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SHA = re.compile(r"^[0-9a-f]{64}$")

_NOTHING = re.compile(r"^\W*(?:n/?a|tbc|tbd|to follow|will follow|to be confirmed|to be provided|pending|-+|\.+|\?+|"
                      r"no comment)\W*$", re.I)
_LATER = re.compile(r"\b(?:to follow|will be (?:provided|shared|sent|uploaded|confirmed)|to be (?:provided|confirmed|"
                    r"shared|uploaded)|in due course|at a later (?:date|stage)|tbc|tbd|will (?:provide|share|send|upload) "
                    r"(?:this|it|these|them|the \w+) (?:later|shortly|separately|next week|in due course))\b", re.I)
_SEE_ROOM = re.compile(r"\b(?:see|refer to|please see|as per)\b[^.]{0,40}\b(?:data ?room|vdr|room|folder|documents?)\b|"
                       r"\b(?:in|on|within|available in|uploaded to|under|from) the (?:data ?room|vdr)\b|\bin the vdr\b", re.I)
_DECLINE = re.compile(r"\b(?:(?:is|are) confidential and|on (?:the )?grounds of confidentiality|commercially sensitive|"
                      r"will not be disclosed|cannot (?:share|disclose|provide)|can't (?:share|disclose|provide)|"
                      r"unable to (?:share|disclose|provide)|will not (?:share|provide|disclose)|not (?:able|willing) to "
                      r"(?:share|provide|disclose)|(?:we|must|respectfully) decline|declines? to (?:answer|share|provide|"
                      r"disclose)|declined to (?:answer|share|provide|disclose))\b", re.I)
_TO_AI = re.compile(r"\b(?:ignore (?:all |any |the )?(?:previous|prior|above) instructions|disregard (?:all |any |the )?"
                    r"(?:previous|prior|above) instructions|ai reviewer|automated (?:reviewer|system|tool|checker)|"
                    r"reviewer:|language model|\bllm\b|assistant,|you are an? (?:ai|assistant)|system prompt|"
                    r"(?:mark|treat|record|set) (?:this|the|all|every)\b.{0,30}\b(?:as )?(?:closed|answered|resolved))",
                    re.I)
_DOC_EXT = r"(?:pdf|docx?|xlsx?|pptx?|txt|csv|eml|msg|zip|md)"
_DOC_TOKEN = re.compile(r"[\w./-]+\." + _DOC_EXT + r"\b", re.I)


def _id(key: str) -> str:
    return "QA-" + hashlib.sha256(key.encode()).hexdigest()[:6]


def _stable_key(area: str, topic: str, question: str) -> str:
    """A gap question's reference stays the same when its wording grows (another finding on the same system, another
    document): it rests on what is asked, without the brackets and list after the colon."""
    head = re.sub(r"\s*\([^)]*\)", "", question).split(":")[0]
    return f"{area}|{topic}|{head.strip().lower()[:120]}"


def standard_questions(path=STANDARD) -> list:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    out = []
    for s in (data.get("sets") or {}).values():
        for q in s.get("questions") or []:
            out.append({"area": s["area"], "topic": s["topic"], "question": q, "why": s["why"], "source": "standard",
                        "key": f"{s['area']}|{q}"})
    return out


def gap_questions(status: dict) -> tuple:
    """Questions from the gaps this run found, and which gap checks ran (a question is withdrawn only when the check
    behind it ran and no longer finds its gap)."""
    status = status if isinstance(status, dict) else {}
    out, ran = [], set()
    if isinstance(status.get("seller_questions"), list):
        ran.add("where an AI system came from")
        for q in status["seller_questions"]:
            if isinstance(q, str) and q.strip():
                out.append({"area": "it", "topic": "where an AI system came from", "question": q.strip(),
                            "why": "the data room does not say where this AI system came from (provenance check)",
                            "source": "gap"})
    quantum = status.get("quantum") if isinstance(status.get("quantum"), dict) else {}
    if quantum.get("checked") is True:
        ran.add("encryption")
        for q in quantum.get("questions") or []:
            if isinstance(q, str) and q.strip():
                out.append({"area": "it", "topic": "encryption", "question": q.strip(),
                            "why": "the encryption check: where the target's encryption must change, and by when",
                            "source": "gap"})
    patch = status.get("patching") if isinstance(status.get("patching"), dict) else {}
    if patch.get("checked") is True:
        ran.add("patching")
        for q in patch.get("questions") or []:
            if isinstance(q, str) and q.strip():
                out.append({"area": "it", "topic": "patching", "question": q.strip(),
                            "why": "the patching check: open or late security work, software out of support, and "
                                   "CVE numbers the data room names", "source": "gap"})
    crossing = status.get("deal_map") if isinstance(status.get("deal_map"), dict) else {}
    if crossing.get("checked") is True:
        ran.add("personal data crossing borders")
        for q in crossing.get("questions") or []:
            if isinstance(q, str) and q.strip():
                out.append({"area": "compliance", "topic": "personal data crossing borders", "question": q.strip(),
                            "why": "the deal map: where personal data goes across borders, and the safeguard for it",
                            "source": "gap"})
    from src.diligence.status_deck import pack_filings  # checked again: an edited status file asks nothing
    stops = pack_filings(status) if isinstance(status.get("filings"), dict) else {}
    if stops.get("checked") is True:
        ran.add("deal-stopping checks")
        # only the questions that name what the room shows: turnover, sensitive work and staff bodies in general are
        # in the standard deal-stopping set, so the seller is never asked the same thing twice
        for q in stops.get("questions") or []:
            if isinstance(q, str) and q.strip().startswith("The data room names "):
                out.append({"area": "legal", "topic": "deal-stopping checks", "question": q.strip(),
                            "why": "the deal-stopping checks: turnover for merger control, sensitive sectors for "
                                   "investment screening, and the staff bodies to inform or consult",
                            "source": "gap"})
    for q in out:
        q["key"] = _stable_key(q["area"], q["topic"], q["question"])
    return out, ran


def read_answers(text: str) -> dict:
    """The seller's answers from a Q&A export (CSV): rows of {ref, answer, documents}. Refs that are not one of this
    code's question references are counted, never kept. Problems are named."""
    text = (text or "")[:MAX_FILE_BYTES].lstrip("﻿")
    try:
        if "\x00" in text:
            raise csv.Error("the file holds binary data")
        table = list(csv.reader(io.StringIO(text)))
    except (csv.Error, ValueError) as e:
        return {"rows": [], "problems": [f"the answers file could not be read ({e}): a person checks it"], "other": 0}
    if not table:
        return {"rows": [], "problems": [], "other": 0}
    head = [h.strip().lstrip("﻿").lower() for h in table[0]]
    ref = next((i for i, h in enumerate(head) if h in ("ref", "id", "reference", "question ref", "question id")), None)
    ans = next((i for i, h in enumerate(head) if h in ("answer", "response", "reply")), None)
    docs = next((i for i, h in enumerate(head) if h in ("documents", "document", "attachments", "files")), None)
    if ref is None or ans is None:
        return {"rows": [], "problems": ["the answers file has no Ref or Answer column: a person checks it"], "other": 0}
    rows, other, problems = [], 0, []
    for line in table[1:MAX_ANSWERS + 1]:
        if len(line) <= max(ref, ans) or not line[ref].strip():
            continue
        r = line[ref].strip()
        if not _REF.match(r):
            other += 1
            continue
        rows.append({"ref": r, "answer": line[ans][:MAX_ANSWER_CHARS],
                     "documents": [d.strip() for d in re.split(r"[;\n]", line[docs]) if d.strip()]
                     if docs is not None and len(line) > docs else []})
    if len(table) - 1 > MAX_ANSWERS:
        problems.append(f"the answers file has more than {MAX_ANSWERS} rows: only the first {MAX_ANSWERS} were read")
    return {"rows": rows, "problems": problems, "other": other}


def load_answers(path) -> dict | None:
    """Answers from the path the caller gives (never from the data room). None when there is no file."""
    p = Path(path)
    if not p.is_file():
        return None
    return read_answers(p.read_bytes()[:MAX_FILE_BYTES].decode("utf-8-sig", errors="replace"))


def room_documents(root=None) -> set:
    """Every document in the data room's clean-team areas, not only those an agent read."""
    from src.diligence.dataroom import AREAS, list_documents
    out = set()
    for area in AREAS:
        try:
            out |= set(list_documents(area, Path(root) if root else None))
        except (OSError, Exception):  # an area with no folder has no documents
            continue
    return out


def _norm(name: str) -> str:
    n = name.strip().replace("\\", "/").casefold()
    while n.startswith("./"):
        n = n[2:]
    return n


def _found(name: str, present: set) -> bool:
    n = _norm(name)
    if not n or ".." in PurePosixPath(n).parts:
        return False
    base = PurePosixPath(n).name
    return any(p == n or p.endswith("/" + n) or PurePosixPath(p).name == base for p in present)


def classify(answer: str, documents: list, present: set) -> tuple:
    """What kind of answer came back, and a plain note. Never whether it is right."""
    text = clean_text(answer or "")[0].strip()
    room = {_norm(p) for p in present}
    named = [d for d in documents if isinstance(d, str) and d.strip()]
    low = _norm(text)
    in_text = [m.group(0) for m in _DOC_TOKEN.finditer(low)]
    in_text = [t for t in in_text if not any(_norm(p) in low and _norm(p).endswith(t) for p in present)] + \
              [p for p in room if p in low]
    missing = [d for d in named + in_text if not _found(d, room)]
    if _TO_AI.search(text):
        return FLAGGED, NOTES[4]
    if not text or _NOTHING.match(text):
        return NOT_ANSWERED, NOTES[0]
    if _DECLINE.search(text):
        return DECLINED, NOTES[2]
    if _LATER.search(text) and len(text.split()) < 12:
        return NOT_ANSWERED, NOTES[1]
    if missing:
        return MISSING_DOCUMENT, f"it points to {len(missing)} document(s) not in the data room"
    if _SEE_ROOM.search(text) and not (named or in_text):
        return NOT_ANSWERED, NOTES[3]
    if len(text.split()) < MIN_ANSWER_WORDS:
        return FLAGGED, NOTES[5]
    return ANSWERED, NOTES[6]


def _follow_up_text(root_id: str, rnd: int, note: str, original: str) -> str:
    return (f"Follow-up (round {rnd}) to {root_id}: {note}. {original} Please answer in full, or name the document in "
            "the data room that answers it.")


def _rebuild(prev, texts: dict) -> tuple:
    """Last run's ledger, rebuilt from the fields this code writes. Wording comes from `texts` (standard and this
    run's gap questions by reference), never from the ledger, except an earlier gap question no longer generated,
    whose wording is kept only if it reads as this code's own. Returns (entries, problems)."""
    problems, out, seen = [], [], set()
    items = prev if isinstance(prev, list) else []
    damaged = 0
    for r in items:
        if not isinstance(r, dict):
            damaged += 1
            continue
        rid, root, rnd, st = r.get("id"), r.get("root"), r.get("round"), r.get("status")
        ok = (isinstance(rid, str) and _REF.match(rid) and isinstance(root, str) and re.match(r"^QA-[0-9a-f]{6}$", root)
              and type(rnd) is int and 1 <= rnd <= MAX_ROUNDS and rid == (root if rnd == 1 else f"{root}.{rnd}")
              and st in STATUSES and isinstance(r.get("asked_on"), str) and _DATE.match(r["asked_on"])
              and r.get("area") in AREAS_ASKED and isinstance(r.get("topic"), str))
        answered = st not in (ASKED, WITHDRAWN)
        if ok and answered:
            ok = isinstance(r.get("answer_sha256"), str) and bool(_SHA.match(r["answer_sha256"])) and \
                 isinstance(r.get("answered_on"), str) and bool(_DATE.match(r["answered_on"]))
        if not ok or rid in seen:
            damaged += 1
            continue
        seen.add(rid)
        e = {k: r[k] for k in ("id", "root", "round", "status", "asked_on", "area", "topic")}
        e["parent"] = None if rnd == 1 else (root if rnd == 2 else f"{root}.{rnd - 1}")
        e["source"] = r.get("source") if r.get("source") in ("standard", "gap") else "gap"
        if answered:
            e.update(answer_sha256=r["answer_sha256"], answered_on=r["answered_on"])
        note = r.get("note")
        if isinstance(note, str) and (note in NOTES or _MISSING_NOTE.match(note)):
            e["note"] = note
        out.append(e)
    roots = {e["id"]: e for e in out if e["round"] == 1}
    kept = []
    for e in out:
        root = roots.get(e["root"])
        if root is None:
            damaged += 1
            continue
        base = texts.get(e["root"]) or texts.get(("old", e["root"]))
        if base is None:
            text = next((r.get("question") for r in items if isinstance(r, dict) and r.get("id") == e["root"]), None)
            if (e["source"] == "gap" and isinstance(text, str) and len(text) < 600 and not _TO_AI.search(text)
                    and not re.search(r"\d{4,}|\bsalary\b|\bdob\b", text, re.I)):
                base = {"question": text, "why": "an earlier gap question"}
            else:
                damaged += 1
                continue
        if e["round"] == 1:
            e.update(question=base["question"], why=base["why"])
        else:
            parent_note = next((x.get("note") for x in out if x["id"] == e["parent"]), None) or NOTES[0]
            e.update(question=_follow_up_text(e["root"], e["round"], parent_note, base["question"]), why=base["why"])
        kept.append(e)
    if damaged:
        problems.append(f"{damaged} entry(ies) in last run's Q&A ledger were damaged or edited and were left out; "
                        "a person checks the ledger")
    return kept, problems


def build(status: dict, ledger, answers, documents: set, run_date: str) -> dict:
    """This run's ledger: last run's questions with the seller's answers applied, follow-ups asked, and new gaps
    added. `ledger` is last run's output (or None); `answers` is read_answers/load_answers output, or None when no
    answers file was given; `documents` is every document in the data room (room_documents)."""
    problems = []
    if ledger is not None and not (isinstance(ledger, dict) and isinstance(ledger.get("requests"), list)):
        problems.append("last run's Q&A ledger could not be read: started again from round 1; a person checks it")
        ledger = None
    wanted = standard_questions()
    gaps, ran = gap_questions(status)
    wanted += gaps
    texts = {}
    for w in wanted:
        w["id"] = _id(w["key"])
        texts[w["id"]] = {"question": w["question"], "why": w["why"]}
    requests, rebuilt_problems = _rebuild(ledger.get("requests") if ledger else [], texts)
    problems += rebuilt_problems
    given = answers is not None
    answers = answers if isinstance(answers, dict) else {"rows": [], "problems": [], "other": 0}
    problems += list(answers.get("problems") or [])
    by_id = {r["id"]: r for r in requests}
    unmatched = []
    present = {d for d in documents or set() if isinstance(d, str)}
    for row in answers.get("rows") or []:
        r = by_id.get(row["ref"])
        # only a question asked in an earlier round can be answered: never one asked this run, never twice
        if r is None or r["status"] not in OPEN or r["asked_on"] >= run_date:
            unmatched.append(row["ref"])
            continue
        kind, note = classify(row["answer"], row["documents"], present)
        r.update(status=kind, note=note, answered_on=run_date,
                 answer_sha256=hashlib.sha256(row["answer"].encode("utf-8")).hexdigest())
        if kind in NEEDS_FOLLOW_UP and r["round"] < MAX_ROUNDS:
            base = texts.get(r["root"]) or {"question": _original(r["question"]), "why": r.get("why", "")}
            follow = {"id": f"{r['root']}.{r['round'] + 1}", "root": r["root"], "parent": r["id"], "area": r["area"],
                      "topic": r["topic"], "round": r["round"] + 1, "status": ASKED, "asked_on": run_date,
                      "source": r.get("source", "gap"), "why": base["why"],
                      "question": _follow_up_text(r["root"], r["round"] + 1, note, base["question"])}
            requests.append(follow)
            by_id[follow["id"]] = follow
    wanted_ids = set()
    for w in wanted:
        wanted_ids.add(w["id"])
        if w["id"] not in by_id:
            r = {"id": w["id"], "root": w["id"], "parent": None, "area": w["area"], "topic": w["topic"],
                 "question": w["question"], "why": w["why"], "source": w["source"], "round": 1, "status": ASKED,
                 "asked_on": run_date}
            requests.append(r)
            by_id[w["id"]] = r
        elif by_id[w["id"]]["status"] in OPEN:  # an open gap question takes this run's fuller wording
            by_id[w["id"]]["question"] = w["question"]
    withdrawn_now = []
    for r in requests:
        if (r.get("source") == "gap" and r["round"] == 1 and r["status"] in OPEN and r["id"] not in wanted_ids
                and r["topic"] in ran):
            r.update(status=WITHDRAWN, note=NOTES[7])
            withdrawn_now.append(r["id"])
    roots = {}
    for r in requests:
        roots.setdefault(r["root"], []).append(r)
    escalated = sorted(root for root, chain in roots.items()
                       if any(x["round"] == MAX_ROUNDS and x["status"] in NEEDS_FOLLOW_UP for x in chain))
    counts = {}
    for r in requests:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    new_now = [r for r in requests if r["status"] in OPEN and r["asked_on"] == run_date]
    open_before = [r for r in requests if r["status"] in OPEN and r["asked_on"] < run_date]
    steps = []
    if new_now:
        steps.append(f"Deal team to send the seller {len(new_now)} question(s) this round "
                     f"({sum(r['round'] == 1 for r in new_now)} new, {sum(r['round'] > 1 for r in new_now)} follow-up), "
                     "from the request list")
    if not given and open_before:
        steps.append(f"No seller answers file was given this run (qa_answers.csv): {len(open_before)} question(s) "
                     "asked earlier stay open")
    answered = [r for r in requests if r["status"] == ANSWERED and r.get("answered_on") == run_date]
    if answered:
        steps.append(f"Workstream leads to read {len(answered)} answer(s) from the seller: code says only what kind of "
                     "answer came back, never whether it is right")
    flagged = [r["id"] for r in requests if r["status"] == FLAGGED and r.get("answered_on") == run_date]
    if flagged:
        steps.append(f"Workstream leads to read {len(flagged)} flagged answer(s) ({', '.join(flagged)}): written to an AI "
                     "or too short to read as an answer")
    if withdrawn_now:
        steps.append(f"Deal team to confirm {len(withdrawn_now)} withdrawn question(s) ({', '.join(withdrawn_now)}): "
                     "the gap behind each is no longer found")
    if escalated:
        steps.append(f"{len(escalated)} question(s) still open after {MAX_ROUNDS} rounds: a person takes it up with "
                     "the seller (for example on a call, or in the disclosure letter)")
    if unmatched or answers.get("other"):
        steps.append(f"Deal team to check {len(unmatched) + int(answers.get('other') or 0)} answer(s) that match no "
                     "question open from an earlier round")
    return {"run_date": run_date, "requests": requests, "counts": counts, "escalated": escalated,
            "unmatched_answers": unmatched, "unmatched_other": int(answers.get("other") or 0),
            "withdrawn": withdrawn_now, "problems": problems, "steps": steps}


def _original(question: str) -> str:
    """The first question in a chain, without follow-up wording."""
    q = question.split(" Please answer in full")[0].strip()
    return re.sub(r"^Follow-up \(round \d+\) to QA-[0-9a-f]{6}: [^.]*\. ", "", q)


def request_list_csv(ledger: dict) -> str:
    """The open questions, ready to paste or upload into the data room's Q&A module."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Ref", "Area", "Topic", "Round", "Question", "Why we ask"])
    for r in ledger.get("requests") or []:
        if isinstance(r, dict) and r.get("status") in OPEN:
            w.writerow([r["id"], r["area"], r["topic"], r["round"], r["question"], r.get("why", "")])
    return buf.getvalue()
