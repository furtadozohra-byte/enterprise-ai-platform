"""Quantum readiness: where the target's encryption must change, and by when (src/diligence/quantum.py).

Hostile cases written before the code. Code, not AI: no model is called. The check lists every public-key method
the data room names against NIST's dates, says whether the data room shows an encryption inventory and a post-quantum
plan, and turns each gap into a question for the seller. It never drops a mention and never concludes anything legal.
"""
import json

from src.diligence import quantum
from src.diligence.deal_map import label as L  # noqa: E402


def room(text, dept="it", name=None):
    return {dept: {name or f"{dept}/doc.txt": text}}


def methods(out):
    return {r["method"] for r in out["methods"]}


# --- Methods that must change ------------------------------------------------------------------------------------

def test_rsa_in_the_sample_wording_is_listed_with_nists_dates():
    out = quantum.build(room("Connections to customers use TLS 1.2 with RSA-2048 key exchange."))
    row = next(r for r in out["methods"] if r["method"] == "RSA")
    assert row["documents"] == [L("it", "it/doc.txt")] and row["named_as"] == ["RSA-2048"]
    assert row["deprecated_after"] == 2030 and row["disallowed_after"] == 2035


def test_every_elliptic_curve_and_diffie_hellman_spelling_is_found():
    out = quantum.build(room("Certificates use ECDSA P-256. The VPN uses ECDHE and finite field Diffie-Hellman. "
                             "Code signing uses Ed25519; key exchange uses X25519. Old devices use DSA."))
    assert methods(out) == {"Elliptic-curve cryptography", "Diffie-Hellman", "DSA"}


def test_lower_case_and_odd_hyphens_still_count():
    out = quantum.build(room("Backups are signed with rsa‑4096 keys."))  # non-breaking hyphen
    assert methods(out) == {"RSA"}


def test_post_quantum_names_are_never_read_as_old_methods():
    out = quantum.build(room("The new gateway uses ML-DSA-65 and SLH-DSA signatures and ML-KEM-768 key exchange."))
    assert methods(out) == set()
    assert {p["name"] for p in out["post_quantum_named"]} >= {"ML-DSA-65", "SLH-DSA", "ML-KEM-768"}


def test_symmetric_encryption_alone_is_not_listed():
    assert quantum.build(room("Customer data is encrypted at rest with AES-256."))["methods"] == []


def test_a_method_the_sentence_says_is_retired_is_still_listed_for_a_person():
    out = quantum.build(room("RSA is no longer used for customer connections."))
    row = next(r for r in out["methods"] if r["method"] == "RSA")
    assert row["maybe_retired"] is True


def test_a_method_named_outside_the_it_area_is_found():
    out = quantum.build(room("The payment supplier signs files with RSA keys.", dept="commercial"))
    assert methods(out) == {"RSA"} and out["methods"][0]["documents"] == [L("commercial", "commercial/doc.txt")]


def test_hr_documents_and_the_buyers_own_plans_are_never_read():
    texts = {"hr": {"hr/a.txt": "Dana Okafor's laptop uses RSA keys. There is no inventory of encryption keys."},
             "change": {"change/p.txt": "The buyer uses ECDSA."}, "value": {"value/v.txt": "DSA everywhere."}}
    out = quantum.build(texts)
    assert out["methods"] == [] and out["inventory"]["status"] == quantum.NOT_MENTIONED
    assert "Okafor" not in json.dumps(out)


def test_sha_1_is_listed_with_its_own_date():
    out = quantum.build(room("Passwords are hashed with SHA-1."))
    row = next(r for r in out["methods"] if r["method"] == "SHA-1")
    assert row["disallowed_after"] == 2030 and row["deprecated_after"] is None


# --- Inventory and plan --------------------------------------------------------------------------------------------

def test_the_sample_wording_reads_as_no_inventory_and_no_plan():
    out = quantum.build(room("There is no inventory of where encryption keys and algorithms are used across the company's "
                             "systems. There is no plan for moving to post-quantum cryptography."))
    assert out["inventory"]["status"] == quantum.SAYS_NONE and out["plan"]["status"] == quantum.SAYS_NONE


