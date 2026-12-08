"""SOURCES.md (8 Dec 2026): every outside source the README links to is in the register, with phrases for the
weekly check or a note that it is a PDF checked by hand, and the register lists nothing the README no longer uses."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "security"))
from check_sources import register  # noqa: E402

NOT_SOURCES = ("https://github.com/furtadozohra-byte", "https://linkedin.com/in/zohrafurtado", "https://img.shields.io/")


def _readme_links() -> set:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    links = {u.rstrip(".,;") for u in re.findall(r"\]\((https?://[^)\s]+)\)", text)}
    return {u for u in links if not u.startswith(NOT_SOURCES)}


def test_every_readme_source_is_in_the_register_and_nothing_else():
    rows = register((ROOT / "SOURCES.md").read_text(encoding="utf-8"))
    listed = {r["url"] for r in rows}
    assert len(rows) == len(listed), "a source is listed twice"
    assert _readme_links() - listed == set(), "linked from the README but not in SOURCES.md"
    assert listed - _readme_links() == set(), "in SOURCES.md but no longer linked from the README"
    for r in rows:
        assert r["url"].startswith("https://"), r["url"]
        assert r["phrases"] or r["pdf"], f"{r['url']}: no phrase for the weekly check"
        assert not (r["phrases"] and r["pdf"]), f"{r['url']}: a PDF is checked by hand, not by phrase"


def test_the_source_check_passes_its_own_self_test():
    out = subprocess.run([sys.executable, str(ROOT / "security" / "check_sources.py"), "--self-test"],
                         capture_output=True, text=True, check=False)
    assert out.returncode == 0 and "passed" in out.stdout, out.stdout + out.stderr
