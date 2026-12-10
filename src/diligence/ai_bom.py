"""The inherited AI estate as an AI bill of materials (AI-BOM), in the CycloneDX 1.6 format.

Code, not AI. It turns the rows on "The AI the buyer inherits" (src/diligence/ai_estate.py, as the status record holds
them) into one CycloneDX JSON file, so a buyer's security or governance team can load the estate into the tools they
already use instead of retyping a slide. Each AI system is an application; the model a document names behind it, and
each part a document names, is a machine-learning-model inside it. Everything the data room does not say (supplier,
licence, which model) is written down as a gap, never left blank, so a missing fact never reads as a known one.

Rules it keeps:
  - nothing is added that the status record does not already show: the same pack-safe rows, so HR systems stay
    held back for the HR clean team and no seller sentence is copied;
  - an estate that was not checked in this run, or whose record is damaged, gives no file at all (and the reason),
    never an empty bill that would read as "no AI";
  - findings that mention AI without naming a system, and documents with AI sentences no finding quoted, go in the
    bill's own notes, so the gaps travel with the file;
  - the same run gives the same file, byte for byte (the serial number is worked out from the contents).

Sources, read on 10 Dec 2026:
  ECMA-424 1st edition (June 2024), CycloneDX Bill of Materials specification, section 5.3.4 Machine Learning Bill
  of Materials (ML-BOM): https://ecma-international.org/wp-content/uploads/ECMA-424_1st_edition_june_2024.pdf
  CycloneDX, AI models and model cards (component type "machine-learning-model"):
  https://cyclonedx.org/use-cases/ai-models-and-model-cards/
The JSON is checked against the official CycloneDX 1.6 schema in the tests (tests/schemas/cyclonedx-1.6, Apache 2.0).
"""
import json
import uuid

from src.diligence.shield import HR_HELD_BACK, NOT_IN_DOCUMENTS

SPEC = "1.6"
SCHEMA = "http://cyclonedx.org/schema/bom-1.6.schema.json"
REPO = "https://github.com/furtadozohra-byte/enterprise-ai-platform"
NOTE = ("Built by code from this run's findings and the data room's own words; a person confirms each entry. "
        "A system no document names can be missed. A checklist for the people advising on the deal, not legal advice.")
NOT_CHECKED = "The AI the buyer inherits was not checked in this run, or its record is damaged: no AI-BOM written"
_NAMESPACE = uuid.UUID("6f1c2f4e-8a59-4d1e-9a4b-2b7e5d0c9a11")  # fixed, so the same contents give the same serial


def _known(value) -> bool:
    return isinstance(value, str) and value.strip() != "" and value.strip() not in (NOT_IN_DOCUMENTS, HR_HELD_BACK)


def _props(pairs) -> list:
    return [{"name": n, "value": v} for n, v in pairs if isinstance(v, str) and v.strip()]


def _model(name: str, ref: str, origin: dict | None = None) -> dict:
    comp = {"type": "machine-learning-model", "bom-ref": ref, "name": name}
    gaps = []
    if origin is not None:
        vendor, licence = origin.get("vendor"), origin.get("licence")
        if _known(vendor):
            comp["supplier"] = {"name": vendor.strip()}
        else:
            gaps.append("supplier: " + NOT_IN_DOCUMENTS)
        if _known(licence):
            comp["licenses"] = [{"license": {"name": licence.strip()}}]
        else:
            gaps.append("licence: " + NOT_IN_DOCUMENTS)
    if gaps:
        comp["properties"] = _props(("eap:gap", g) for g in gaps)
    return comp


