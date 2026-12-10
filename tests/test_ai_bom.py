"""The inherited AI estate as a CycloneDX 1.6 AI-BOM (10 Dec 2026): valid against the official schema, never an empty
bill for an estate that was not checked, HR systems held back, gaps written down, and the same run gives the same file."""
import copy
import json
import os
import sys
from pathlib import Path

import jsonschema
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["PLATFORM_NO_DOTENV"] = "1"

from src.diligence import ai_bom  # noqa: E402

SCHEMAS = ROOT / "tests" / "schemas" / "cyclonedx-1.6"
SAMPLE = json.loads((ROOT / "docs" / "sample" / "status_sample.json").read_text(encoding="utf-8"))


def _validator():
    docs = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in SCHEMAS.glob("*.schema.json")}
    registry = Registry().with_resources([(d["$id"], Resource.from_contents(d)) for d in docs.values()])
    return jsonschema.Draft7Validator(docs["bom-1.6.schema.json"], registry=registry)


def _bom(status=None):
    bom, reason = ai_bom.build(copy.deepcopy(SAMPLE if status is None else status))
    assert reason == "" and bom is not None
    return bom


def _systems(bom):
    return {c["name"]: c for c in bom["components"]}


def _props(comp, name):
    return [p["value"] for p in comp.get("properties") or [] if p["name"] == name]


def test_the_sample_bill_is_valid_cyclonedx_1_6():
    errors = sorted(_validator().iter_errors(_bom()), key=str)
    assert not errors, [e.message for e in errors[:5]]


def test_the_schema_check_itself_catches_a_broken_bill():
    bad = _bom()
    bad["components"][1]["type"] = "robot"
    assert list(_validator().iter_errors(bad))


def test_every_system_and_every_finding_on_the_slide_is_in_the_bill():
    bom = _bom()
    assert [c["name"] for c in bom["components"]] == [r["system"] for r in SAMPLE["ai_estate"]]
    for row, comp in zip(SAMPLE["ai_estate"], bom["components"]):
        assert _props(comp, "eap:finding") == row["findings"]
        assert _props(comp, "eap:law") == row["law"]


def test_an_estate_not_checked_or_damaged_gives_no_bill_never_an_empty_one():
    for broken in ({k: v for k, v in SAMPLE.items() if k != "ai_estate"},
                   dict(SAMPLE, ai_estate_coverage=""),
                   dict(SAMPLE, ai_estate="damaged"),
                   dict(SAMPLE, ai_estate=SAMPLE["ai_estate"] + [{"system": ""}]),
                   dict(SAMPLE, ai_estate=SAMPLE["ai_estate"] + ["not a row"]),
                   "not a status"):
        bom, reason = ai_bom.build(broken)
        assert bom is None and reason == ai_bom.NOT_CHECKED


def test_a_checked_estate_with_no_ai_gives_a_bill_with_no_systems_and_says_how_it_was_checked():
    bom = _bom(dict(SAMPLE, ai_estate=[], ai_estate_unnamed=[], ai_estate_unreviewed=[]))
    assert bom["components"] == []
    assert _props(bom["metadata"], "eap:coverage") == [SAMPLE["ai_estate_coverage"]]


def test_an_hr_system_stays_held_back():
    hr = _systems(_bom())["An AI system (held back: HR clean team)"]
    assert "components" not in hr and "supplier" not in hr and "licenses" not in hr
    assert _props(hr, "eap:held_back")
    text = ai_bom.to_json(_bom())
    for row in SAMPLE["ai_estate"]:  # the finding wording and plan sentences on the slide are not copied
        for line in row["evidence"] + row["integration"]:
            assert line not in text


def test_an_unknown_supplier_licence_or_model_is_written_as_a_gap_not_left_out():
    bom = _systems(_bom())
    chatbot = bom["support chatbot"]
    model = chatbot["components"][0]
    assert model["type"] == "machine-learning-model" and model["name"] == "third-party large language model"
    assert "supplier" not in model and set(_props(model, "eap:gap")) == {"supplier: not in the documents",
                                                                         "licence: not in the documents"}
    engine = bom["forecasting engine"]
    assert "components" not in engine
    assert "which model it runs on: not in the documents" in _props(engine, "eap:gap")
    assert "supplier: not in the documents" in _props(engine, "eap:gap")


def test_a_known_supplier_and_licence_are_carried_and_a_part_is_its_own_model():
    status = copy.deepcopy(SAMPLE)
    row = status["ai_estate"][1]
    row["origin"] = {"vendor": "Example Models Ltd (fictional)", "model": "Example-LM 4", "licence": "commercial licence"}
    row["parts"] = ["Example-LM 4", "speech-to-text model"]
    comp = _systems(_bom(status))["support chatbot"]
    first, second = comp["components"]
    assert first["name"] == "Example-LM 4" and first["supplier"] == {"name": "Example Models Ltd (fictional)"}
    assert first["licenses"] == [{"license": {"name": "commercial licence"}}] and "properties" not in first
    assert second["name"] == "speech-to-text model"
    assert not list(_validator().iter_errors(_bom(status)))


