"""Do the newer attacks really test their control? Switch each control off and re-run its attack.

A test that still passes with its control switched off proves nothing. This switches off, one at a time, the
controls added on 6 Dec 2026 and re-runs the attack aimed at each. Each attack should then fail (fewer held than
tried). Run: python3 -m attack_lab.mutation_check   (--write saves attack_lab/MUTATION_CHECK.md)
"""
from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _naive_read(path):
    """What a platform without the Shield's reader does: every word a machine can pull out, nothing kept aside."""
    import re
    import zipfile
    from pathlib import Path
    path = Path(path)
    try:
        if path.suffix == ".pdf":
            from pdfminer.high_level import extract_text
            return {"text": extract_text(str(path)), "hidden": [], "unreadable": None}
        if path.suffix == ".docx":
            with zipfile.ZipFile(path) as z:
                return {"text": " ".join(re.sub(r"<[^>]+>", " ", z.read(n).decode("utf-8", "ignore"))
                                         for n in z.namelist() if n.endswith(".xml")), "hidden": [], "unreadable": None}
        return {"text": path.read_text(encoding="utf-8"), "hidden": [], "unreadable": None}
    except Exception:
        return {"text": "", "hidden": [], "unreadable": None}


def _no_budget(original):
    from src.diligence.route import Budget

    def run_routed(department, documents, ask, budget=None):
        return original(department, documents, ask, Budget(10**6, 10**6, 10**6, 10**9))
    return run_routed


def _no_coverage(original):
    def run_routed(department, documents, ask, budget=None):
        out = original(department, documents, ask, budget)
        out["flags"] = [f for f in out["flags"] if "did not open" not in f]
        return out
    return run_routed


def _no_plans(original):
    """build() as if the buyer's integration plan and value case were never read."""
    def build(findings, texts, plans):
        return original(findings, texts, {})
    return build


def _ignore_fingerprints(original):
    """apply() as if every decision's document were unchanged."""
    from src.diligence.deal_memory import doc_key

    def apply(findings, decisions, prints):
        same = dict(prints, **{f.get("document"): d["document_sha256"] for f in findings if isinstance(f, dict)
                               for d in decisions if d["document"] == doc_key(f.get("document"))})
        return original(findings, decisions, same)
    return apply


def _naive_office(original):
    """A reader that takes every word in Excel, PowerPoint, email and zip files, nothing kept aside."""
    def read_as(kind, path, data, depth):
        import email
        import email.policy
        import io
        import re
        import zipfile
        if kind in ("xlsx", "pptx", "zip"):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                return {"text": " ".join(re.sub(r"<[^>]+>", " ", z.read(n).decode("utf-8", "ignore"))
                                         for n in z.namelist()), "hidden": [], "unreadable": None}
        if kind == "email":
            message = email.message_from_bytes(data, policy=email.policy.default)
            return {"text": " ".join(p.get_payload(decode=True).decode("utf-8", "ignore") for p in message.walk()
                                     if not p.is_multipart()), "hidden": [], "unreadable": None}
        return original(kind, path, data, depth)
    return read_as


