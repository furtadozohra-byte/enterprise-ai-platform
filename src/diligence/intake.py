"""Taking in a seller's data room (10 Dec 2026): every file placed in a clean-team area, or named for a person.

A seller's room is a tree of numbered folders and sub-folders, with a master index listing folder numbers, file
names, descriptions and upload dates (Intralinks). The platform's agents each read one flat clean-team area
(src/diligence/dataroom.py). This module bridges the two. Code, not AI, so the same room always gives the same answer.

For each file, in path order:
  - a copy of a file already taken in (same SHA-256) is named as a duplicate and not taken in again;
  - the folder decides the area, from the top folder down ("04 Commercial contracts" is commercial);
  - a file holding personal data about individual employees goes to the HR clean team, wherever it was filed, and
    is named (the deal-document ontology's marks: src/diligence/ontology.py);
  - a file in a folder with no clear area ("99 Other") is placed by what it reads as, when that points to one area,
    and named; otherwise it is not taken in, and named for a person to place;
  - a file that reads as another area's kind of document stays where the seller put it, and is named for a person
    to check where it belongs;
  - a file the reader cannot open, or one with hidden content, is still taken in (the reader withholds or cleans it
    for the agents) and is named.
The master index (index.csv at the top of the room, if there is one) is checked both ways: lines with no file, and
files with no line. Folders linked from elsewhere are named and never followed; hidden system files are named and
skipped. Nothing in the seller's room is changed: files are copied, and only into a new, empty folder.
"""
import csv
import hashlib
import re
import shutil
from pathlib import Path

from src.diligence.dataroom import AREAS
from src.diligence.file_reader import read_file
from src.diligence.ontology import classify, employee_data

INDEX_NAMES = ("index.csv", "master_index.csv", "data_room_index.csv")
# Folder words, checked in this order (so "Data protection" is compliance before "IT" can claim "data"): the
# areas are the platform's clean teams (dataroom.AREAS)
FOLDER_AREAS = (
    (re.compile(r"\bhr\b|human resources|employ|\bpeople\b|\bstaff\b|personnel|pension|payroll|remuneration", re.I), "hr"),
    (re.compile(r"\btax\b|\bvat\b|hmrc", re.I), "tax"),
    (re.compile(r"regulat|compliance|privacy|gdpr|data protection|anti-bribery|sanctions|licences? and permits", re.I),
     "compliance"),
    (re.compile(r"\bit\b|technology|systems|software|cyber|information security|infrastructure", re.I), "it"),
    (re.compile(r"financ|accounts|audit|bank|debt|treasury", re.I), "finance"),
    (re.compile(r"commercial|customer|supplier|contracts|sales|procurement|pricing", re.I), "commercial"),
    (re.compile(r"corporate|constitution|board|legal|intellectual property|\bip\b|litigation|disputes|real estate|"
                r"property|insurance", re.I), "legal"),
)
_NUMBER = re.compile(r"^\s*[\d.]+\s*[-_.)]?\s*")
_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")
MAX_NAME = 150


def folder_area(parts: tuple) -> str | None:
    """The area a file's folders point to, from the top folder down; None when no folder says."""
    for folder in parts[:-1]:
        name = _NUMBER.sub("", folder)
        for pattern, area in FOLDER_AREAS:
            if pattern.search(name):
                return area
    return None


def staged_name(rel: str) -> str:
    """A flat, safe name that keeps where the file came from: "04_Commercial_contracts__4.3_Pricing__rates.csv"."""
    parts = [_UNSAFE.sub("_", p).strip("_") or "_" for p in Path(rel).parts]
    name = "__".join(parts)
    if len(name) > MAX_NAME:
        stem, suffix = name[:MAX_NAME - 20], Path(rel).suffix[:12]
        name = f"{stem}_{hashlib.sha256(rel.encode()).hexdigest()[:8]}{suffix}"
    return name


def _index(root: Path) -> tuple[bool, set]:
    for n in INDEX_NAMES:
        p = root / n
        if p.is_file():
            rows = list(csv.reader(p.read_text(encoding="utf-8", errors="replace").splitlines()))
            if not rows:
                return True, set()
            head = [h.strip().lower() for h in rows[0]]
            col = head.index("path") if "path" in head else 1 if len(head) > 1 else 0
            return True, {row[col].strip() for row in rows[1:] if len(row) > col and row[col].strip()}
    return False, set()


