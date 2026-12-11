"""Known exploited flaws and patching (11 Dec 2026): what the target's own documents say about keeping its systems
patched, products out of support, and CVE numbers for a person to check against CISA's catalogue. Code, not AI."""
import copy
import datetime
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["PLATFORM_NO_DOTENV"] = "1"

from src.diligence import patching as pt  # noqa: E402
from src.diligence.deal_map import label as L  # noqa: E402

DAY = datetime.date(2026, 12, 11)


def build(text, dept="it", name="it/a.txt"):
    return pt.build({dept: {name: text}}, DAY)


def test_the_sample_room_admits_open_security_work_and_old_software():
    texts = {"it": {f"it/{p.name}": p.read_text(encoding="utf-8") for p in (ROOT / "data/dataroom/it").glob("*.txt")}}
    out = pt.build(texts, DAY)
    assert out["process"]["status"] == pt.GAP
    assert out["process"]["gap_documents"] == [L("it", "it/security_review_2026.txt"), L("it", "it/systems_inventory.txt")]
    assert out["questions"] and out["steps"] and out["it_read"]


def test_a_room_that_never_mentions_patching_is_never_clean():
    out = build("The company runs its customer platform on a public cloud.")
    assert out["process"]["status"] == pt.NOT_MENTIONED
    assert any("not known to be patched" in s for s in out["steps"])


def test_a_described_process_is_named_and_a_slow_window_is_shown_against_cyber_essentials():
    out = build("Security patches are installed within 30 days of release.")
    assert out["process"]["status"] == pt.NAMED and out["slow"] == [{"document": L("it", "it/a.txt"), "days": 30}]
    assert any("30 calendar days" in q and "14 days Cyber Essentials" in q for q in out["questions"])
    assert build("Critical patches are applied within 7 days.")["slow"] == []


def test_a_deadline_for_other_work_is_not_a_patching_window():
    out = build("The review recommended closing both security findings within 30 days.")
    assert out["slow"] == []


def test_admitted_gaps_are_found_in_plain_words():
    for text in ("Twelve servers remain unpatched.", "Security updates are three months overdue.",
                 "Two high-severity findings remain open.", "The patch backlog is growing.",
                 "Critical vulnerabilities have not been remediated.",
                 "The billing server runs on an operating system whose vendor support ended in 2023."):
        assert build(text)["process"]["status"] == pt.GAP, text
    assert build("Audit findings remain open.", dept="finance", name="finance/a.txt")["process"]["status"] \
        == pt.NOT_MENTIONED  # an audit's findings are not security work


def test_products_out_of_support_are_dated_from_microsofts_lifecycle_pages():
    out = build("Email runs on Exchange Server 2019. File servers run Windows Server 2012 R2 and Windows Server 2016.")
    rows = {r["product"]: r for r in out["end_of_support"]}
    assert rows["Exchange Server 2016 or 2019"]["ended"] and rows["Exchange Server 2016 or 2019"]["ends"] == "2025-10-14"
    assert rows["Windows Server 2012"]["ended"] and rows["Windows Server 2012"]["ends"] == "2026-10-13"
    assert rows["Windows Server 2016"]["ended"] is False and rows["Windows Server 2016"]["ends"] == "2027-01-12"
    assert out["process"]["status"] == pt.NOT_MENTIONED  # naming a product says nothing about how it is patched
    assert any("Windows Server 2016" in s for s in out["steps"])
    assert build("Kiosks run Windows 10 IoT Enterprise LTSC 2021.")["end_of_support"] == []  # still supported
    assert [r["product"] for r in build("Kiosks run Windows 10 Enterprise LTSC 2021.")["end_of_support"]] == \
        ["Windows 10 Enterprise LTSC 2021"]  # ends 12 Jan 2027


def test_cve_numbers_go_to_a_person_and_the_code_never_says_they_are_or_are_not_on_the_catalogue():
    out = build("The September review found cve-2026-105519 on the web server, patched in October.")
    assert out["cves"] == [{"id": "CVE-2026-105519", "documents": [L("it", "it/a.txt")]}]
    assert any("CVE-2026-105519" in s and "Known Exploited Vulnerabilities" in s for s in out["steps"])
    assert not any("is on CISA" in x or "is not on CISA" in x for x in out["questions"] + out["steps"])


def test_hr_documents_and_the_buyers_plans_are_never_read_and_no_sentence_reaches_the_record():
    secret = "Twelve servers remain unpatched and the payroll system runs Windows Server 2012."
    out = pt.build({"hr": {"hr/a.txt": secret}}, DAY)
    assert out["process"]["status"] == pt.NOT_MENTIONED and out["end_of_support"] == []
    out = build(secret)
    assert secret not in json.dumps(out) and "Twelve servers" not in json.dumps(out)


def test_no_technology_document_read_means_the_check_is_incomplete():
    out = build("Security patches are installed monthly.", dept="legal", name="legal/a.txt")
    assert out["it_read"] is False and any("incomplete" in s for s in out["steps"])


