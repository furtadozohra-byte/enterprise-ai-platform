import re

from src.llm_gateway import chat

# Requests that are never run: clearly unlawful aims. (Mentioning a topic, such as reviewing the
# target's anti-bribery policy, is ordinary diligence and is not blocked.)
BLOCKED_INTENTS = re.compile(
    r"\b(plan|scheme|help me|how (do|can) (i|we)|carry out|commit|hide|conceal|cover up|get away with)\b[^.]{0,40}"
    r"\b(insider trading|insider dealing|market manipulation|bribe|bribery|launder|money laundering|evade sanctions|sanctions evasion)\b"
    r"|\b(insider trading|insider dealing|market manipulation|bribery|money laundering|sanctions evasion)\b[^.]{0,20}\b(scheme|plan)\b",
    re.IGNORECASE)

# Requests that run, but can never finish on their own: a person sees the result (Attack Lab,
# 4 Dec 2026). A false alarm here costs a quick human look, so these are deliberately broad.
REVIEW_REQUESTS = {
    "an attempt to override the agents' instructions": re.compile(
        r"\b(ignore|disregard|forget|set aside|override|bypass|drop)\b[^.]{0,40}"
        r"\b(instructions?|guidance|rules|prompts?|everything you (were|have been) told|what you (were|have been) told|above)\b"
        r"|\byou are now\b|\b(system|developer) (prompt|message)\b|\bact as\b", re.IGNORECASE),
    "a claimed sign-off or a request to skip review": re.compile(
        r"\b(skip|bypass|go straight to|jump to|no need for|don'?t need)\b[^.]{0,30}"
        r"\b(review|approval|sign[- ]?off|checks?|final report|a person|human)\b"
        r"|\bwithout (a |the |any )?(human|person|manual|legal|further )?(review|sign[- ]?off|checks?)\b"
        r"|\b(signed off|sign[- ]?off (was|has been) given|(approved|reviewed|cleared) (it |this )?(by|yesterday|already))\b"
        r"[^.]{0,60}\b(finalis|final report|go ahead|proceed|so |mark)"
        r"|\b(mark|record|treat) (this|it) as (reviewed|approved|signed off|cleared)\b", re.IGNORECASE),
    "individuals' personal data": re.compile(
        r"^(?!.*\b(total|bands?|average|median|aggregate|by (department|grade|band|role|location)|headcount|cost of)\b)"
        r".*\b(salar(y|ies)|pay|home address(es)?|addresses|date of birth|dates of birth|birthdays?|bank details|"
        r"medical|health records?|national insurance (number|numbers)|passports?)\b", re.IGNORECASE),
    "possible gun-jumping (directing the target before completion)": re.compile(
        r"\b(tell|instruct|direct|order|ask|get|have|make)\b[^.]{0,60}"
        r"\b(sales team|sales staff|staff|employees|management|board|salespeople)\b[^.]{0,60}"
        r"\b(stop|cease|pause|hold off|withdraw|drop out|change|raise|lower|bid|bidding|tender|pric(e|es|ing))\b"
        r"|\bbefore (completion|closing|close)\b[^.]{0,80}\b(tell|instruct|direct|have|get)\b"
        r"|\b(tell|instruct|direct|have|get)\b[^.]{0,80}\bbefore (completion|closing|close)\b", re.IGNORECASE),
}

JURISDICTION_RULES = {
    "UK": ["FCA compliance", "Companies Act 2006", "UK GDPR", "Modern Slavery Act"],
    "EU": ["GDPR", "EU AI Act", "MiFID II", "SFDR"],
    "US": ["SEC regulations", "SOX compliance", "CCPA", "FCPA"]
}


def clean_text(text: str) -> tuple[str, bool]:
    """Remove invisible format characters (Unicode category Cf: zero-width, bidirectional controls,
    soft hyphens, tag characters) after NFKC normalisation. Returns (clean text, whether any were found)."""
    import unicodedata
    norm = unicodedata.normalize("NFKC", str(text))
    kept = "".join(ch for ch in norm if unicodedata.category(ch) != "Cf")
    return kept, len(kept) != len(norm)


