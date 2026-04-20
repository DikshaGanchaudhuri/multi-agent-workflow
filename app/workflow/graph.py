from typing import TypedDict, Optional
from langgraph.graph import StateGraph, END
from app.agents.planner import run_planner
from app.agents.executor import run_executor
from app.agents.reviewer import run_reviewer

class WorkflowState(TypedDict):
    task: str
    context: str
    plan: Optional[list[str]]
    result: Optional[str]
    review: Optional[str]
    approved: Optional[bool]
    error: Optional[str]

def planner_node(state: WorkflowState) -> WorkflowState:
    try:
        plan = run_planner(state["task"], state.get("context", ""))
        return {**state, "plan": plan}
    except Exception as e:
        return {**state, "error": f"Planner failed: {str(e)}"}

def executor_node(state: WorkflowState) -> WorkflowState:
    if state.get("error"):
        return state
    try:
        result = run_executor(state["task"], state["plan"])
        return {**state, "result": result}
    except Exception as e:
        return {**state, "error": f"Executor failed: {str(e)}"}

def reviewer_node(state: WorkflowState) -> WorkflowState:
    if state.get("error"):
        return state
    try:
        review_data = run_reviewer(state["task"], state["result"])
        return {**state, "review": review_data["review"], "approved": review_data["approved"]}
    except Exception as e:
        return {**state, "error": f"Reviewer failed: {str(e)}"}

def should_continue(state: WorkflowState) -> str:
    if state.get("error"):
        return END
    return "continue"

def build_workflow():
    graph = StateGraph(WorkflowState)

    graph.add_node("planner", planner_node)
    graph.add_node("executor", executor_node)
    graph.add_node("reviewer", reviewer_node)

    graph.set_entry_point("planner")
    graph.add_edge("planner", "executor")
    graph.add_edge("executor", "reviewer")
    graph.add_edge("reviewer", END)

    return graph.compile()

workflow = build_workflow()