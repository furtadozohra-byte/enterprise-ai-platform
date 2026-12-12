"""Build E1 (from 11 Dec 2026): wider compliance layers. First, the patching and encryption checks name each document
by its area and a short reference, as the deal map and the deal-stopping checks do, never by the seller's own file or
folder name, which can say anything; and they never read an HR folder filed under another area."""
import datetime
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["PLATFORM_NO_DOTENV"] = "1"

from src.diligence import deal_map as dm  # noqa: E402
from src.diligence import patching, quantum  # noqa: E402

DAY = datetime.date(2026, 12, 11)
NAME = "it/Project Falcon - board only/Kestrel secret plan.docx"
TEXT = ("The servers run Windows Server 2012, which is out of support. Security patches are applied within 90 days. "
        "Patching of the payment servers is overdue. CVE-2024-3400 was found on the firewall. Customer records are "
        "encrypted with RSA-2048 keys.")


def test_patching_and_encryption_never_carry_a_seller_file_or_folder_name():
    for out in (patching.build({"it": {NAME: TEXT}}, DAY), quantum.build({"it": {NAME: TEXT}})):
        text = str(out)
        for word in ("Falcon", "board only", "Kestrel", ".docx"):
            assert word not in text, word
        assert dm.label("it", NAME) in text  # still listed, by area and reference


def test_patching_and_encryption_never_read_an_hr_folder_filed_under_another_area():
    hr = {"it": {"it/People/payroll systems.txt": TEXT}}
    p, q = patching.build(hr, DAY), quantum.build(hr)
    assert p["cves"] == [] and p["end_of_support"] == [] and p["process"]["documents"] == []
    assert q["methods"] == [] and q["coverage"].startswith("Read 0 document(s)")


def test_a_record_built_on_an_older_rule_book_is_called_out_of_date_not_damaged():
    from src.diligence import deal_layers as dl
    rec = dl.build(dm.load_parties(ROOT / "data" / "deal_parties_us.yaml")[0], today=DAY)
    assert dl.tampered(rec) == []
    old = dict(rec, books=dict(rec["books"], ai="1 Jan 2026"))
    out = dl.tampered(old)
    assert len(out) == 1 and "rebuild it" in out[0] and "damage" not in out[0]


def test_a_folder_named_differently_still_counts_its_area_as_read():
    p = patching.build({"I.T.": {"I.T./servers.txt": TEXT}}, DAY)
    q = quantum.build({"I.T.": {"I.T./servers.txt": TEXT}})
    assert "no technology document was read" not in str(p).lower()
    assert "no technology document was read" not in str(q).lower()