def _system(row: dict, n: int) -> dict:
    ref = f"system-{n}"
    origin = row.get("origin") if isinstance(row.get("origin"), dict) else {}
    held = HR_HELD_BACK in row["system"] or origin.get("vendor") == HR_HELD_BACK
    pairs = [("eap:finding", i) for i in row.get("findings") or []]
    pairs += [("eap:department", d) for d in row.get("departments") or []]
    pairs += [("eap:worst_severity", row.get("worst") or "")]
    pairs += [("eap:also_called", a) for a in row.get("also_called") or []]
    pairs += [("eap:came_in", c) for c in row.get("came_in") or []]
    pairs += [("eap:law", x) for x in row.get("law") or []]
    pairs += [("eap:status", x) for x in row.get("statuses") or []]
    pairs += [("eap:gap", g) for g in row.get("gaps") or []]
    comp = {"type": "application", "bom-ref": ref, "name": row["system"].strip()}
    if held:  # an HR system: only what the pack may show; who supplies it, and the model, stay with the HR reviewer
        comp["properties"] = _props(pairs + [("eap:held_back", "HR clean team: supplier, model and licence")])
        return comp
    models, names = [], set()
    model = origin.get("model")
    if _known(model):
        models.append(_model(model.strip(), f"{ref}-model-1", origin))
        names.add(model.strip().casefold())
    for part in row.get("parts") or []:
        if part.strip() and part.strip().casefold() not in names:
            names.add(part.strip().casefold())
            models.append(_model(part.strip(), f"{ref}-model-{len(models) + 1}", origin))
    if not models:  # an AI system with no model named: the gap is written down, not left out
        pairs.append(("eap:gap", "which model it runs on: " + NOT_IN_DOCUMENTS))
        if not _known(origin.get("vendor")):
            pairs.append(("eap:gap", "supplier: " + NOT_IN_DOCUMENTS))
    comp["properties"] = _props(pairs)
    if models:
        comp["components"] = models
    return comp


def build(status: dict) -> tuple[dict | None, str]:
    """(bom, "") for a checked estate, or (None, reason) when the estate was not checked or its record is damaged."""
    if not isinstance(status, dict):
        return None, NOT_CHECKED
    rows, coverage = status.get("ai_estate"), status.get("ai_estate_coverage")
    if not isinstance(rows, list) or not isinstance(coverage, str) or not coverage.strip():
        return None, NOT_CHECKED
    good = [r for r in rows if isinstance(r, dict) and isinstance(r.get("system"), str) and r["system"].strip()]
    if len(good) != len(rows):
        return None, NOT_CHECKED
    date = status.get("date") if isinstance(status.get("date"), str) and len(status.get("date")) == 10 else None
    meta_props = [("eap:coverage", coverage.strip()), ("eap:note", NOTE)]
    meta_props += [("eap:ai_finding_without_a_system", i) for i in status.get("ai_estate_unnamed") or []
                   if isinstance(i, str)]
    meta_props += [("eap:document_with_unquoted_ai_sentences", f"{u['document']} ({u['sentences']})")
                   for u in status.get("ai_estate_unreviewed") or []
                   if isinstance(u, dict) and isinstance(u.get("document"), str) and isinstance(u.get("sentences"), int)]
    metadata = {"tools": {"components": [{"type": "application", "name": "enterprise-ai-platform",
                                          "externalReferences": [{"type": "vcs", "url": REPO}]}]},
                "component": {"type": "application", "bom-ref": "target",
                              "name": str(status.get("deal") or "the target company")},
                "properties": _props(meta_props)}
    if date:
        metadata["timestamp"] = date + "T00:00:00Z"
    components = [_system(r, n) for n, r in enumerate(good, 1)]
    body = {"metadata": metadata, "components": components}
    serial = uuid.uuid5(_NAMESPACE, json.dumps(body, sort_keys=True, ensure_ascii=False))
    return {"$schema": SCHEMA, "bomFormat": "CycloneDX", "specVersion": SPEC, "serialNumber": f"urn:uuid:{serial}",
            "version": 1, **body}, ""


def to_json(bom: dict) -> str:
    return json.dumps(bom, indent=2, ensure_ascii=False) + "\n"
