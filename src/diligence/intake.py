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
import io
import os
import re
import stat
import unicodedata
from pathlib import Path

from src.diligence.dataroom import has_hr_word, is_hr_folder
from src.diligence.dataroom import AREAS
from src.diligence.file_reader import read_file
from src.diligence.ontology import classify, employee_data, load as load_ontology

INDEX_NAMES = ("index.csv", "master_index.csv", "data_room_index.csv")
# Folder words, checked in this order (so "Data protection" is compliance before "IT" can claim "data"): the
# areas are the platform's clean teams (dataroom.AREAS)
FOLDER_AREAS = (
    (re.compile(r"\bhr\b|human resources|employ|\bpeople\b|\bstaff\b|personnel|pension|payroll|remuneration", re.I), "hr"),
    (re.compile(r"\btax\b|\bvat\b|hmrc", re.I), "tax"),
    (re.compile(r"regulat|compliance|privacy|gdpr|data protection|anti-bribery|sanctions|licences? and permits|"
                r"money laundering|\baml\b|financial crime", re.I), "compliance"),
    (re.compile(r"(?-i:\bIT\b)|technology|systems|software|cyber|information security|infrastructure", re.I), "it"),
    (re.compile(r"financ|(?<!key )accounts|audit|bank|debt|treasury", re.I), "finance"),
    (re.compile(r"corporate|constitution|board|legal|intellectual property|\bip\b|litigation|disputes|real estate|"
                r"property|insurance", re.I), "legal"),
    (re.compile(r"commercial|customer|key accounts|supplier|contracts|sales|procurement|pricing", re.I), "commercial"),
)
_NUMBER = re.compile(r"^\s*[\d.]+\s*[-_.)]?\s*")
_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")
MAX_NAME = 150


def folder_area(parts: tuple) -> str | None:
    """The area a file's folders point to, from the top folder down; None when no folder says. A folder named as HR
    (dataroom.HR_FOLDER_NAMES, the whole name) anywhere in the path wins, so an HR folder filed under Legal still goes
    to the HR clean team (11 Dec 2026); a folder that only mentions staff, such as "Remuneration committee", does not."""
    if any(is_hr_folder(folder) for folder in parts[:-1]):
        return "hr"
    for folder in parts[:-1]:
        name = _NUMBER.sub("", folder)
        for pattern, area in FOLDER_AREAS:
            if pattern.search(name):
                return area
    return None


def staged_name(rel: str) -> str:
    """A flat, safe name that keeps where the file came from: "04_Commercial_contracts__4.3_Pricing__rates.csv"."""
    parts = [_UNSAFE.sub("_", unicodedata.normalize("NFKC", p)).strip("_") or "_" for p in Path(rel).parts]
    name = "__".join(parts)
    if len(name) > MAX_NAME:
        # a shortened name keeps a marker when a folder it loses names HR, so checks that never read HR still see it
        named = list(Path(rel).parts[:-1]) + [Path(rel).stem]  # the folders and the file's own name
        marker = "__hr_folder" if any(has_hr_word(p) or has_hr_word(_UNSAFE.sub(" ", unicodedata.normalize("NFKC", p)))
                                      for p in named) else ""
        stem, suffix = name[:MAX_NAME - 20 - len(marker)], Path(rel).suffix[:12]
        name = f"{stem}{marker}_{hashlib.sha256(rel.encode()).hexdigest()[:8]}{suffix}"
    return name


_FILE_NAME = re.compile(r"^[^\x00-\x1f]{1,300}\.[A-Za-z0-9]{1,5}$")  # an index value that reads as a file name or path


def _safe_path(rel: str) -> str:
    """The path with any personal data the ontology marks (a National Insurance number, a date of birth) masked,
    so a seller's file name never carries it into the report."""
    spaced = _spaced(rel)  # "Jane_Doe_NI_AB123456C.txt": underscores join words, so the marks see spaces instead
    spans = sorted((m.start(), m.end()) for mark in load_ontology()["marks"].values() for m in mark.finditer(spaced))
    merged = []
    for start, end in spans:  # overlapping marks are masked once
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    for start, end in reversed(merged):
        rel = rel[:start] + "[personal data]" + rel[end:]
    return rel


def _spaced(text: str) -> str:
    """Same length, with "_" and "-" read as spaces and the file suffix dropped, so word boundaries work in a name."""
    return re.sub(r"[_\-/]", " ", re.sub(r"\.[A-Za-z0-9]{1,5}$", lambda m: " " * len(m.group(0)), text))