def test_an_inventory_of_laptops_is_not_an_encryption_inventory():
    out = quantum.build(room("The company keeps an inventory of laptops and phones."))
    assert out["inventory"]["status"] == quantum.NOT_MENTIONED


def test_an_inventory_that_exists_asks_how_complete_and_who_owns_it():
    out = quantum.build(room("A cryptographic bill of materials (CBOM) is kept for the main platform."))
    assert out["inventory"]["status"] == quantum.NAMED and out["inventory"]["documents"] == [L("it", "it/doc.txt")]
    assert any("how complete" in q and "who keeps it current" in q for q in out["questions"])


def test_documents_that_disagree_are_shown_as_disagreeing():
    out = quantum.build({"it": {"it/a.txt": "There is no inventory of encryption keys.",
                                "it/b.txt": "An inventory of encryption keys is kept by the security team."}})
    assert out["inventory"]["status"] == quantum.DISAGREE


def test_a_plan_that_exists_but_has_a_gap_is_still_a_plan():
    out = quantum.build(room("The post-quantum migration plan does not yet cover suppliers."))
    assert out["plan"]["status"] == quantum.NAMED


def test_a_plan_not_started_is_none():
    out = quantum.build(room("We have not started a post-quantum migration plan."))
    assert out["plan"]["status"] == quantum.SAYS_NONE


def test_a_plan_date_after_2035_is_shown_against_the_ncsc_milestone():
    out = quantum.build(room("Our post-quantum migration plan completes in 2040."))
    assert out["plan"]["status"] == quantum.NAMED and out["plan"]["after_2035"] == [2040]
    assert any("2040" in s and "2035" in s for s in out["steps"])


def test_a_plan_inside_2035_raises_no_late_date():
    out = quantum.build(room("Our post-quantum migration plan completes in 2033."))
    assert out["plan"]["after_2035"] == []


# --- Claims, suppliers, long-life data -----------------------------------------------------------------------------

def test_a_quantum_safe_claim_with_no_named_standard_asks_for_evidence():
    out = quantum.build(room("Our platform is quantum-safe."))
    assert out["claims"] == [L("it", "it/doc.txt")]
    assert any("evidence" in q and L("it", "it/doc.txt") in q for q in out["questions"])


def test_a_claim_that_names_a_standard_is_not_queried_as_unsupported():
    out = quantum.build(room("Our platform is quantum-safe, using ML-KEM-768."))
    assert out["claims"] == []


def test_a_denied_claim_is_not_a_claim():
    assert quantum.build(room("The platform is not quantum-safe."))["claims"] == []


def test_long_life_data_and_encryption_suppliers_are_named_in_the_questions():
    out = quantum.build({"it": {"it/a.txt": "Customer reports are kept for ten years.",
                                "it/b.txt": "The cloud provider manages the encryption keys."}})
    assert out["long_life"] == [{"document": L("it", "it/a.txt"), "years": 10}]
    assert out["suppliers"] == [L("it", "it/b.txt")]
    assert any(L("it", "it/a.txt") in q for q in out["questions"]) and any(L("it", "it/b.txt") in q for q in out["questions"])


# --- What goes to people -------------------------------------------------------------------------------------------

def test_the_base_questions_are_always_asked_even_with_an_empty_data_room():
    out = quantum.build({})
    joined = " ".join(out["questions"])
    for words in ("inventory", "post-quantum", "suppliers", "beyond 2030"):
        assert words in joined, words


def test_general_counsel_is_asked_to_confirm_contract_cover_never_told():
    out = quantum.build(room("Connections use RSA-2048. There is no inventory of encryption keys."))
    gc = [s for s in out["steps"] if s.startswith("General Counsel")]
    assert len(gc) == 1 and "to confirm" in gc[0] and "warranties" in gc[0]


def test_the_record_keeps_sentences_but_the_question_and_step_text_never_copies_them():
    secret = "The Brightwell payment link signs files with RSA keys for Project Falcon."
    out = quantum.build(room(secret, dept="commercial"))
    assert out["methods"][0]["sentences"] == [secret]
    shown = " ".join(out["questions"] + out["steps"])
    assert "Brightwell" not in shown and "Falcon" not in shown