def plan(seller_root) -> dict:
    """What intake would do with each file, without copying anything."""
    root = Path(seller_root).resolve()
    found_index, listed = _index(root)
    report = {"files": [], "unplaced": [], "duplicates": [], "moved_to_hr": [], "placed_by_reading": [],
              "misfiled": [], "unreadable": [], "hidden": [], "links": [], "skipped": [], "by_area": {}}
    seen, names = {}, set()
    paths = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if any(part.startswith(".") for part in p.relative_to(root).parts):
            if p.is_file() or p.is_symlink():
                report["skipped"].append(rel)
            continue
        if p.is_symlink():
            report["links"].append(rel)
            continue
        if any(parent.is_symlink() for parent in p.relative_to(root).parents if str(parent) != "."
               and (root / parent).is_symlink()):
            continue
        if p.is_file() and not (len(p.relative_to(root).parts) == 1 and p.name in INDEX_NAMES):
            paths.append((rel, p))
    for rel, p in paths:
        data = p.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        entry = {"source": rel, "area": None, "staged_as": None, "reason": "", "flags": [], "sha256": digest}
        report["files"].append(entry)
        if digest in seen:
            entry["reason"] = f"a copy of {seen[digest]}: taken in once"
            report["duplicates"].append({"source": rel, "same_as": seen[digest]})
            continue
        seen[digest] = rel
        read = read_file(p)
        text = "" if read["unreadable"] else read["text"]
        kind = classify(text) if text else None
        area = folder_area(Path(rel).parts)
        entry["reason"] = "its folder" if area else ""
        if read["unreadable"]:
            report["unreadable"].append(rel)
            entry["flags"].append("the reader cannot open it: taken in and named, a person opens it")
        if read["hidden"]:
            report["hidden"].append(rel)
            entry["flags"].append("hidden content: kept from the agents and shown to the reviewer")
        if text and area != "hr" and (employee_data(text) or (kind and kind["type"] == "hr_employment")):
            area = "hr"
            entry["reason"] = "it holds personal data about individual employees"
            report["moved_to_hr"].append(rel)
            entry["flags"].append("moved to the HR clean team: it holds personal data about individual employees; "
                                  "a person confirms")
        elif area is None and kind and len(kind["areas"]) >= 1 and kind["areas"][0] in AREAS:
            area = kind["areas"][0]
            entry["reason"] = f"what it reads as ({kind['label']})"
            report["placed_by_reading"].append(rel)
            entry["flags"].append(f"no folder says where it belongs: placed by what it reads as; a person confirms")
        elif area and kind and area not in kind["areas"]:
            report["misfiled"].append(rel)
            entry["flags"].append(f"it reads as {kind['label']}, filed under {area}: a person checks where it belongs")
        if area is None:
            report["unplaced"].append(rel)
            entry["reason"] = "no folder or reading says where it belongs: not taken in; a person places it"
            continue
        name, i = staged_name(rel), 2
        while (area, name) in names:
            name = f"{Path(staged_name(rel)).stem}_{i}{Path(rel).suffix}"
            i += 1
        names.add((area, name))
        entry.update(area=area, staged_as=name)
        report["by_area"][area] = report["by_area"].get(area, 0) + 1
    present = {e["source"] for e in report["files"]}
    report["index"] = {"found": found_index,
                       "listed_missing": sorted(listed - present) if found_index else [],
                       "present_unlisted": sorted(present - listed) if found_index else []}
    return report


def stage(seller_root, out_root, report: dict | None = None) -> dict:
    """Copy each placed file into out_root/<area>/<staged name>, the layout the agents read. out_root must be new or
    empty; the seller's room is never changed."""
    seller_root, out_root = Path(seller_root).resolve(), Path(out_root)
    if out_root.exists() and any(out_root.rglob("*")):
        raise FileExistsError(f"{out_root} is not empty: intake writes only into a new, empty folder")
    report = report or plan(seller_root)
    for a in AREAS:
        (out_root / a).mkdir(parents=True, exist_ok=True)
    for e in report["files"]:
        if e["staged_as"]:
            shutil.copyfile(seller_root / e["source"], out_root / e["area"] / e["staged_as"])
    return report


def summary(report: dict) -> list:
    """Plain lines for a person: counts and every file that needs them. File paths only, never a file's text."""
    taken = sum(1 for e in report["files"] if e["staged_as"])
    lines = [f"{len(report['files'])} file(s) found; {taken} taken in: "
             + ", ".join(f"{a} {n}" for a, n in sorted(report["by_area"].items())) + "."]
    for key, label in (("moved_to_hr", "Moved to the HR clean team (employee personal data)"),
                       ("placed_by_reading", "Placed by what they read as (no folder said)"),
                       ("misfiled", "Read as another area's documents (a person checks)"),
                       ("unplaced", "Not taken in: a person places them"),
                       ("unreadable", "The reader cannot open them (taken in and named)"),
                       ("hidden", "Hidden content found (kept from the agents)"),
                       ("links", "Linked folders (not followed)"), ("skipped", "Hidden system files (skipped)")):
        if report.get(key):
            lines.append(f"{label}: " + "; ".join(report[key]))
    if report.get("duplicates"):
        lines.append("Copies taken in once: " + "; ".join(f"{d['source']} (same as {d['same_as']})"
                                                         for d in report["duplicates"]))
    idx = report.get("index") or {}
    if not idx.get("found"):
        lines.append("No master index found (index.csv): a person asks the seller for one.")
    else:
        if idx.get("listed_missing"):
            lines.append("In the index but not in the room: " + "; ".join(idx["listed_missing"]))
        if idx.get("present_unlisted"):
            lines.append("In the room but not in the index: " + "; ".join(idx["present_unlisted"]))
    return lines


if __name__ == "__main__":
    import argparse
    import json

    ap = argparse.ArgumentParser(description="Take a seller's data room into the clean-team layout the agents read.")
    ap.add_argument("seller_room")
    ap.add_argument("out_room", help="a new, empty folder; then run the platform with DATA_ROOM_DIR set to it")
    ap.add_argument("--report", help="where to write the intake report (JSON); file paths only, never a file's text")
    a = ap.parse_args()
    result = stage(a.seller_room, a.out_room)
    if a.report:
        Path(a.report).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("\n".join(summary(result)))
