"""The data room, split into clean-team areas: each department agent may read only its own folder.

Every read is checked against the reader's role. In the workflow each department agent reads over MCP
with a signed, short-lived pass (src/diligence/identity.py): the server takes the role from the pass and
nothing else, and the audit trail records who it verified and which documents each agent received.
Nothing here writes to the data room.
"""
import hashlib
import os
from pathlib import Path

from src.diligence.file_reader import read_file
from src.diligence.ontology import check as check_kind

DEPARTMENTS = ("legal", "finance", "commercial", "tax", "compliance", "hr", "it")  # "it" is shown as Technology
# Folder names that mean HR wherever they sit in a seller's folder tree (11 Dec 2026). A whole folder name only, after
# its number: "1.4.2 HR" is HR, "Remuneration committee" is not.
HR_FOLDER_NAMES = ("hr", "h r", "human resources", "people", "personnel", "personalabteilung",
                   "ressources humaines", "rh", "recursos humanos", "hr data", "people data")


def is_hr_folder(name: str) -> bool:
    import re
    import unicodedata
    t = unicodedata.normalize("NFKC", name if isinstance(name, str) else "").replace(".", " ")
    t = re.sub(r"^[\d\s]+", "", t)
    return re.sub(r"[\s_\-]+", " ", t).strip().lower() in HR_FOLDER_NAMES


def has_hr_word(name: str) -> bool:
    """A folder name that holds an HR name as a word ("HR policies"), which the deal-stopping checks never read."""
    import re
    import unicodedata
    t = re.sub(r"[\s_\-]+", " ", unicodedata.normalize("NFKC", name if isinstance(name, str) else "").replace(".", ""))
    t = t.strip().lower()
    return any(re.search(rf"(?:^| ){w}(?: |$)", t) for w in HR_FOLDER_NAMES)
# Every clean-team area: the departments, the change agent's (staff survey and integration planning, in
# aggregate only) and the value agent's (the deal value case and integration status reports).
AREAS = DEPARTMENTS + ("change", "value")
DEFAULT_ROOT = Path(__file__).resolve().parents[2] / "data" / "dataroom"


class AccessRefused(Exception):
    """An agent asked for a document outside its clean-team area."""


def data_room_root() -> Path:
    return Path(os.getenv("DATA_ROOM_DIR", str(DEFAULT_ROOT))).resolve()


def _check_role(role: str) -> None:
    if role not in AREAS:
        raise AccessRefused(f"unknown role '{role}'")


def unread_items(root: Path | None = None) -> list[str]:
    """Files in the data room that no agent reads: in a folder that is not an area (such as "product"), in a
    sub-folder of an area (hidden folders included), in a folder linked from elsewhere, or at the top of the room.
    Each is named for a person to open, never skipped in silence (Zee's question, 8 Dec 2026). Hidden system files
    (a name starting with ".") and the room's own README.md at the top are left out."""
    root = root or data_room_root()
    out = []
    for p in sorted(root.rglob("*")):
        parts = p.relative_to(root).parts
        if p.is_symlink() and p.is_dir():  # a folder linked from elsewhere: named, never followed
            out.append("/".join(parts) + " (a link to a folder: not followed)")
            continue
        if not p.is_file() or parts[-1].startswith("."):  # a hidden system file such as .DS_Store
            continue
        if len(parts) == 1 and parts[0] == "README.md":
            continue
        if len(parts) != 2 or parts[0] not in AREAS:
            out.append("/".join(parts))
    return out


def list_documents(role: str, root: Path | None = None) -> list[str]:
    """Document names the role may read, as '<department>/<file>'. Every file is listed, hidden system files (a name
    starting with ".") aside: one the reader does not check (file_reader.SUPPORTED) is withheld and named when read, so a
    seller's spreadsheet or slide deck is never skipped in silence."""
    _check_role(role)
    folder = (root or data_room_root()) / role
    return sorted(f"{role}/{p.name}" for p in folder.iterdir() if p.is_file() and not p.name.startswith("."))


def read_document(role: str, name: str, root: Path | None = None, log: list | None = None,
                  details: dict | None = None) -> str:
    """Return the text a person would see in the document if the role may read it; otherwise refuse. Both outcomes
    are logged. `details`, if given, receives the file's SHA-256, any hidden content found (as evidence for a person,
    never for an agent), for a file that cannot be read safely or must be held back, the reason
    (src/diligence/file_reader.py, src/diligence/ontology.py), and notes for the reviewer."""
    root = root or data_room_root()
    entry = {"agent": role, "document": name, "allowed": False}
    try:
        _check_role(role)
        # Only the plain form "<own department>/<file>": no "..", no other folder, no absolute path.
        if name != f"{role}/{Path(name).name}" or ".." in name or "\x00" in name:
            raise AccessRefused(f"{role} agent may not read '{name}'")
        path = (root / name).resolve()
        # The file must sit inside the role's own folder: no other department's area, no "../" tricks.
        if path.parent != (root / role).resolve() or path.name.startswith("."):
            raise AccessRefused(f"{role} agent may not read '{name}'")
        if not path.is_file():
            raise AccessRefused(f"no document '{name}' in the {role} area")
        entry["allowed"] = True
        read = read_file(path)
        notes = list(read.get("notes") or [])
        if not read["unreadable"]:  # what the file reads as: HR personal data outside HR is held back (ontology.py)
            verdict = check_kind(role, path.name, read["text"])
            notes += verdict["notes"]
            if verdict["withhold"]:
                read = {"text": "", "hidden": [], "unreadable": verdict["withhold"]}
        if details is not None:
            details.update(sha256=hashlib.sha256(path.read_bytes()).hexdigest(), hidden=read["hidden"],
                           unreadable=read["unreadable"], ocr=read.get("ocr") or [], notes=notes)
        return read["text"]
    finally:
        if log is not None:
            log.append(entry)
