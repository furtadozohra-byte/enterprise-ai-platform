"""Zee's question, 8 Dec 2026: a seller who files a document under a folder name the platform does not know (such as
"product") must not have it skipped in silence. Nor a file in a sub-folder of an area, or at the top of the room."""
from pathlib import Path

from src.diligence.dataroom import unread_items

ROOT = Path(__file__).resolve().parent.parent


def test_every_file_no_agent_reads_is_named(tmp_path):
    for rel in ("legal/contract.txt", "finance/contract.txt", "commercial/contract.txt", "product/roadmap.txt",
                "product/specs/api.txt", "legal/old/contract_2019.txt", "readme_from_seller.txt", "legal/.DS_Store"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("Fictional.", encoding="utf-8")
    (tmp_path / "README.md").write_text("The data room's own notes.", encoding="utf-8")
    found = unread_items(tmp_path)
    assert sorted(found) == ["legal/old/contract_2019.txt", "product/roadmap.txt", "product/specs/api.txt",
                             "readme_from_seller.txt"]


def test_the_sample_data_room_has_nothing_unread():
    assert unread_items(ROOT / "data" / "dataroom") == []


def test_the_workflow_flags_what_no_agent_reads():
    text = (ROOT / "src" / "workflows" / "ma_workflow_mcp.py").read_text(encoding="utf-8")
    assert "unread_flags(unread_items())" in text and "no agent reads it" in text


def test_hidden_folders_and_linked_folders_are_named_and_a_big_room_is_capped(tmp_path):
    """Independent check, 8 Dec 2026: files in hidden folders and folders linked from elsewhere were skipped in
    silence, and a room of thousands of unread files would have made thousands of flags."""
    import os
    for rel in (".archive/sale.pdf", "legal/.old/x.txt", "legal/.DS_Store"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("Fictional.", encoding="utf-8")
    elsewhere = tmp_path.parent / (tmp_path.name + "_elsewhere")
    elsewhere.mkdir()
    (elsewhere / "plan.txt").write_text("Fictional.", encoding="utf-8")
    os.symlink(elsewhere, tmp_path / "product")
    found = unread_items(tmp_path)
    assert ".archive/sale.pdf" in found and "legal/.old/x.txt" in found and "legal/.DS_Store" not in found
    assert any(f.startswith("product") and "link to a folder" in f for f in found)
    from src.workflows.ma_workflow_mcp import unread_flags
    many = [f"product/file_{i}.txt" for i in range(500)]
    flags = unread_flags(many)
    assert len(flags) == 21 and "480 more" in flags[-1]
