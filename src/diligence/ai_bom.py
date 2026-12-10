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
import re
import uuid

from src.diligence.shield import HR_HELD_BACK, NOT_IN_DOCUMENTS

SPEC = "1.6"
SCHEMA = "http://cyclonedx.org/schema/bom-1.6.schema.json"
REPO = "https://github.com/furtadozohra-byte/enterprise-ai-platform"
NOTE = ("Built by code from this run's findings and the data room's own words; a person confirms each entry. "
        "A system no document names can be missed. A checklist for the people advising on the deal, not legal advice.")
NOT_CHECKED = "The AI the buyer inherits was not checked in this run, or its record is damaged: no AI-BOM written"
_NAMESPACE = uuid.UUID("6f1c2f4e-8a59-4d1e-9a4b-2b7e5d0c9a11")  # fixed, so the same contents give the same serial


LISTS = ("findings", "departments", "also_called", "came_in", "law", "statuses", "gaps", "parts")
_PLACEHOLDERS = {NOT_IN_DOCUMENTS.casefold(), HR_HELD_BACK.casefold()}


def _known(value) -> bool:
    return isinstance(value, str) and value.strip() != "" and value.strip().casefold() not in _PLACEHOLDERS


def _row_ok(row) -> bool:
    """A row exactly as status_deck writes it: anything else is damaged, and gives no bill."""
    if not isinstance(row, dict) or not isinstance(row.get("system"), str) or not row["system"].strip():
        return False
    if not all(isinstance(row.get(k, []), list) and all(isinstance(x, str) for x in row.get(k, [])) for k in LISTS):
        return False
    origin = row.get("origin", {})
    return isinstance(origin, dict) and all(isinstance(v, str) for v in origin.values()) \
        and isinstance(row.get("worst", ""), str)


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
    held = any(HR_HELD_BACK.casefold() in v.casefold() for v in [row["system"], *origin.values()])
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
        if _known(part) and part.strip().casefold() not in names:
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
    """(bom, "") for a checked estate, or (None, reason) when the estate was not checked or its record is damaged.
    Never raises: a record that cannot be turned into a bill is treated as damaged."""
    try:
        return _build(status)
    except (TypeError, ValueError, AttributeError, KeyError, UnicodeError):
        return None, NOT_CHECKED


def _build(status: dict) -> tuple[dict | None, str]:
    if not isinstance(status, dict) or status.get("ai_estate_damaged"):
        return None, NOT_CHECKED
    rows, coverage = status.get("ai_estate"), status.get("ai_estate_coverage")
    if not isinstance(rows, list) or not isinstance(coverage, str) or not coverage.strip():
        return None, NOT_CHECKED
    unnamed, unreviewed = status.get("ai_estate_unnamed", []), status.get("ai_estate_unreviewed", [])
    if not all(_row_ok(r) for r in rows) or not isinstance(unnamed, list) or not isinstance(unreviewed, list) \
            or not all(isinstance(i, str) for i in unnamed):
        return None, NOT_CHECKED
    good = rows
    date = status.get("date") if isinstance(status.get("date"), str) \
        and re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])", status["date"]) else None
    meta_props = [("eap:coverage", coverage.strip()), ("eap:note", NOTE)]
    if not good:  # checked, and no system named: said in the file, so an empty list is never read on its own
        meta_props.append(("eap:no_ai_system_named", "No AI system was named in this run's findings; " + coverage.strip()))
    meta_props += [("eap:ai_finding_without_a_system", i) for i in unnamed]
    meta_props += [("eap:document_with_unquoted_ai_sentences", f"{u['document']} ({u['sentences']})")
                   for u in unreviewed if isinstance(u, dict) and isinstance(u.get("document"), str)
                   and type(u.get("sentences")) is int]
    metadata = {"tools": {"components": [{"type": "application", "name": "enterprise-ai-platform",
                                          "externalReferences": [{"type": "vcs", "url": REPO}]}]},
                "component": {"type": "application", "bom-ref": "target",
                              "name": status["deal"] if isinstance(status.get("deal"), str) and status["deal"].strip()
                              else "the target company"},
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