def _record():
    from src.diligence.sample_deck import run_sample
    return run_sample()


def test_the_pack_shows_the_check_and_a_damaged_record_is_never_clean():
    from src.diligence.status_deck import build_status
    record = _record()
    st = build_status(copy.deepcopy(record), run_date="2026-12-11")
    p = st["patching"]
    assert p["checked"] and p["process"]["status"] == pt.GAP and p["questions"]
    for damage in (None, "x", {**record["patching"], "process": {"status": "all patched", "documents": []}},
                   {**record["patching"], "cves": [{"id": "CVE-2026-1"}]},
                   {**record["patching"], "end_of_support": [{"product": "Windows 10"}]},
                   {**record["patching"], "questions": []},
                   {**record["patching"], "process": {**record["patching"]["process"], "status": pt.NAMED}}):
        bad = copy.deepcopy(record)
        bad["patching"] = damage
        out = build_status(bad, run_date="2026-12-11")
        assert out["patching"]["checked"] is False
        assert any("patching check is missing" in s for s in out["next_steps"])


def test_the_seller_is_asked_the_standard_and_the_gap_questions():
    from src.diligence import seller_qa
    from src.diligence.status_deck import build_status
    st = build_status(_record(), run_date="2026-12-11")
    qs, ran = seller_qa.gap_questions(st)
    assert "patching" in ran and any(q["topic"] == "patching" for q in qs)
    std = seller_qa.standard_questions()
    assert any(q["topic"] == "known exploited flaws" and "Known Exploited Vulnerabilities" in q["question"] for q in std)


def test_the_deck_and_handover_notes_show_it(tmp_path):
    from pptx import Presentation

    from src.diligence.handover import write_handover
    from src.diligence.status_deck import build_status, write_deck
    record = _record()
    st = build_status(copy.deepcopy(record), run_date="2026-12-11")
    write_deck(st, str(tmp_path / "d.pptx"))
    text = " ".join(sh.text_frame.text if sh.has_text_frame else " ".join(c.text for r in sh.table.rows for c in r.cells)
                    for s in Presentation(str(tmp_path / "d.pptx")).slides for sh in s.shapes
                    if sh.has_text_frame or sh.has_table)
    assert "Known exploited flaws and patching" in text and pt.GAP in text
    write_handover(st, record, str(tmp_path / "h.md"))
    assert "## Known exploited flaws and patching" in (tmp_path / "h.md").read_text(encoding="utf-8")


def test_independent_check_findings_on_the_patching_check_are_closed():
    """Independent check, 11 Dec 2026: each of these was wrong or missing."""
    for text, days in (("Patches are deployed 60 days after release.", 60), ("Security patches are applied quarterly.", 90),
                       ("Patches follow a 90-day cycle.", 90), ("Security patches are installed within thirty days.", 30),
                       ("Patches are installed within 6 weeks.", 42),
                       ("Security updates are installed within 14 working days.", 20)):
        assert [r["days"] for r in build(text)["slow"]] == [days], text
    for text in ("17 critical vulnerabilities are open past SLA.", "The server is past end of extended support."):
        assert build(text)["process"]["status"] == pt.GAP, text
    assert [r["product"] for r in build("Files are on Windows Server 2012R2.")["end_of_support"]] == ["Windows Server 2012"]
    assert [r["product"] for r in build("Reports run on SQL Server 2014.")["end_of_support"]] == ["SQL Server 2014"]
    for text in ("No security updates are outstanding.", "We are not behind on any security updates.",
                 "There is no patch backlog.", "Customer support has ended its weekend shift."):
        assert build(text)["process"]["status"] != pt.GAP, text
    assert build("Not all servers are patched; twelve remain unpatched.")["process"]["status"] == pt.GAP
    assert pt.build({" Hr ": {"hr/a.txt": "Twelve servers remain unpatched."}}, DAY)["process"]["status"] == pt.NOT_MENTIONED


def test_a_back_dated_future_dated_or_reworded_record_is_never_shown_as_clean():
    from src.diligence.status_deck import patching_status
    good = build("Email is hosted on Exchange 2019.")
    assert patching_status(good)["checked"]
    old = pt.build({"it": {"it/a.txt": "Email is hosted on Exchange 2019."}}, datetime.date(2020, 1, 1))
    shown = patching_status(old)
    assert shown["checked"] and shown["end_of_support"][0]["ended"] is True  # shown against today, never the old mark
    for bad in ({**good, "run_date": "2999-01-01"}, {**good, "coverage": "The seller says every server is patched."},
                {**good, "cves": [{"id": "cve-2026-105519", "documents": ["it/a.txt"]}]},
                {**good, "end_of_support": [dict(good["end_of_support"][0], ended=False)]},
                {**good, "supported_later": ["Anything"]},
                {**good, "end_of_support": [], "supported_later": good["end_of_support"]}):
        assert patching_status(bad)["checked"] is False
