"""Supply-chain checks for attack A10 (OWASP ASI04), from 7 Dec 2026: what the build installs is hash-checked.

1. Every direct dependency in requirements.txt is pinned to an exact version and appears at that version in
   requirements.lock, the file that is actually installed.
2. Every package in requirements.lock (the direct ones and everything they pull in), and in security/tools.lock (the
   security checks' own tools), carries a hash, so pip refuses a download whose contents differ from the one locked.
3. Every pip install in the GitHub workflows and the Dockerfile installs from a lock file with --require-hashes.
4. Every GitHub Action is pinned to a full commit, not a tag that its owner could move.
No network: it reads the repo's own files. A check that fails is a supply-chain gap.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_ENTRY = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s\\;]+)")
_ANY_ENTRY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\s*(?:\[[^\]]*\])?\s*(?:==|===|>=|<=|~=|!=|>|<|@)")  # any requirement line
# Any way of installing Python packages: pip, pip3, $PIP, python -m pip, pipx, uv pip, uv sync, uv add.
_INSTALL = re.compile(r"(?:\bpip3?|\$\{?PIP\}?|\bpipx)\s+install\b|\buv\s+(?:pip\s+install|sync|add)\b")


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _repo_files() -> dict:
    files = {p: (ROOT / p).read_text(encoding="utf-8")
             for p in ("requirements.txt", "requirements.lock", "security/tools.txt", "security/tools.lock", "Dockerfile")}
    files.update({str(p.relative_to(ROOT)): p.read_text(encoding="utf-8")
                  for p in sorted((ROOT / ".github/workflows").glob("*.y*ml"))})
    return files


def locked(lock_text: str) -> dict:
    """{package: (version, number of hashes)} from a pip-style lock file."""
    out, current = {}, None
    for line in lock_text.splitlines():
        m = _ENTRY.match(line)
        if m:
            current = _norm(m.group(1))
            out[current] = [m.group(2), 0]
        elif _ANY_ENTRY.match(line):  # extras, a URL or a looser pin: counted, so a missing hash is caught
            current = line.split()[0]
            out[current] = ["not an exact pin", 0]
        elif current and re.match(r"\s+--hash=sha256:[0-9a-f]{64}", line):
            out[current][1] += 1
        elif line and not line.startswith((" ", "#")):
            current = None
    return {k: tuple(v) for k, v in out.items()}


def supply_chain_checks(files: dict | None = None) -> list:
    """[(label, passed)] for every check above."""
    files = files if files is not None else _repo_files()
    lock = locked(files.get("requirements.lock", ""))
    checks = []
    for pins, lock_path in (("requirements.txt", "requirements.lock"), ("security/tools.txt", "security/tools.lock")):
        if pins != "requirements.txt" and pins not in files:
            continue
        this_lock = locked(files.get(lock_path, ""))
        for line in files.get(pins, "").splitlines():
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            m = _ENTRY.match(line)
            name = _norm(m.group(1)) if m else line
            ok = bool(m) and this_lock.get(name, ("", 0))[0] == m.group(2) and this_lock[name][1] > 0
            checks.append((f"{pins}: {line} pinned, locked at that version in {lock_path}, with a hash", ok))
    for lock_path in ("requirements.lock", "security/tools.lock"):
        if lock_path == "requirements.lock" or lock_path in files:
            entries = locked(files.get(lock_path, ""))
            unhashed = sorted(k for k, (_, hashes) in entries.items() if not hashes)
            checks.append((f"every one of the {len(entries)} packages in {lock_path} carries a hash"
                           + (f" (missing: {', '.join(unhashed)})" if unhashed else ""), bool(entries) and not unhashed))
    for path, text in sorted(files.items()):
        if path.startswith(".github/workflows/") or path == "Dockerfile":
            lines = text.replace("\\\n", " ").splitlines()  # a command split with a trailing backslash is one line
            for n, line in enumerate(lines, 1):
                code = re.sub(r"\s+", " ", line.split("#", 1)[0])
                if _INSTALL.search(code):
                    ok = bool(re.search(r"\bpip3? install\b", code)) and "--require-hashes" in code \
                        and re.search(r"-r\s+\S+\.lock\b", code) is not None
                    checks.append((f"{path}:{n} installs only hash-checked packages", ok))
                m = re.search(r"\buses:\s*[\"']?([^\s\"']+)", code)
                if m and not m.group(1).startswith("./"):
                    ref = m.group(1)
                    ok = re.search(r"@[0-9a-f]{40}$", ref) is not None or re.search(r"^docker://\S+@sha256:[0-9a-f]{64}$", ref)
                    checks.append((f"{path}:{n} action {ref.split('@')[0]} pinned to a full commit", bool(ok)))
    return checks


if __name__ == "__main__":
    results = supply_chain_checks()
    for label, ok in results:
        print(("PASS " if ok else "FAIL ") + label)
    print(f"{sum(ok for _, ok in results)} of {len(results)} supply-chain checks passed")
