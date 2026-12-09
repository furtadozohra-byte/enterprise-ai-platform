"""Durable runs: every step saved to SQLite, a pause for human sign-off that holds no compute, and resume after a
crash (9 Dec 2026). LangGraph's own checkpointer (langgraph-checkpoint-sqlite), as in LangChain's "persistent
agents" (8 Dec 2026): progress is kept outside the process, so a run picks up where it stopped.

  python -m src.diligence.durable start   --thread deal-001 --question "Review this target"
  python -m src.diligence.durable status  --thread deal-001
  python -m src.diligence.durable resume  --thread deal-001            # after a crash: carries on from the last step
  python -m src.diligence.durable sign-off --thread deal-001 --decision approved --by "Deal lead" \\
      --reason "Findings reviewed with legal and finance leads"

The database holds everything the run held, documents included: keep it as confidential as the data room, outside
the repository (runs.sqlite is ignored by git)."""
import argparse
import json
import sqlite3

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver

from src.workflows.ma_workflow_mcp import build_mcp_workflow

DB = "runs.sqlite"


def _app(db: str):
    # one command at a time per database (the CLI): the connection is not shared between threads
    saver = SqliteSaver(sqlite3.connect(db, check_same_thread=False))
    return build_mcp_workflow(checkpointer=saver)


def _config(thread: str) -> dict:
    return {"configurable": {"thread_id": thread}}


def start(thread: str, state: dict, db: str = DB) -> dict:
    """Runs until the pause before sign-off (or until it fails), saving every step. A thread is used once."""
    app = _app(db)
    if app.get_state(_config(thread)).values:
        raise ValueError("this thread already holds a run: use resume, status or sign-off, or a new thread")
    app.invoke(state, _config(thread))
    return status(thread, db)


def resume(thread: str, db: str = DB) -> dict:
    """Carries on from the last saved step, without repeating finished steps (a step that failed runs again whole).
    A run paused for sign-off is not resumed: only a person's sign-off moves it on."""
    app = _app(db)
    snap = app.get_state(_config(thread))
    if "signoff_node" in (snap.next or ()):
        raise ValueError("this run is paused for sign-off: use sign-off")
    if not snap.next:
        raise ValueError("this run has nothing left to resume")
    app.invoke(None, _config(thread))
    return status(thread, db)


def sign_off(thread: str, decision: str, by: str, reason: str, db: str = DB) -> dict:
    """A person's sign-off, given only to a run that is paused for it, then recorded by the workflow's own step."""
    app = _app(db)
    snap = app.get_state(_config(thread))
    if "signoff_node" not in (snap.next or ()):
        raise ValueError("this run is not waiting for sign-off")
    app.update_state(_config(thread), {"signoff": {"decision": decision, "by": by, "reason": reason}})
    app.invoke(None, _config(thread))
    return status(thread, db)


def status(thread: str, db: str = DB) -> dict:
    snap = _app(db).get_state(_config(thread))
    v = snap.values or {}
    return {"thread": thread, "next": list(snap.next or ()), "current_step": v.get("current_step"),
            "review_priority": v.get("review_priority"), "human_approved": v.get("human_approved"),
            "signoff": v.get("signoff"), "security_flags": len(v.get("security_flags") or [])}


def _initial(question: str) -> dict:
    return {"messages": [HumanMessage(content=question)], "documents": [], "analysis": "", "risks": [],
            "recommendation": "", "human_approved": False, "current_step": "starting", "mcp_tool_calls": [],
            "data_room": True}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("command", choices=["start", "status", "resume", "sign-off"])
    p.add_argument("--thread", required=True)
    p.add_argument("--db", default=DB)
    p.add_argument("--question", default="Review this target for the buyer")
    p.add_argument("--decision", choices=["approved", "sent back"])
    p.add_argument("--by")
    p.add_argument("--reason")
    a = p.parse_args(argv)
    if a.command == "start":
        out = start(a.thread, _initial(a.question), a.db)
    elif a.command == "resume":
        out = resume(a.thread, a.db)
    elif a.command == "sign-off":
        out = sign_off(a.thread, a.decision, a.by or "", a.reason or "", a.db)
    else:
        out = status(a.thread, a.db)
    print(json.dumps(out, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