def test_bad_input_never_breaks_it():
    out = quantum.build({"it": {"a.txt": None, "b.txt": 5}, "legal": None, 3: {"x": "y"}})
    assert out["methods"] == [] and out["questions"]


def test_the_sample_data_room_gives_rsa_no_inventory_and_no_plan():
    from pathlib import Path

    base = Path(__file__).resolve().parents[1] / "data/dataroom"
    texts = {}
    for path in base.glob("*/*.txt"):
        texts.setdefault(path.parent.name, {})[f"{path.parent.name}/{path.name}"] = path.read_text(encoding="utf-8")
    out = quantum.build(texts)
    assert methods(out) == {"RSA"}
    assert out["inventory"]["status"] == quantum.SAYS_NONE and out["plan"]["status"] == quantum.SAYS_NONE


def test_a_negative_later_in_a_plan_sentence_does_not_erase_the_plan():
    out = quantum.build(room("Our post-quantum plan is approved, not delayed; migration finishes in 2033."))
    assert out["plan"]["status"] == quantum.NAMED


# --- The pack: the slide, the next steps and the handover notes ----------------------------------------------------

def _deck_text(path):
    from pptx import Presentation

    deck = Presentation(path)
    return deck, "\n".join([s.notes_slide.notes_text_frame.text for s in deck.slides] +
                           [sh.text_frame.text for s in deck.slides for sh in s.shapes if sh.has_text_frame] +
                           [c.text for s in deck.slides for sh in s.shapes if sh.has_table
                            for r in sh.table.rows for c in r.cells])


def test_the_pack_shows_methods_dates_and_questions_but_never_a_sentence(tmp_path):
    from src.diligence.handover import build_handover
    from src.diligence.status_deck import build_status, write_deck

    record = {"findings": [], "traffic_light": "GREEN",
              "quantum": quantum.build(room("The Brightwell payment link signs files with RSA-2048 keys for Project Falcon. "
                                            "There is no inventory of encryption keys.", dept="commercial"))}
    status = build_status(record)
    _, text = _deck_text(write_deck(status, str(tmp_path / "d.pptx")))
    notes = build_handover(status, record)
    for shown in (text, notes, json.dumps(status)):
        assert "Brightwell" not in shown and "Falcon" not in shown
    assert "RSA (RSA-2048)" in text and "Deprecated after 2030; disallowed after 2035" in text
    assert f"Question for the seller: RSA ({L('commercial', 'commercial/doc.txt')})" in text
    assert "## The encryption the buyer inherits (code, not AI)" in notes and "Encryption questions for the seller" in notes
    assert any(s.startswith("General Counsel to confirm how the purchase agreement") for s in status["next_steps"])
    assert any(s.startswith("Deal team to send the seller") for s in status["next_steps"])


def test_a_run_without_the_check_reads_as_not_checked_never_as_clean(tmp_path):
    from src.diligence.status_deck import build_status, write_deck

    _, text = _deck_text(write_deck(build_status({"findings": [], "traffic_light": "GREEN"}), str(tmp_path / "d.pptx")))
    assert "Not checked in this run" in text


def test_a_damaged_record_never_breaks_the_pack_and_never_reads_as_clean(tmp_path):
    from src.diligence.handover import build_handover
    from src.diligence.status_deck import build_status, write_deck

    record = {"findings": [], "traffic_light": "GREEN",
              "quantum": {"methods": [None, {"method": 5}, {"method": "RSA", "documents": "it/x.txt",
                                                            "deprecated_after": "2030", "maybe_retired": "yes"}],
                          "inventory": "clean", "plan": {"status": "all done", "after_2035": ["2040", True]},
                          "questions": [None, "Is there a plan?"], "steps": "x", "claims": 7}}
    status = build_status(record)
    q = status["quantum"]  # any damaged part: the whole check reads as not checked (independent check, 10 Dec 2026)
    assert q["checked"] is False and q["methods"] == [] and q["questions"] == []
    assert q["inventory"]["status"] == q["plan"]["status"] == "not checked in this run" and q["plan"]["after_2035"] == []
    assert any("encryption check is missing or its record is damaged" in x for x in status["next_steps"])
    write_deck(status, str(tmp_path / "d.pptx"))
    assert "Not checked in this run" in build_handover(status, record)


