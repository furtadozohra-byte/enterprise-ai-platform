"""Hash-checked installs (7 Dec 2026): every package installed only if its hash matches the lock file, and every
GitHub Action pinned to a commit. Each test failed before this change (there was no lock file and no such check)."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["PLATFORM_NO_DOTENV"] = "1"

from attack_lab.supply_chain import supply_chain_checks  # noqa: E402

LOCK = "abc==1.0 \\\n    --hash=sha256:" + "a" * 64 + "\n    # via -r requirements.txt\ndef==2.0 \\\n    --hash=sha256:" + "b" * 64 + "\n"
GOOD = {"requirements.txt": "abc==1.0\n", "requirements.lock": LOCK,
        "Dockerfile": "RUN pip install --no-cache-dir --require-hashes -r requirements.lock\n",
        ".github/workflows/ci.yml": "    - uses: actions/checkout@" + "1" * 40 + " # v4.4.0\n"
                                   "      run: pip install --require-hashes -r requirements.lock\n"}


def _failed(files):
    return [label for label, ok in supply_chain_checks(files) if not ok]


def test_the_repo_itself_passes_every_supply_chain_check():
    checks = supply_chain_checks()
    assert checks and all(ok for _, ok in checks), [label for label, ok in checks if not ok]


def test_a_clean_example_passes():
    assert _failed(GOOD) == []


def test_a_locked_package_without_a_hash_fails():
    files = dict(GOOD, **{"requirements.lock": LOCK.replace("def==2.0 \\\n    --hash=sha256:" + "b" * 64, "def==2.0")})
    assert _failed(files)


def test_a_direct_pin_missing_from_the_lock_or_at_another_version_fails():
    assert _failed(dict(GOOD, **{"requirements.txt": "abc==1.1\n"}))
    assert _failed(dict(GOOD, **{"requirements.txt": "abc==1.0\nxyz==3.0\n"}))
    assert _failed(dict(GOOD, **{"requirements.txt": "abc>=1.0\n"}))


def test_an_install_without_hash_checking_fails():
    assert _failed(dict(GOOD, **{"Dockerfile": "RUN pip install -r requirements.txt\n"}))
    assert _failed(dict(GOOD, **{".github/workflows/ci.yml": "      - run: pip install bandit==1.9.4\n"}))
    assert _failed(dict(GOOD, **{".github/workflows/ci.yml": "        python -m pip install --upgrade pip\n"}))


def test_an_action_pinned_by_tag_not_commit_fails():
    assert _failed(dict(GOOD, **{".github/workflows/ci.yml": "    - uses: actions/checkout@v4\n"}))


def test_every_way_of_installing_without_hashes_is_caught():
    """Independent check, 7 Dec 2026: the check matched only the words "pip install"."""
    for line in ("      - run: pip3 install bandit", "      - run: pip  install bandit", "      - run: $PIP install bandit",
                 "      - run: pipx install bandit", "      - run: uv sync", "      - run: uv add bandit",
                 "      - run: |\n          pip \\\n            install bandit"):
        assert _failed(dict(GOOD, **{".github/workflows/ci.yml": line + "\n"})), line


def test_a_lock_entry_with_extras_or_a_url_and_no_hash_is_caught():
    for entry in ("evil[x]==1.0\n", "evil @ https://example.com/evil-1.0.tar.gz\n"):
        assert _failed(dict(GOOD, **{"requirements.lock": LOCK + entry})), entry


def test_the_security_tools_lock_must_match_its_pins_and_yaml_workflows_are_read():
    tools_lock = "bandit==1.9.4 \\\n    --hash=sha256:" + "c" * 64 + "\n"
    assert _failed(dict(GOOD, **{"security/tools.txt": "bandit==1.9.5\n", "security/tools.lock": tools_lock}))
    assert not _failed(dict(GOOD, **{"security/tools.txt": "bandit==1.9.4\n", "security/tools.lock": tools_lock}))
    assert _failed(dict(GOOD, **{".github/workflows/other.yaml": "    - uses: actions/checkout@v4\n"}))
    assert not _failed(dict(GOOD, **{".github/workflows/q.yml": '    - uses: "actions/checkout@' + "1" * 40 + '"\n'}))