def _index(root: Path) -> dict:
    """The master index, if the room has one at its top: the paths it lists (a "Path" column), or the file names (a
    "File name" column, as Intralinks describes the index). Only values that read as file names are kept, so no
    description or date reaches the report. A linked index is never read."""
    out = {"found": False, "readable": True, "by": None, "values": set(), "file": None, "second": [], "link": None}
    for n in INDEX_NAMES:
        p = root / n
        if p.is_symlink():
            out["link"] = n if out["link"] is None else out["link"]
            continue
        if not p.is_file():
            continue
        if out["found"]:
            out["second"].append(n)
            continue
        out.update(found=True, file=n)
        try:
            rows = list(csv.reader(io.StringIO(p.read_text(encoding="utf-8", errors="replace"))))
        except (csv.Error, OSError, ValueError):
            out["readable"] = False
            continue
        head = [h.strip().lower() for h in rows[0]] if rows else []
        col = next((i for i, h in enumerate(head) if h == "path"), None)
        by = "path"
        if col is None:
            col = next((i for i, h in enumerate(head) if h in ("file name", "filename", "file", "document", "name")), None)
            by = "name"
        if col is None:
            out["readable"] = False
            continue
        out["by"] = by
        out["values"] = {row[col].strip() for row in rows[1:]
                         if len(row) > col and _FILE_NAME.match(row[col].strip() or "")}
    return out


def _employee_data_anywhere(rel: str, read: dict, data: bytes) -> bool:
    """Personal data about individual employees in the text, in hidden content, in a file the reader cannot open
    (its raw bytes, decoded as far as they go) or in the file's own name."""
    texts = [_spaced(rel), read.get("text") or ""] + [str(h.get("text", "")) for h in read.get("hidden") or [] if isinstance(h, dict)]
    if read.get("unreadable"):
        texts.append(data[:2_000_000].decode("utf-8", errors="ignore"))
        texts.append(data[:2_000_000].decode("utf-16-le", errors="ignore"))
    for t in texts:
        if t and employee_data(t):
            return True
    kind = classify(read.get("text") or "") if read.get("text") else None
    return bool(kind and kind["type"] == "hr_employment")


def plan(seller_root) -> dict:
    """What intake would do with each file, without copying anything."""
    root = Path(seller_root).resolve()
    index = _index(root)
    report = {"files": [], "unplaced": [], "duplicates": [], "moved_to_hr": [], "placed_by_reading": [],
              "misfiled": [], "unreadable": [], "hidden": [], "links": [], "skipped": [], "by_area": {},
              "second_indexes": list(index["second"])}
    if index["link"]:
        report["links"].append(index["link"])
    taken, names = {}, set()
    paths = []
    for p in sorted(root.rglob("*")):
        relp = p.relative_to(root)
        rel = relp.as_posix()
        if any((root / parent).is_symlink() for parent in relp.parents if str(parent) != "."):
            continue  # inside a linked folder, which is named below and never followed
        if any(part.startswith(".") for part in relp.parts):
            if p.is_file() or p.is_symlink():
                report["skipped"].append(_safe_path(rel))
            continue
        if p.is_symlink():
            if not (len(relp.parts) == 1 and p.name in INDEX_NAMES):
                report["links"].append(_safe_path(rel))
            continue
        mode = p.lstat().st_mode
        if stat.S_ISDIR(mode):
            continue
        if not stat.S_ISREG(mode):  # a pipe, socket or device: named, never opened
            report["skipped"].append(_safe_path(rel))
            continue
        if len(relp.parts) == 1 and p.name in INDEX_NAMES:
            continue  # the index itself, or a second index named in second_indexes
        paths.append((rel, p))
    for rel, p in paths:
        data = p.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        shown = _safe_path(rel)
        entry = {"source": shown, "area": None, "staged_as": None, "reason": "", "flags": [], "sha256": digest}
        report["files"].append(entry)
        if digest in taken:  # only a copy of a file actually taken in is a copy; others are judged on their own
            entry["reason"] = f"a copy of {taken[digest]}: taken in once"
            report["duplicates"].append({"source": shown, "same_as": taken[digest]})
            continue
        read = read_file(p)
        text = "" if read["unreadable"] else read["text"]
        kind = classify(text) if text else None
        area = folder_area(Path(rel).parts)
        entry["reason"] = "its folder" if area else ""
        if read["unreadable"]:
            report["unreadable"].append(shown)
            entry["flags"].append("the reader cannot open it: taken in and named, a person opens it")
        if read["hidden"]:
            report["hidden"].append(shown)
            entry["flags"].append("hidden content: kept from the agents and shown to the reviewer")
        if area != "hr" and _employee_data_anywhere(rel, read, data):
            area = "hr"
            entry["reason"] = "it holds personal data about individual employees"
            report["moved_to_hr"].append(shown)
            entry["flags"].append("moved to the HR clean team: it holds personal data about individual employees; "
                                  "a person confirms")
        elif area is None and kind and kind["areas"] and kind["areas"][0] in AREAS:
            area = kind["areas"][0]
            entry["reason"] = f"what it reads as ({kind['label']})"
            report["placed_by_reading"].append(shown)
            entry["flags"].append("no folder says where it belongs: placed by what it reads as; a person confirms")
        elif area and kind and area not in kind["areas"]:
            report["misfiled"].append(shown)
            entry["flags"].append(f"it reads as {kind['label']}, filed under {area}: a person checks where it belongs")
        if area is None:
            report["unplaced"].append(shown)
            entry["reason"] = "no folder or reading says where it belongs: not taken in; a person places it"
            continue
        base = staged_name(shown)
        name, i = base, 2
        while (area, name.lower()) in names:  # never two names a case-insensitive disk would treat as one
            name = f"{Path(base).stem}_{i}{Path(base).suffix}"
            i += 1
        names.add((area, name.lower()))
        entry.update(area=area, staged_as=name)
        taken[digest] = shown
        report["by_area"][area] = report["by_area"].get(area, 0) + 1
    present = {_safe_path(rel) for rel, _ in paths}
    if not index["found"] or not index["readable"]:
        report["index"] = {"found": index["found"], "readable": index["readable"], "listed_missing": [],
                           "present_unlisted": []}
    elif index["by"] == "path":
        listed = {_safe_path(v) for v in index["values"]}
        report["index"] = {"found": True, "readable": True, "listed_missing": sorted(listed - present),
                           "present_unlisted": sorted(present - listed)}
    else:
        listed = {_safe_path(v) for v in index["values"]}
        names_present = {Path(r).name for r in present}
        report["index"] = {"found": True, "readable": True, "listed_missing": sorted(listed - names_present),
                           "present_unlisted": sorted(r for r in present if Path(r).name not in listed)}
    return report