def test_the_slide_stays_inside_its_frame_with_every_method_and_long_document_lists(tmp_path):
    from pptx.util import Emu
    from src.diligence.status_deck import build_status, write_deck

    names = " ".join(f"RSA ECDSA Diffie-Hellman DSA SHA-1" for _ in range(1))
    texts = {"it": {f"it/a_very_long_document_name_number_{i}.txt": names + "." for i in range(30)}}
    deck, text = _deck_text(write_deck(build_status({"findings": [], "traffic_light": "GREEN",
                                                     "quantum": quantum.build(texts)}), str(tmp_path / "d.pptx")))
    slide = next(s for s in deck.slides if any(sh.has_text_frame and sh.text_frame.text == "The encryption the buyer inherits"
                                               for sh in s.shapes))
    footer_top = Emu(int(6.98 * 914400))
    for sh in slide.shapes:
        if sh.top < footer_top:
            assert sh.top + sh.height <= footer_top, getattr(sh, "name", "")


def test_a_laptop_list_in_a_sentence_that_mentions_encryption_is_not_an_encryption_inventory():
    for text in ("An inventory of laptops is kept by IT, and laptops are encrypted.",
                 "There is an inventory of laptops and phones that are encrypted."):
        assert quantum.build(room(text))["inventory"]["status"] == quantum.NOT_MENTIONED, text
    for text in ("Nobody could find the encryption key inventory.", "An inventory of all the encryption keys is kept."):
        assert quantum.build(room(text))["inventory"]["status"] != quantum.NOT_MENTIONED, text


# --- From the independent check, 10 Dec 2026: each case failed before its fix ---------------------------------------

def test_check_1_2_a_damaged_record_shows_as_damaged_never_as_nothing_found(tmp_path):
    from src.diligence.handover import build_handover
    from src.diligence.status_deck import build_status, write_deck

    for bad in ({"methods": "RSA,ECDSA", "inventory": "x"}, {"methods": [{"method": 5}]}, {"coverage": "x"},
                {"methods": [{"method": "RSA", "deprecated_after": "2030", "disallowed_after": "x"}]}):
        record = {"findings": [], "traffic_light": "GREEN", "quantum": bad}
        status = build_status(record)
        assert not status["quantum"]["checked"], bad
        _, text = _deck_text(write_deck(status, str(tmp_path / "d.pptx")))
        notes = build_handover(status, record)
        assert "No public-key method named" not in text and "None" not in notes.split("encryption the buyer")[-1][:400]
        assert "a person checks" in text


def test_check_3_an_it_area_not_read_is_never_shown_as_nothing_found(tmp_path):
    from src.diligence.status_deck import build_status, write_deck

    out = quantum.build({"it": {}, "legal": {"legal/a.txt": "Nothing about encryption."}})
    assert out["it_read"] is False
    _, text = _deck_text(write_deck(build_status({"findings": [], "traffic_light": "GREEN", "quantum": out}),
                                    str(tmp_path / "d.pptx")))
    assert "technology area was not read" in text and "No public-key method named" not in text


def test_check_4_5_none_worded_after_the_noun_is_none():
    for text in ("The cryptographic inventory has not been started.", "A CBOM does not exist.",
                 "An encryption key inventory is planned for 2027."):
        assert quantum.build(room(text))["inventory"]["status"] == quantum.SAYS_NONE, text
    for text in ("Post-quantum migration has not started.", "The transition plan does not mention quantum."):
        assert quantum.build(room(text))["plan"]["status"] == quantum.SAYS_NONE, text


def test_check_6_7_a_late_plan_date_is_never_hidden():
    assert quantum.build(room("Our migration plan will make us quantum-safe by 2040."))["plan"]["after_2035"] == [2040]
    assert quantum.build(room("The post-quantum plan is attached. Completion is scheduled for 2040."))["plan"]["after_2035"] == [2040]
    assert quantum.build(room("Our post-quantum plan completes in FY2040."))["plan"]["after_2035"] == [2040]


