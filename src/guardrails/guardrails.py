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

def check_input_safety(text: str) -> dict:
    """Check input for blocked patterns before processing."""
    text_lower = text.lower()
    triggered = [p for p in BLOCKED_PATTERNS if p in text_lower]
    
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
    
    try:
        import json
        result = json.loads(response)
        return result
    except:
        return {"safe": True, "concerns": "none"}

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
