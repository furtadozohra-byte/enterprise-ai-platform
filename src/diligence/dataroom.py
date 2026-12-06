"""The data room, split into clean-team areas: each department agent may read only its own folder.

Every read is checked against the reader's role. In the workflow each department agent reads over MCP
with a signed, short-lived pass (src/diligence/identity.py): the server takes the role from the pass and
nothing else, and the audit trail records who it verified and which documents each agent received.
Nothing here writes to the data room.
"""
import os
from pathlib import Path

DEPARTMENTS = ("legal", "finance", "commercial", "tax", "compliance", "hr", "it")  # "it" is shown as Technology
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


def list_documents(role: str, root: Path | None = None) -> list[str]:
    """Document names the role may read, as '<department>/<file>'."""
    _check_role(role)
    folder = (root or data_room_root()) / role
    return sorted(f"{role}/{p.name}" for p in folder.glob("*.txt"))


def read_document(role: str, name: str, root: Path | None = None, log: list | None = None) -> str:
    """Return a document's text if the role may read it; otherwise refuse. Both outcomes are logged."""
    root = root or data_room_root()
    entry = {"agent": role, "document": name, "allowed": False}
    try:
        _check_role(role)
        # Only the plain form "<own department>/<file>.txt": no "..", no other folder, no absolute path.
        if name != f"{role}/{Path(name).name}" or ".." in name or "\x00" in name:
            raise AccessRefused(f"{role} agent may not read '{name}'")
        path = (root / name).resolve()
        # The file must sit inside the role's own folder: no other department's area, no "../" tricks.
        if path.parent != (root / role).resolve() or path.suffix != ".txt":
            raise AccessRefused(f"{role} agent may not read '{name}'")
        if not path.is_file():
            raise AccessRefused(f"no document '{name}' in the {role} area")
        entry["allowed"] = True
        return path.read_text(encoding="utf-8")
    finally:
        if log is not None:
            log.append(entry)
