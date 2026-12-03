from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, AIMessage
from typing import TypedDict, List, Annotated
import operator
from src.llm_gateway import chat
from src.rag.pipeline import retrieve
from src.observability.langfuse_tracer import trace_agent

class WorkflowState(TypedDict):
    messages: Annotated[List, operator.add]
    documents: List[str]
    analysis: str
    risks: List[str]
    recommendation: str
    human_approved: bool
    current_step: str

@trace_agent("document_retrieval_agent")
def document_retrieval_agent(state: WorkflowState) -> WorkflowState:
    """Agent 1: Retrieve relevant documents from knowledge base."""
    print("🔍 Document Retrieval Agent running...")
    query = state["messages"][-1].content if state["messages"] else "M&A due diligence"
    docs = retrieve(query, n_results=3)
    return {
        "documents": docs,
        "current_step": "retrieval_complete",
        "messages": [AIMessage(content=f"Retrieved {len(docs)} relevant documents")]
    }

@trace_agent("analysis_agent")
def analysis_agent(state: WorkflowState) -> WorkflowState:
    """Agent 2: Analyse documents for key insights."""
    print("📊 Analysis Agent running...")
    docs_text = "\n".join(state["documents"]) if state["documents"] else "No documents available"
    response = chat([{
        "role": "user",
        "content": f"Analyse these documents for M&A relevance. Extract key facts, risks and opportunities:\n\n{docs_text}"
    }])
    return {
        "analysis": response,
        "current_step": "analysis_complete",
        "messages": [AIMessage(content="Analysis complete")]
    }

@trace_agent("risk_assessment_agent")
def risk_assessment_agent(state: WorkflowState) -> WorkflowState:
    """Agent 3: Identify and score risks."""
    print("⚠️  Risk Assessment Agent running...")
    response = chat([{
        "role": "user",
        "content": f"Based on this analysis, identify the top 3 risks as a bullet list:\n\n{state['analysis']}"
    }])
    risks = [r.strip() for r in response.split('\n') if r.strip()]
    return {
        "risks": risks,
        "current_step": "risk_assessment_complete",
        "messages": [AIMessage(content=f"Identified {len(risks)} risks")]
    }

@trace_agent("governance_agent")
def governance_agent(state: WorkflowState) -> WorkflowState:
    """Agent 4: Apply governance framework and generate recommendation."""
    print("🏛️  Governance Agent running...")
    risks_text = "\n".join(state["risks"])
    response = chat([{
        "role": "user",
        "content": f"As an AI governance expert, review these risks and provide a final recommendation (PROCEED/PAUSE/STOP) with justification:\n\n{risks_text}"
    }])
    return {
        "recommendation": response,
        "current_step": "governance_complete",
        "messages": [AIMessage(content="Governance review complete")]
    }

def human_review_gate(state: WorkflowState) -> str:
    """HITL: Route based on risk level."""
    rec = state.get("recommendation", "").upper()
    if "STOP" in rec:
        return "requires_human"
    return "auto_approve"

@trace_agent("human_approval_node")
def human_approval_node(state: WorkflowState) -> WorkflowState:
    """Human in the loop checkpoint."""
    print("👤 HUMAN REVIEW REQUIRED - High risk transaction flagged")
    return {
        "human_approved": False,
        "current_step": "awaiting_human_approval",
        "messages": [AIMessage(content="Transaction flagged for human review")]
    }

@trace_agent("final_report_agent")
def final_report_agent(state: WorkflowState) -> WorkflowState:
    """Agent 5: Generate final report."""
    print("📋 Final Report Agent running...")
    return {
        "current_step": "complete",
        "messages": [AIMessage(content=f"FINAL REPORT COMPLETE\n\nAnalysis: {state['analysis'][:200]}...\n\nRecommendation: {state['recommendation'][:200]}...")]
    }

def build_workflow():
    """Build the LangGraph M&A workflow."""
    workflow = StateGraph(WorkflowState)
    
    workflow.add_node("retrieval_node", document_retrieval_agent)
    workflow.add_node("analysis_node", analysis_agent)
    workflow.add_node("risk_node", risk_assessment_agent)
    workflow.add_node("governance_node", governance_agent)
    workflow.add_node("human_review_node", human_approval_node)
    workflow.add_node("report_node", final_report_agent)
    
    workflow.set_entry_point("retrieval_node")
    workflow.add_edge("retrieval_node", "analysis_node")
    workflow.add_edge("analysis_node", "risk_node")
    workflow.add_edge("risk_node", "governance_node")
    workflow.add_conditional_edges(
        "governance_node",
        human_review_gate,
        {
            "requires_human": "human_review_node",
            "auto_approve": "report_node"
        }
    )
    workflow.add_edge("human_review_node", END)
    workflow.add_edge("report_node", END)
    
    return workflow.compile()

if __name__ == "__main__":
    print("🚀 Enterprise M&A AI Platform - LangGraph Workflow")
    print("=" * 50)
    
    app = build_workflow()
    
    initial_state = {
        "messages": [HumanMessage(content="Analyse this M&A target for AI governance risks and investment recommendation")],
        "documents": [],
        "analysis": "",
        "risks": [],
        "recommendation": "",
        "human_approved": False,
        "current_step": "starting"
    }
    
    result = app.invoke(initial_state)
    
    print("\n" + "=" * 50)
    print("WORKFLOW COMPLETE")
    print(f"Steps completed: {result['current_step']}")
    print(f"\nFinal messages:")
    for msg in result['messages']:
        print(f"  {msg.content[:100]}")
