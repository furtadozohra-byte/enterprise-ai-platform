"""Agent identity passes: a short-lived signed pass that says which department agent is asking.

The workflow issues a pass to each department agent for each read; the data room server reads nothing
without a valid one. A pass names the agent, expires after a few minutes and is signed with a key that
only the workflow and the server hold (HMAC-SHA256, from Python's standard library). Change the name or
the expiry and the signature no longer matches.

The key is made fresh for each workflow run, kept in memory and handed to the data room server when it
starts; it is never written to disk or logged. This is a working pattern on one machine, not a cloud
identity service: a company would use its identity provider for the same job. A pass is not single-use:
if one leaked, it could be used again for its own department until it expires. The workflow holds the key,
so a pass stops a caller without the key, not the workflow itself.
"""
import base64
import hashlib
import hmac
import os
import secrets
import time

PASS_SECONDS = 300  # five minutes: long enough for one read, short enough that a leaked pass soon dies


class PassRefused(Exception):
    """No pass, or a pass that is forged, altered, expired or for no known agent."""


def new_key() -> str:
    return secrets.token_urlsafe(32)


def _sign(key: str, body: str) -> str:
    mac = hmac.new(key.encode(), body.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).decode().rstrip("=")


def issue_pass(agent: str, key: str, now: float | None = None, seconds: int = PASS_SECONDS) -> str:
    expires = int((now if now is not None else time.time()) + seconds)
    body = f"{agent}.{expires}.{secrets.token_hex(8)}"
    return f"{body}.{_sign(key, body)}"


def check_pass(token, key: str | None, now: float | None = None) -> str:
    """The agent the pass was issued to, or PassRefused. Every refusal says why."""
    if not key:
        raise PassRefused("this server has no key, so it accepts no pass")
    if not isinstance(token, str) or token.count(".") != 3 or not token.isascii():
        raise PassRefused("no pass, or not a pass")
    agent, expires, nonce, signature = token.split(".")
    if not hmac.compare_digest(signature, _sign(key, f"{agent}.{expires}.{nonce}")):
        raise PassRefused("the pass was not signed with this run's key, or was altered")
    if not (expires.isascii() and expires.isdigit()) or int(expires) < (now if now is not None else time.time()):
        raise PassRefused("the pass has expired")
    return agent


def server_key() -> str | None:
    """The key the data room server was started with (DATA_ROOM_PASS_KEY), if any."""
    return os.getenv("DATA_ROOM_PASS_KEY") or None


def serve_read(agent_pass, document: str = "", key: str | None = None) -> dict:
    """What the data room server does for one request: check the pass, then read only that agent's area.
    Shared by the MCP tool, the tests and the Attack Lab, so all three test the same code."""
    from src.diligence.dataroom import AccessRefused, list_documents, read_document

    try:
        role = check_pass(agent_pass, key if key is not None else server_key())
    except PassRefused as e:
        return {"refused": f"pass refused: {e}"}
    try:
        names = [document] if document else list_documents(role)
        docs, details = {}, {}
        for n in names:
            details[n] = {}
            docs[n] = read_document(role, n, details=details[n])
        # Alongside the text a person would see: each file's fingerprint, any hidden content as evidence for a
        # person, and any file that could not be read safely (src/diligence/file_reader.py).
        return {"role": role, "verified_as": f"{role}_agent", "documents": docs,
                "sha256": {n: d["sha256"] for n, d in details.items()},
                "hidden": {n: d["hidden"] for n, d in details.items() if d["hidden"]},
                "unreadable": {n: d["unreadable"] for n, d in details.items() if d["unreadable"]},
                "ocr": {n: d["ocr"] for n, d in details.items() if d.get("ocr")},
                "notes": {n: d["notes"] for n, d in details.items() if d.get("notes")}}
    except AccessRefused as e:
        return {"role": role, "refused": str(e)}