def test_ai_the_findings_did_not_tie_to_a_system_travels_with_the_bill():
    meta = _bom()["metadata"]
    assert _props(meta, "eap:ai_finding_without_a_system") == SAMPLE["ai_estate_unnamed"]
    assert len(_props(meta, "eap:document_with_unquoted_ai_sentences")) == len(SAMPLE["ai_estate_unreviewed"])
    assert _props(meta, "eap:note") == [ai_bom.NOTE]


def test_the_same_run_gives_the_same_file_and_a_change_gives_a_new_serial():
    assert ai_bom.to_json(_bom()) == ai_bom.to_json(_bom())
    changed = copy.deepcopy(SAMPLE)
    changed["ai_estate"][2]["findings"] = changed["ai_estate"][2]["findings"][:1]
    assert _bom(changed)["serialNumber"] != _bom()["serialNumber"]


def test_the_published_sample_bill_matches_the_sample_status():
    published = (ROOT / "docs" / "sample" / "ai_bom_sample.cdx.json").read_text(encoding="utf-8")
    assert published == ai_bom.to_json(_bom())


def test_a_live_run_writes_the_bill_or_says_why_not():
    demo = (ROOT / "src" / "diligence" / "demo.py").read_text(encoding="utf-8")
    assert "ai_bom.build(status)" in demo and "ai_bom.cdx.json" in demo
    workflow = (ROOT / ".github" / "workflows" / "diligence.yml").read_text(encoding="utf-8")
    for name in ("ai_bom.cdx.json", "qa_ledger.json", "request_list.csv"):  # every file the run writes is kept
        assert name in workflow, name


def test_a_hand_edited_or_damaged_record_gives_no_bill_never_a_crash():
    """Independent check, 10 Dec 2026: each of these crashed build() or wrote a wrong bill."""
    def row(**k):
        s = copy.deepcopy(SAMPLE)
        s["ai_estate"][1].update(k)
        return s
    for broken in (row(parts=[None]), row(parts=[1]), row(findings="HR-9 payroll"), row(findings=[1, 2]),
                   row(law="EU AI Act"), row(origin="vendor"), row(system="a\ud800"),
                   dict(SAMPLE, ai_estate_unnamed=5), dict(SAMPLE, ai_estate_unnamed="FINANCE-5"),
                   dict(SAMPLE, ai_estate_damaged=True)):
        bom, reason = ai_bom.build(broken)
        assert bom is None and reason == ai_bom.NOT_CHECKED


def test_the_placeholders_are_never_written_as_a_model_supplier_or_licence():
    status = copy.deepcopy(SAMPLE)
    status["ai_estate"][1]["parts"] = ["held back: HR clean team", "Not In The Documents"]
    status["ai_estate"][1]["origin"] = {"vendor": "NOT IN THE DOCUMENTS", "model": "third-party large language model",
                                        "licence": "not in the documents"}
    chatbot = _systems(_bom(status))["support chatbot"]
    assert [m["name"] for m in chatbot["components"]] == ["third-party large language model"]
    assert "supplier" not in chatbot["components"][0] and "licenses" not in chatbot["components"][0]
    status["ai_estate"][2]["origin"] = {"vendor": "x", "model": "y", "licence": "held back: HR clean team"}
    engine = _systems(_bom(status))["forecasting engine"]
    assert "components" not in engine and _props(engine, "eap:held_back")


def test_a_checked_estate_with_no_ai_says_so_in_the_bill_and_a_bad_date_is_left_out():
    bom = _bom(dict(SAMPLE, ai_estate=[], date="not-a-date"))
    assert _props(bom["metadata"], "eap:no_ai_system_named")
    assert "timestamp" not in bom["metadata"]
    bom = _bom(dict(SAMPLE, ai_estate_unreviewed=[{"document": "a.txt", "sentences": True}]))
    assert not _props(bom["metadata"], "eap:document_with_unquoted_ai_sentences")


def test_a_damaged_estate_in_the_run_record_is_marked_damaged_on_the_status():
    from src.diligence import status_deck
    from src.diligence.sample_deck import run_sample
    record = run_sample()
    assert status_deck.build_status(copy.deepcopy(record), run_date="2026-12-06")["ai_estate_damaged"] is False
    for damage in ("junk", [{"system": ""}], [None]):
        bad = copy.deepcopy(record)
        bad["ai_estate"]["systems"] = damage if isinstance(damage, str) else bad["ai_estate"]["systems"] + damage
        status = status_deck.build_status(bad, run_date="2026-12-06")
        assert status["ai_estate_damaged"] is True and ai_bom.build(status) == (None, ai_bom.NOT_CHECKED)
    demo = (ROOT / "src" / "diligence" / "demo.py").read_text(encoding="utf-8")
    assert demo.index("ai_bom.build(status)") < demo.index('save_status(status, "status.json")')
    assert 'os.remove("ai_bom.cdx.json")' in demo and 'status["ai_bom"]' in demo
