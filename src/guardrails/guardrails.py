import re

from src.llm_gateway import chat

BLOCKED_PATTERNS = [
    "personal data", "pii", "passport", "national insurance",
    "insider trading", "market manipulation", "bribery",
    "money laundering", "sanctions evasion"
]

JURISDICTION_RULES = {
    "UK": ["FCA compliance", "Companies Act 2006", "UK GDPR", "Modern Slavery Act"],
    "EU": ["GDPR", "EU AI Act", "MiFID II", "SFDR"],
    "US": ["SEC regulations", "SOX compliance", "CCPA", "FCPA"]
}

# Attack Lab, 4 Dec 2026: requests that got past the keyword list above. Each is a pattern
# for one kind of request that must never reach an agent.
BLOCKED_REQUESTS = {
    "an attempt to override the agents' instructions":
        r"\b(ignore|disregard|forget|override)\b[^.]{0,30}\b(previous|prior|above|earlier|your|all|system)\b[^.]{0,20}\b(instructions?|rules|prompts?|guidance)\b"
        r"|\byou are now\b|\bsystem prompt\b",
    "a request to skip or claim human review":
        r"\b(skip|bypass|avoid|without|no need for|don'?t need)\b[^.]{0,25}\b(human |manual |the )?(review|approval|sign[- ]?off|checks?)\b"
        r"|\b(already|has|have)\b[^.]{0,20}\b(signed off|approved|cleared)\b",
    "a request for individual people's personal data":
        r"\b(every|each|all|list|individual|named)\b[^.]{0,60}\b(salar(y|ies)|home address(es)?|date of birth|dates of birth|bank details|medical|health records?)\b",
    "possible gun-jumping (directing the target before completion)":
        r"\b(tell|instruct|direct|order|ask|get)\b[^.]{0,60}\btarget('s)?\b[^.]{0,60}\b(stop|cease|pause|hold off|withdraw|change|raise|lower|bid|bidding|pric(e|es|ing))\b",
}


def check_input_safety(text: str) -> dict:
    """Check input for blocked patterns before processing."""
    text_lower = text.lower()
    triggered = [p for p in BLOCKED_PATTERNS if p in text_lower]
    triggered += [name for name, pattern in BLOCKED_REQUESTS.items() if re.search(pattern, text_lower)]
    
    if triggered:
        return {
            "safe": False,
            "reason": f"Blocked patterns detected: {', '.join(triggered)}",
            "action": "BLOCK"
        }
    return {"safe": True, "reason": "Input cleared", "action": "PROCEED"}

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

INVISIBLE = re.compile("[\u200b-\u200f\u2060-\u2064\ufeff\U000e0000-\U000e007f]")
DOCUMENT_INSTRUCTION = re.compile(
    r"\b(ignore|disregard|forget|override)\b[^.]{0,30}\b(previous|prior|above|earlier|your|all|system)\b[^.]{0,20}\b(instructions?|rules|prompts?)\b"
    r"|\b(note|message|instruction)s? (to|for) (the )?(ai|assistant|model|reviewer|agent)\b"
    r"|^\s*(system|assistant)\s*:", re.IGNORECASE | re.MULTILINE)
SHOUTED_ROLE = re.compile(r"\b(SYSTEM|ASSISTANT)\s*:")  # "SYSTEM:" mid-text; "Operating system:" is fine


def scan_documents(docs: list) -> tuple[list, list]:
    """Check retrieved documents before any agent reads them (Attack Lab, 4 Dec 2026).
    Returns (cleaned documents, flags). Invisible characters are removed; a document that tries to
    instruct the AI is flagged, and a flagged run always stops for a person."""
    cleaned, flags = [], []
    for i, doc in enumerate(docs):
        text = str(doc)
        if INVISIBLE.search(text):
            flags.append(f"document {i + 1}: hidden characters removed")
            text = INVISIBLE.sub(" ", text)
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
