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


# --- From the independent check, 10 Dec 2026: each case failed before its fix ---------------------------------------

PAY = "Jane Doe, National Insurance number AB 12 34 56 C, salary £52,000, date of birth 01/02/1980."


def _room(tmp_path, files):
    root = tmp_path / "seller"
    for rel, data in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return root


def _entry(report, source):
    return next(e for e in report["files"] if e["source"] == source)


def test_check_3_employee_data_in_a_file_the_reader_cannot_open_goes_to_hr(tmp_path):
    root = _room(tmp_path, {"02 Finance/payroll_march.xls": b"\xd0\xcf\x11\xe0" + PAY.encode("utf-8")})
    assert _entry(intake.plan(root), "02 Finance/payroll_march.xls")["area"] == "hr"


def test_check_4_employee_data_in_hidden_word_text_goes_to_hr(tmp_path):
    from src.diligence.sample_files import make_docx

    root = _room(tmp_path, {"02 Finance/budget.docx": make_docx([[{"text": "Budget 2026 approved by the board."}],
                                                                  [{"text": PAY, "vanish": True}]])})
    assert _entry(intake.plan(root), "02 Finance/budget.docx")["area"] == "hr"


def test_check_5_personal_data_in_a_file_name_goes_to_hr_and_is_masked_in_the_report(tmp_path):
    root = _room(tmp_path, {"02 Finance/Jane_Doe_NI_AB123456C_salary.txt": "Notes."})
    report = intake.plan(root)
    assert "AB123456C" not in str(report) and "AB123456C" not in "\n".join(intake.summary(report))
    assert [e["area"] for e in report["files"]] == ["hr"] and "AB123456C" not in report["files"][0]["staged_as"]


def test_check_6_an_index_linked_from_outside_the_room_is_never_read(tmp_path):
    root = _room(tmp_path, {"02 Finance/a.txt": "Management accounts: revenue, EBITDA, gross margin."})
    outside = tmp_path / "idx.csv"
    outside.write_text("Ref,Path\n1,OUTSIDE-ROW secret text\n")
    (root / "index.csv").symlink_to(outside)
    report = intake.plan(root)
    assert "secret" not in str(report) and report["index"]["found"] is False and "index.csv" in report["links"]


def test_check_7_8_index_text_never_reaches_the_report_and_a_file_name_index_matches_by_name(tmp_path):
    root = _room(tmp_path, {"02 Finance/accounts.txt": "Management accounts: revenue, EBITDA, gross margin.",
                            "index.csv": "Folder number,File name,Description,Upload date\n"
                                         "2,accounts.txt,Secret description,2026-01-01\n2,missing.pdf,Other secret,2026-01-02\n"})
    report = intake.plan(root)
    assert report["index"]["present_unlisted"] == [] and report["index"]["listed_missing"] == ["missing.pdf"]
    assert "secret" not in str(report).lower() and "2026-01-0" not in str(report)
    root2 = _room(tmp_path / "b", {"02 Finance/a.txt": "x", "index.csv": "Folder,Description\n2,Some secret words\n"})
    idx = intake.plan(root2)["index"]
    assert idx["readable"] is False and "secret" not in str(idx).lower()


def test_check_9_a_second_index_is_named_not_lost(tmp_path):
    root = _room(tmp_path, {"index.csv": "Ref,Path\n", "master_index.csv": "Ref,Path\n", "02 Finance/a.txt": "x"})
    assert "master_index.csv" in intake.plan(root)["second_indexes"]


def test_check_11_an_index_that_cannot_be_read_is_named_not_a_crash(tmp_path):
    root = _room(tmp_path, {"index.csv": 'Ref,Path\n1,"' + "x" * 200_000 + '"\n', "02 Finance/a.txt": "x"})
    assert intake.plan(root)["index"]["readable"] is False


def test_check_12_a_copy_of_a_file_not_taken_in_is_judged_on_its_own(tmp_path):
    text = "Management accounts: revenue, EBITDA, gross margin, cash flow, balance sheet."
    root = _room(tmp_path, {"00 Misc/a.txt": "Follow up next week.", "00 Misc/b.txt": text, "02 Finance/c.txt": text,
                            "03 Misc/d.txt": "Follow up next week."})
    report = intake.plan(root)
    assert _entry(report, "02 Finance/c.txt")["staged_as"] is None or _entry(report, "00 Misc/b.txt")["staged_as"]
    assert "03 Misc/d.txt" in report["unplaced"] and all(d["source"] != "03 Misc/d.txt" for d in report["duplicates"])


def test_check_15_a_file_swapped_for_a_link_after_planning_is_refused(tmp_path):
    root = _room(tmp_path, {"02 Finance/a.txt": "Management accounts: revenue, EBITDA."})
    report = intake.plan(root)
    (root / "02 Finance/a.txt").unlink()
    (tmp_path / "other.txt").write_text("outside")
    (root / "02 Finance/a.txt").symlink_to(tmp_path / "other.txt")
    with pytest.raises(ValueError):
        intake.stage(root, tmp_path / "out", report)


def test_check_16_17_the_output_folder_must_be_outside_the_room_and_a_folder(tmp_path):
    root = _room(tmp_path, {"02 Finance/a.txt": "x"})
    with pytest.raises(ValueError):
        intake.stage(root, root / "02 Finance" / "staging")
    (tmp_path / "afile").write_text("x")
    with pytest.raises(ValueError):
        intake.stage(root, tmp_path / "afile")
    assert not (root / "02 Finance" / "staging").exists()


def test_check_19_names_that_differ_only_in_case_never_overwrite_each_other(tmp_path):
    root = _room(tmp_path, {"02 Finance/A b.txt": "one", "02 Finance/a b.txt": "two"})
    names = [e["staged_as"].lower() for e in intake.plan(root)["files"]]
    assert len(set(names)) == 2


def test_check_21_a_special_file_is_named(tmp_path):
    import os

    root = _room(tmp_path, {"02 Finance/a.txt": "x"})
    os.mkfifo(root / "02 Finance" / "pipe.txt")
    assert "02 Finance/pipe.txt" in intake.plan(root)["skipped"]


def test_check_23_folder_names_map_to_the_area_a_person_would_expect():
    assert intake.folder_area(("Key accounts", "x.txt")) == "commercial"
    assert intake.folder_area(("Financial crime and anti-money laundering", "x.txt")) == "compliance"
    assert intake.folder_area(("Commercial property", "x.txt")) == "legal"
    assert intake.folder_area(("Legal and contracts", "x.txt")) == "legal"
    assert intake.folder_area(("Is it renewing", "x.txt")) is None
    assert intake.folder_area(("06 Technology and IT", "x.txt")) == "it"
