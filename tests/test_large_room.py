"""A large, messy fictional data room (10 Dec 2026): hundreds of files in a seller's numbered folder tree, taken in.

Real data rooms hold hundreds of files in numbered folders and sub-folders, with a master index listing folder
numbers, file names, descriptions and upload dates (Intralinks). The sample room has twenty. These tests build a
fictional room of 600 files at test time (src/diligence/large_room.py: seeded, so the same every run; nothing is
committed) and take it in (src/diligence/intake.py): every file is placed in a clean-team area or named for a
person, never skipped in silence. Code, not AI: no model is called. Written before the code.
"""
import time

import pytest

from src.diligence import intake, large_room, quantum
from src.diligence.dataroom import AREAS, list_documents, read_document


@pytest.fixture(scope="module")
def room(tmp_path_factory):
    base = tmp_path_factory.mktemp("large")
    seller, staged = base / "seller", base / "staged"
    truth = large_room.generate(seller, files=600, seed=7)
    started = time.monotonic()
    report = intake.stage(seller, staged)
    return {"seller": seller, "staged": staged, "truth": truth, "report": report,
            "seconds": time.monotonic() - started}


def entry(report, source):
    return next(e for e in report["files"] if e["source"] == source)


def test_the_room_is_large_messy_and_the_same_every_run(tmp_path, room):
    truth = room["truth"]
    assert truth["files"] >= 600 and len(truth["formats"]) >= 7
    again = large_room.generate(tmp_path / "again", files=600, seed=7)
    assert again["needles"] == truth["needles"] and again["files"] == truth["files"]


def test_every_file_is_placed_or_named_for_a_person_never_skipped(room):
    report, truth = room["report"], room["truth"]
    assert len(report["files"]) == truth["files"]
    copies = {d["source"] for d in report["duplicates"]}
    for e in report["files"]:
        assert e["area"] in AREAS or e["source"] in report["unplaced"] or e["source"] in copies, e
    staged = sum(len(list_documents(a, room["staged"])) for a in AREAS)
    assert staged == sum(1 for e in report["files"] if e["staged_as"])
    assert staged + len(report["unplaced"]) + len(report["duplicates"]) == truth["files"]


def test_folders_map_to_clean_team_areas(room):
    report, n = room["report"], room["truth"]["needles"]
    assert entry(report, n["change_of_control"])["area"] == "commercial"
    assert entry(report, n["encryption"])["area"] == "it"
    assert entry(report, n["deep"])["area"] == "legal"


def test_employee_data_filed_elsewhere_goes_to_the_hr_clean_team(room):
    report, n = room["report"], room["truth"]["needles"]
    e = entry(report, n["payroll_misfiled"])
    assert e["area"] == "hr" and n["payroll_misfiled"] in report["moved_to_hr"]
    assert any("HR clean team" in f for f in e["flags"])


def test_a_file_in_a_folder_with_no_area_is_placed_by_what_it_reads_as_or_named(room):
    report, n = room["report"], room["truth"]["needles"]
    e = entry(report, n["unfoldered_tax"])
    assert e["area"] == "tax" and n["unfoldered_tax"] in report["placed_by_reading"]
    assert n["unclear"] in report["unplaced"] and entry(report, n["unclear"])["staged_as"] is None


def test_a_file_that_reads_as_another_area_is_flagged_for_a_person(room):
    report, n = room["report"], room["truth"]["needles"]
    e = entry(report, n["misfiled_legal"])
    assert e["area"] == "finance" and n["misfiled_legal"] in report["misfiled"]
    assert any("a person checks where it belongs" in f for f in e["flags"])


def test_duplicates_are_taken_in_once_and_named(room):
    report, n = room["report"], room["truth"]["needles"]
    first, copy = n["duplicate"]
    assert entry(report, copy)["staged_as"] is None
    assert {"source": copy, "same_as": first} in report["duplicates"]


def test_the_master_index_is_checked_both_ways(room):
    index, n = room["report"]["index"], room["truth"]["needles"]
    assert index["found"] is True
    assert n["listed_not_present"] in index["listed_missing"]
    assert n["present_not_listed"] in index["present_unlisted"]


def test_files_the_reader_cannot_open_are_named(room):
    report, n = room["report"], room["truth"]["needles"]
    assert n["unsupported"] in report["unreadable"]


def test_hidden_text_planted_deep_in_the_room_never_reaches_an_agent(room):
    report, n, staged = room["report"], room["truth"]["needles"], room["staged"]
    e = entry(report, n["hidden"])
    details = {}
    text = read_document(e["area"], f"{e['area']}/{e['staged_as']}", staged, details=details)
    assert large_room.HIDDEN not in text and details["hidden"]
    assert n["hidden"] in report["hidden"]


def test_the_encryption_check_finds_its_needle_among_hundreds_of_files(room):
    staged = room["staged"]
    texts = {a: {d: read_document(a, d, staged) for d in list_documents(a, staged)} for a in AREAS}
    out = quantum.build(texts)
    assert {r["method"] for r in out["methods"]} == {"RSA"} and out["inventory"]["status"] == quantum.SAYS_NONE


def test_hr_personal_data_never_appears_in_the_intake_report_outside_hr(room):
    report = room["report"]
    shown = str({k: v for k, v in report.items() if k != "files"})
    for name in large_room.EMPLOYEES:
        assert name not in shown


def test_intake_never_writes_into_an_existing_room_and_never_changes_the_sellers_files(tmp_path, room):
    (tmp_path / "out" / "legal").mkdir(parents=True)
    (tmp_path / "out" / "legal" / "x.txt").write_text("already here")
    with pytest.raises(FileExistsError):
        intake.stage(room["seller"], tmp_path / "out")
    assert large_room.fingerprint(room["seller"]) == room["truth"]["fingerprint"]


def test_it_takes_in_600_files_in_reasonable_time(room):
    assert room["seconds"] < 240, room["seconds"]


def test_a_link_and_hidden_system_files_are_named_not_followed(tmp_path):
    seller = tmp_path / "seller"
    (seller / "01 Corporate").mkdir(parents=True)
    (seller / "01 Corporate" / "articles.txt").write_text("Articles of association (fictional).")
    (seller / ".DS_Store").write_bytes(b"\x00")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("not part of the room")
    (seller / "02 Linked").symlink_to(outside, target_is_directory=True)
    report = intake.plan(seller)
    assert "02 Linked" in report["links"] and all("secret" not in e["source"] for e in report["files"])
    assert ".DS_Store" in report["skipped"]


def test_the_intake_picture_shows_the_counts_the_tests_produce(room):
    import re
    from pathlib import Path

    html = (Path(__file__).resolve().parents[1] / "docs/source/intake.html").read_text(encoding="utf-8")
    names = {"Legal": "legal", "Finance": "finance", "Commercial": "commercial", "Compliance and privacy": "compliance",
             "Technology": "it", "Tax": "tax", "HR": "hr"}
    shown = {names[a]: int(n) for a, n in re.findall(r'<div class="area"><span>([^<]+)</span><b>(\d+)</b>', html)}
    assert shown == room["report"]["by_area"]
    taken = sum(1 for e in room["report"]["files"] if e["staged_as"])
    assert f"{taken} of the {room['truth']['files']} files taken in" in html