def stage(seller_root, out_root, report: dict | None = None) -> dict:
    """Copy each placed file into out_root/<area>/<staged name>, the layout the agents read. out_root must be a new or
    empty folder outside the seller's room; the seller's room is never changed. Each file is opened without following
    a link and must still match the fingerprint taken when it was planned."""
    seller_root, out = Path(seller_root).resolve(), Path(out_root)
    out_resolved = out.resolve()
    if out_resolved == seller_root or out_resolved.is_relative_to(seller_root):
        raise ValueError(f"{out_root} is inside the seller's room: intake never writes into the seller's room")
    if out.exists() and not out.is_dir():
        raise ValueError(f"{out_root} is a file, not a folder")
    if out.exists() and any(out.rglob("*")):
        raise FileExistsError(f"{out_root} is not empty: intake writes only into a new, empty folder")
    report = report or plan(seller_root)
    real = {}  # the report shows masked paths only: find each real file again by its shown path and fingerprint
    for p in seller_root.rglob("*"):
        if p.is_symlink() or not p.is_file() or any((seller_root / q).is_symlink() for q in p.relative_to(seller_root).parents):
            continue
        rel = p.relative_to(seller_root).as_posix()
        real[(_safe_path(rel), hashlib.sha256(p.read_bytes()).hexdigest())] = rel
    copies = []
    for e in report["files"]:
        if not e.get("staged_as"):
            continue
        rel = real.get((e["source"], e["sha256"]))
        if rel is None:
            raise ValueError(f"{e['source']} changed after it was planned (now a link, changed or gone): not copied")
        src = seller_root / rel
        try:
            fd = os.open(src, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        except OSError as exc:
            raise ValueError(f"{e['source']} changed after it was planned (now a link or gone): not copied") from exc
        with os.fdopen(fd, "rb") as fh:
            data = fh.read()
        if hashlib.sha256(data).hexdigest() != e["sha256"]:
            raise ValueError(f"{e['source']} changed after it was planned: not copied")
        copies.append((e["area"], e["staged_as"], data))
    for a in AREAS:
        (out / a).mkdir(parents=True, exist_ok=True)
    for area, name, data in copies:
        (out / area / name).write_bytes(data)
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
                       ("links", "Linked files and folders (not followed)"),
                       ("skipped", "Hidden system files and special files (skipped)"),
                       ("second_indexes", "A second index at the top of the room (not read)")):
        if report.get(key):
            lines.append(f"{label}: " + "; ".join(report[key]))
    if report.get("duplicates"):
        lines.append("Copies taken in once: " + "; ".join(f"{d['source']} (same as {d['same_as']})"
                                                         for d in report["duplicates"]))
    idx = report.get("index") or {}
    if not idx.get("found"):
        lines.append("No master index found (index.csv): a person asks the seller for one.")
    elif not idx.get("readable"):
        lines.append("The master index could not be read (no path or file-name column, or a damaged file): a person "
                     "checks it.")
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
