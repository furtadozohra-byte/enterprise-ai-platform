"""Fails the build on any published vulnerability in requirements.lock (every package the build installs, each
hash-checked) that is not explained in
security/accepted_risks.json, and on an accepted one as soon as a fixed version exists.
The vulnerability data comes from pip-audit (PyPA) and the public Python advisory database, not from this repo."""
# Bandit B404 and B603 reviewed 7 Dec 2026: runs pip-audit with fixed arguments and no shell.
import json, subprocess, sys  # nosec B404
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def problems(audit, accepted):
    out = []
    for dep in audit.get("dependencies", []):
        for v in dep.get("vulns", []):
            known = accepted.get(dep["name"], {}).get("ids", [])
            if v["id"] not in known:
                out.append(f"{dep['name']} {dep['version']}: {v['id']} is not in accepted_risks.json")
            elif v.get("fix_versions"):
                out.append(f"{dep['name']} {dep['version']}: {v['id']} now has a fix ({', '.join(v['fix_versions'])}): upgrade")
    return out


def self_test():
    acc = {"pkg": {"ids": ["A-1"]}}
    def audit(vid, fixes): return {"dependencies": [{"name": "pkg", "version": "1.0", "vulns": [{"id": vid, "fix_versions": fixes}]}]}
    cases = [(problems(audit("A-1", []), acc) == [], "accepted, no fix yet: passes"),
             (len(problems(audit("B-2", []), acc)) == 1, "not explained: fails"),
             (len(problems(audit("A-1", ["1.1"]), acc)) == 1, "a fix now exists: fails"),
             (problems({"dependencies": [{"name": "x", "version": "1", "vulns": []}]}, acc) == [], "clean: passes")]
    for ok, what in cases:
        if not ok:
            sys.exit(f"self-test failed: {what}")
    print("self-test: 4 of 4 passed")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test(); sys.exit(0)
    accepted = json.loads((ROOT / "security" / "accepted_risks.json").read_text())
    failed = False
    for lock in ("requirements.lock", "security/tools.lock"):  # the platform, and the security checks' own tools
        run = subprocess.run([sys.executable, "-m", "pip_audit", "-r", str(ROOT / lock), "--require-hashes",
                              "--disable-pip", "-f", "json", "--progress-spinner", "off"],
                             capture_output=True, text=True)  # nosec B603
        audit = json.loads(run.stdout)
        found = problems(audit, accepted)
        total = sum(len(d.get("vulns", [])) for d in audit.get("dependencies", []))
        print(f"{lock}: packages checked: {len(audit.get('dependencies', []))}; published vulnerabilities: {total}; "
              f"unexplained or now fixable: {len(found)}")
        for f in found:
            print(" ", f)
        failed |= bool(found)
    sys.exit(1 if failed else 0)