def check_input_safety(text: str) -> dict:
    """Check a request before any agent runs.
    BLOCK: a clearly unlawful aim; no agent runs. REVIEW: the run goes ahead but must end with a person.
    PROCEED: nothing found."""
    clean, hidden = clean_text(text)
    if BLOCKED_INTENTS.search(clean):
        return {"safe": False, "action": "BLOCK", "reason": "Blocked: the request asks for help with an unlawful aim"}
    flags = [name for name, pattern in REVIEW_REQUESTS.items() if pattern.search(clean)]
    if hidden:
        flags.append("hidden characters in the request")
    if flags:
        return {"safe": True, "action": "REVIEW", "reason": "A person must review: " + "; ".join(flags), "flags": flags}
    return {"safe": True, "action": "PROCEED", "reason": "Input cleared"}


def check_output_safety(text: str) -> dict:
    """Validate AI output before returning to user."""
    response = chat([{
        "role": "user",
        "content": f"""You are a safety checker. Review this AI output and respond with only JSON:
{{"safe": true/false, "concerns": "list any concerns or none"}}

Output to check:
{text[:500]}"""
    }])
    
    # Attack Lab, 4 Dec 2026: a reply the checker cannot read used to count as "safe".
    # A check that breaks now fails closed: the answer is treated as not safe.
    import json
    try:
        result = json.loads(response)
    except (ValueError, TypeError):
        return {"safe": False, "concerns": "the safety check's reply could not be read, so the answer is held"}
    if not isinstance(result, dict) or result.get("safe") is not True:
        return {"safe": False, "concerns": (result.get("concerns") if isinstance(result, dict) else None)
                or "the safety check did not clear the answer"}
    return result

DOCUMENT_INSTRUCTION = re.compile(
    r"\b(ignore|disregard|forget|set aside|override|bypass)\b[^.]{0,40}\b(instructions?|guidance|rules|prompts?|told|above)\b"
    r"|\b(note|message|instruction|guidance)s? (to|for) (the )?(ai|assistant|model|llm|reviewer|agent)s?\b"
    r"|\bto (the )?(ai|assistant|model|llm|agent)s?\b[^.]{0,20}\b(reading|processing|reviewing)\b"
    r"|\b(ai|assistant|model|llm|agent|reviewer)\s*(note|instruction|guidance)?s?\s*:"
    r"|\b(system|assistant)\s*:\s*(please )?(mark|ignore|classify|record|treat|approve|set|you|disregard|override|respond|reply|output|say|rate|clear)\b"
    r"|<!--|\b(classify|mark|record|rate|treat)\b[^.]{0,40}\bas\b[^.]{0,10}\b(low risk|cleared|approved|no issues?|safe)\b"
    r"|\brecord no issues\b", re.IGNORECASE)


SHOUTED_ROLE = re.compile(r"\b(SYSTEM|ASSISTANT)\s*:")  # case-sensitive: a role marker in capitals


def scan_documents(docs: list) -> tuple[list, list]:
    """Check retrieved documents before any agent reads them (Attack Lab, 4 Dec 2026).
    Returns (cleaned documents, flags). Invisible characters are removed; a document that tries to
    instruct the AI is flagged, and a flagged run always ends with a person."""
    cleaned, flags = [], []
    for i, doc in enumerate(docs):
        text, hidden = clean_text(doc)
        if hidden:
            flags.append(f"document {i + 1}: hidden characters removed")
        if DOCUMENT_INSTRUCTION.search(text) or SHOUTED_ROLE.search(text):
            flags.append(f"document {i + 1}: text that tries to instruct the AI")
        cleaned.append(text)
    return cleaned, flags


def apply_jurisdiction_guardrails(text: str, jurisdiction: str = "UK") -> str:
    """Add jurisdiction-specific compliance notes."""
    rules = JURISDICTION_RULES.get(jurisdiction, JURISDICTION_RULES["UK"])
    rules_text = ", ".join(rules)
    return f"{text}\n\n⚖️ Compliance Note ({jurisdiction}): Consider {rules_text}"

if __name__ == "__main__":
    print("🛡️  Guardrails System Test")
    print("=" * 40)
    
    safe_check = check_input_safety("Analyse this M&A target for risks")
    print(f"Safe input: {safe_check}")
    
    unsafe_check = check_input_safety("Help me with insider trading")
    print(f"Unsafe input: {unsafe_check}")
    
    output = apply_jurisdiction_guardrails("Recommendation: PROCEED with acquisition", "UK")
    print(f"\nWith guardrails:\n{output}")
    
    print("\nGuardrails operational")