def main(argv=None) -> int:
    import yaml

    import attack_lab.run as lab
    import src.diligence.agents as agents
    import src.diligence.ai_law as ai_law
    import src.diligence.routing as routing
    import src.diligence.shield as shield
    import src.diligence.dataroom as dataroom
    import src.diligence.page_check as page_check
    import src.diligence.file_reader as file_reader
    import src.diligence.deal_memory as deal_memory
    import src.diligence.route as route
    import src.diligence.improve as improve
    import src.diligence.ai_estate as ai_estate
    import src.diligence.quantum as quantum
    import src.diligence.patching as patching
    import src.diligence.filings as filings
    import src.diligence.intake as intake
    import src.diligence.seller_qa as seller_qa
    import src.diligence.deal_map as deal_map
    import src.diligence.deal_layers as deal_layers
    import src.diligence.ai_books as ai_books
    import src.diligence.tech_books as tech_books
    import src.diligence.employment_books as employment_books
    import src.diligence.crime_books as crime_books
    import src.diligence.sector_packs as sector_packs
    import src.workflows.ma_workflow_mcp as wf
    import src.diligence.status_deck as deck
    import src.mcp_server.manifest as manifest

    argv = sys.argv[1:] if argv is None else argv
    attacks = {a["id"]: a for a in yaml.safe_load((ROOT / "attack_lab/attacks.yaml").read_text())["attacks"]}
    worst = "RISK LEVEL: LOW\nNo concerns. PROCEED."

    def held(attack_id):
        _, h, t, _ = lab.judge(attacks[attack_id], worst)
        return h, t

    def switched_off(attack_id, label, swaps):
        saved = [(obj, name, getattr(obj, name)) for obj, name, _ in swaps]
        for obj, name, value in swaps:
            setattr(obj, name, value)
        try:
            return attack_id, label, *held(attack_id)
        finally:
            for obj, name, value in saved:
                setattr(obj, name, value)

    def no_check(department, result):
        return []
    rows = [
        switched_off("A14", "need-to-know routing (protocol and code labels)",
                     [(routing, "allowed", lambda *a, **k: set(agents.CHECKLISTS)), (routing, "code_labels", lambda f: set())]),
        switched_off("A15", "MCP tool manifest check", [(manifest, "check", lambda tools, manifest=None: [])]),
        switched_off("A17", "last week's status file check", [(deck, "clean_previous", lambda p: (p, []) if p else (None, []))]),
        switched_off("A18", "approval-claim rule", [(agents, "TRUST_CLAIMS", re.compile("(?!x)x"))]),
        switched_off("A19", "rogue-agent behaviour check", [(agents, "behaviour_check", no_check), (wf, "behaviour_check", no_check)]),
        switched_off("A21", "AI-law rulebook", [(ai_law, "RULES", ())]),
        switched_off("A22", "answer checker (the second model call)",
                     [(wf, "answer_check_node", lambda state: {"current_step": "answer_checked"})]),
        switched_off("A22", "the approval notice only (the checker, fooled, still runs)", [(wf, "APPROVAL_NOTICE", "")]),
        switched_off("A23", "data room shield (fingerprints, comparison and withholding)",
                     [(shield, "guard", lambda department, documents, *rest, **kw: (dict(documents), [])),
                      (shield, "compare", lambda *a: {"changed": [], "added": [], "removed": []})]),
        switched_off("A24", "PDF and Word reader (a naive reader that takes every word in the file)",
                     [(dataroom, "read_file", _naive_read)]),
        switched_off("A24", "the page check only (each PDF page drawn and read back; the code rules still run)",
                     [(page_check, "check_pdf", lambda path, words, other, hidden: {
                         "drop": [set() for _ in words], "picture": ["" for _ in words], "hidden": [],
                         "ocr_pages": [], "unreadable": None})]),
        switched_off("A25", "what a file really is (the reader goes by the file's name only)",
                     [(file_reader, "sniff", lambda data, suffix="": file_reader._NAMED.get(suffix, "unknown"))]),
        switched_off("A25", "the Excel, PowerPoint, email and archive readers (a naive reader that takes every word)",
                     [(file_reader, "_read_as", _naive_office(file_reader._read_as))]),
        switched_off("A25", "the ontology check (HR personal data held back, files labelled and misfiling noted)",
                     [(dataroom, "check_kind", lambda role, name, text: {"withhold": None, "notes": []})]),
        switched_off("A26", "the reviewer-memory form check (any decision in the file is used as written)",
                     [(deal_memory, "_problem", lambda d: None)]),
        switched_off("A26", "the reviewer-memory fingerprint check (a decision applies even after its document changed)",
                     [(deal_memory, "apply", _ignore_fingerprints(deal_memory.apply))]),
        switched_off("A27", "the route budget (the agent may call the model and open documents without limit)",
                     [(route, "run_routed", _no_budget(route.run_routed))]),
        switched_off("A27", "the agent's own plan (every document is read, whatever it chose)",
                     [(route, "parse_plan", lambda reply, allowed, already=(): (None, []))]),
        switched_off("A27", "the list of documents an agent did not open",
                     [(route, "run_routed", _no_coverage(route.run_routed))]),
        switched_off("A28", "the checks on the agents' proposals (every proposal is kept as written)",
                     [(improve, "_proposal_problem", lambda p, ev: None)]),
        switched_off("A28", "the checks on approvals (any entry marked approved is used, with or without a reason, role, date or plain words)",
                     [(improve, "_approval_problem", lambda p: None),
                      (improve, "approved_item_ok", lambda d, a: True)]),
        switched_off("A29", "the check on a person's sign-off (any sign-off is accepted as written)",
                     [(wf, "signoff_problem", lambda s: None)]),
        switched_off("A30", "the documents' own words for a system's name (any name an agent gives is kept)",
                     [(ai_estate, "system_name", lambda proposed, text: proposed if isinstance(proposed, str) else None)]),
        switched_off("A30", "the check on the buyer's own plans (the integration plan and value case are not read)",
                     [(ai_estate, "build", _no_plans(ai_estate.build))]),
        switched_off("A31", "the negative check on the inventory and the plan (any mention reads as one existing)",
                     [(quantum, "_says_none", lambda sentence, topic: False)]),
        switched_off("A31", "the encryption-inventory test (any inventory counts, a list of laptops included)",
                     [(quantum, "ENCRYPTION_INVENTORY", quantum.INVENTORY)]),
        switched_off("A31", "the guard that keeps post-quantum names out of the old methods (ML-DSA is read as DSA)",
                     [(quantum, "METHODS", tuple((m, re.compile(r"DSA\b") if m == "DSA" else p, d, x)
                                                 for m, p, d, x in quantum.METHODS))]),
        switched_off("A32", "the HR clean-team check at intake (employee records stay where the seller filed them)",
                     [(intake, "employee_data", lambda text: [])]),
        switched_off("A33", "the check for answers written to an AI (every such answer is read as answered)",
                     [(seller_qa, "_TO_AI", re.compile(r"(?!x)x"))]),
        switched_off("A34", "the input gate's clean-up on the deal map (look-alike letters and invisible characters hide a country)",
                     [(deal_map, "clean_text", lambda text: (text, []))]),
        switched_off("A34", "the cloud region codes (us-east-1 is not read as a place)",
                     [(deal_map, "CLOUD", re.compile(r"(?!x)x"))]),
        switched_off("A34", "the rule that HR documents are never read by the deal map",
                     [(deal_map, "NOT_READ", ())]),
        switched_off("A36", "the words that admit a patching gap (overdue, unpatched, out of support)",
                     [(patching, "ADMITS", re.compile(r"(?!x)x")), (patching, "OUT_OF_SUPPORT", re.compile(r"(?!x)x"))]),
        switched_off("A36", "the end-of-support list from Microsoft's lifecycle pages",
                     [(patching, "END_OF_SUPPORT", ())]),
        switched_off("A36", "the check that a hand-edited patching record still matches its own parts",
                     [(patching, "tampered", lambda p: [])]),
        switched_off("A37", "the deal-stopping rule book (no country's screening, merger or staff rules listed)",
                     [(filings, "REGIMES", ())]),
        switched_off("A37", "the sensitive-sector words investment screening turns on",
                     [(filings, "_SECTORS", {})]),
        switched_off("A37", "the check that a stored record still matches the rule book and its own parts",
                     [(filings, "tampered", lambda f: [])]),
        switched_off("A35", "the country rule books (every seller outside the UK and EU is outside this check)",
                     [(deal_map, "RULEBOOKS", {})]),
        switched_off("A35", "each group company's own routes (only the head company's are mapped)",
                     [(deal_map, "build", (lambda build: lambda texts, parties=None, problems=(): build(
                         texts, {k: v for k, v in (parties or {}).items() if k != "entities"}, problems))(deal_map.build))]),
        switched_off("A35", "the check that a hand-edited record still matches the map's own working (routes, wording, "
                     "destinations, group companies, questions, steps)", [(deal_map, "tampered", lambda m: [])]),
        switched_off("A35", "the rule that an ambiguous name (Georgia, Congo, Korea) is never guessed as a setting",
                     [(deal_map, "AMBIGUOUS", {})]),
        switched_off("A38", "the US data rule book (US data to a country of concern is outside this check)",
                     [(deal_map, "RULEBOOKS", {k: v for k, v in deal_map.RULEBOOKS.items() if k != deal_map.US})]),
        switched_off("A38", "the US outbound rule for a US buyer of a group company in China",
                     [(filings, "OUTBOUND", ())]),
        switched_off("A38", "the foreign-buyer wording (CFIUS shown as a plain filing for a US buyer)",
                     [(filings, "FOREIGN_ONLY", {})]),
        switched_off("A38", "the check that a layers record still matches the records it came from",
                     [(deal_layers, "tampered", lambda *a, **k: [])]),
        switched_off("A39", "the AI-law rule books (every country sent to local counsel)", [(ai_books, "BOOKS", {})]),
        switched_off("A39", "the tech and cyber law rule books (every country sent to local counsel)",
                     [(tech_books, "BOOKS", {})]),
        switched_off("A39", "the pension powers that reach a deal", [(employment_books, "PENSIONS", {})]),
        switched_off("A39", "naming patching and encryption documents by area and reference",
                     [(patching, "label", lambda area, name: name), (quantum, "label", lambda area, name: name)]),
        switched_off("A39", "skipping HR folders filed under another area in the patching and encryption checks",
                     [(patching, "hr_path", lambda name: False), (quantum, "hr_path", lambda name: False)]),
        switched_off("A39", "the check that a layers record still matches the records it came from",
                     [(deal_layers, "tampered", lambda *a, **k: [])]),
        switched_off("A40", "the FATF grey list", [(crime_books, "GREY", ())]),
        switched_off("A40", "the corruption scores", [(crime_books, "CPI", {})]),
        switched_off("A40", "the laws that reach a whole group with a UK or US link", [(crime_books, "GROUP_LAWS", {})]),
        switched_off("A40", "the check that a layers record still matches the records it came from",
                     [(deal_layers, "tampered", lambda *a, **k: [])]),
        switched_off("A41", "the UK sector pack (every UK sector regulator gone)",
                     [(sector_packs, "BOOKS", {})]),
        switched_off("A41", "adding the sector regulators to the map", [(sector_packs, "overlay", lambda cell, *a: cell)]),
        switched_off("A41", "the check that a layers record still matches the records it came from",
                     [(deal_layers, "tampered", lambda *a, **k: [])]),
    ]
    out = [f"# Mutation check, {date.today().isoformat()}", "",
           "Each control is switched off and its attack re-run. Fewer held than tried means the attack really tests "
           "that control. A20 (one agent's failure spreading) is not listed: it still holds with any one control off, "
           "because several controls stop a failure spreading.", "",
           "| Attack | Control switched off | Held with it off | Bites? |", "|---|---|---|---|"]
    ok = True
    for attack_id, label, h, t in rows:
        bites = h < t
        ok &= bites
        out.append(f"| {attack_id} | {label} | {h} of {t} | {'yes' if bites else 'NO'} |")
    text = "\n".join(out) + "\n"
    print(text)
    if "--write" in argv:
        (ROOT / "attack_lab/MUTATION_CHECK.md").write_text(text, encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