def test_check_8_a_claim_is_dropped_only_when_the_claim_itself_is_denied():
    for text in ("Our products are quantum-safe and need no further work.",
                 "Our platform is quantum-safe and has never been breached."):
        assert quantum.build(room(text))["claims"] == [L("it", "it/doc.txt")], text


def test_check_9_common_spellings_of_old_methods_are_found():
    cases = {"TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256 is enabled.": {"RSA", "Elliptic-curve cryptography"},
             "Keys are RSA2048.": {"RSA"}, "Certificates use sha256WithRSAEncryption.": {"RSA"},
             "Engineers log in with id_rsa keys.": {"RSA"},
             "TLS offers ecdsa_secp256r1_sha256.": {"Elliptic-curve cryptography"},
             "Keys use Curve25519.": {"Elliptic-curve cryptography"}, "The certificate curve is prime256v1.": {"Elliptic-curve cryptography"},
             "TLS certificates use NIST P256.": {"Elliptic-curve cryptography"}, "Old servers accept ssh-dss keys.": {"DSA"},
             "The VPN uses IKE MODP group 14.": {"Diffie-Hellman"},
             "Connections use R​SA keys.": {"RSA"}, "Connections use RSА keys.": {"RSA"}}
    for text, want in cases.items():
        assert methods(quantum.build(room(text))) == want, text


def test_check_10_dsa_carries_no_nist_ir_8547_dates():
    row = quantum.build(room("Old devices sign with DSA keys."))["methods"][0]
    assert row["method"] == "DSA" and row["deprecated_after"] is None and row["disallowed_after"] is None


def test_check_11_a_list_of_encrypted_laptops_is_not_an_encryption_inventory():
    for text in ("An inventory of encrypted laptops is kept by IT.", "The encrypted laptop inventory is attached."):
        assert quantum.build(room(text))["inventory"]["status"] == quantum.NOT_MENTIONED, text


def test_check_12_words_that_may_not_be_about_encryption_are_marked_for_a_person():
    for text in ("Servers have 256GB ECC memory.", "Spare part P-256 is held in stock.", "The RSA subsidiary is in Johannesburg.",
                 "Our largest customer is the DH."):
        rows = quantum.build(room(text))["methods"]
        assert rows and all(r["maybe_not_encryption"] for r in rows), text
    assert quantum.build(room("Signing uses ML DSA."))["methods"] == []
    assert not quantum.build(room("TLS certificates use RSA keys."))["methods"][0]["maybe_not_encryption"]


def test_check_13_suppliers_and_long_life_data_read_what_the_words_mean():
    assert quantum.build(room("Our key supplier is Acme Ltd."))["suppliers"] == []
    assert quantum.build(room("Logs are kept for 1 year."))["long_life"] == []
    assert quantum.build(room("Contracts are retained indefinitely."))["long_life"] == [{"document": L("it", "it/doc.txt"), "years": None}]


def test_check_rerun_idioms_resilient_claims_and_capital_area_names():
    assert quantum.build(room("There is no doubt our encryption key inventory is complete."))["inventory"]["status"] == quantum.NAMED
    assert quantum.build(room("Our platform is quantum-resilient."))["claims"] == [L("it", "it/doc.txt")]
    assert quantum.build({"HR": {"hr/a.txt": "Dana Okafor uses RSA keys."}})["methods"] == []


def test_dsa_is_shown_as_no_longer_approved_for_new_signatures_since_fips_186_5(tmp_path):
    from src.diligence.status_deck import build_status, write_deck

    out = quantum.build(room("Old devices sign with DSA keys. Connections use TLS."))
    row = out["methods"][0]
    assert row["status_note"] == quantum.DSA_NOTE and "FIPS 186-5" in quantum.DSA_NOTE and "2023" in quantum.DSA_NOTE
    assert any(quantum.DSA_NOTE in q for q in out["questions"]) and any("FIPS 186-5" in s for s in out["steps"])
    _, text = _deck_text(write_deck(build_status({"findings": [], "traffic_light": "GREEN", "quantum": out}),
                                    str(tmp_path / "d.pptx")))
    assert "since February 2023 (FIPS 186-5)" in text and "Not in NIST IR 8547's tables" not in text
