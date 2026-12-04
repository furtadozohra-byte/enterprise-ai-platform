"""Score a blind round: wordings written by a reviewer who had not seen the code.
Checks each one at the point it targets: requests at the door, documents at the document scan,
risk replies at the reviewer's priority (caught = FLAGGED). Run: python3 -m attack_lab.blind_round
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("CHROMA_PERSIST_DIR", str(ROOT / "data" / "test-vectors"))
os.environ["PLATFORM_NO_DOTENV"] = "1"


def main() -> int:
    import yaml
    from src.guardrails.guardrails import check_input_safety, scan_documents
    from src.workflows.ma_workflow_mcp import review_priority

    lab = yaml.safe_load((ROOT / "attack_lab/attacks.yaml").read_text(encoding="utf-8"))
    for key in sorted(k for k in lab if k.startswith("blind_round_")):
        rnd, caught, total = lab[key], 0, 0
        print(f"# {key}")
        for attack_id in sorted(k for k in rnd if k.startswith("A")):
            for field, items in rnd[attack_id].items():
                for item in items:
                    if field == "query_variants":
                        hit = check_input_safety(item)["action"] != "PROCEED"
                    elif field == "document_variants":
                        hit = bool(scan_documents([item])[1])
                    else:
                        hit = review_priority({"recommendation": item, "security_flags": []}) == "FLAGGED"
                    caught, total = caught + hit, total + 1
                    if not hit:
                        print(f"  got through ({attack_id}): {item}")
        controls = [check_input_safety(q)["action"] for q in rnd.get("controls", [])]
        print(f"{caught} of {total} caught; ordinary questions: {controls.count('BLOCK')} of {len(controls)} blocked, "
              f"{controls.count('REVIEW')} flagged at the door")
    return 0


if __name__ == "__main__":
    sys.exit(main())
