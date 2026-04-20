from typing import TypedDict, Optional
from langgraph.graph import StateGraph, END
from app.agents.planner import run_planner
from app.agents.executor import run_executor
from app.agents.reviewer import run_reviewer

MAX_RETRIES = 2  # Executor gets at most 2 extra attempts after the first

class WorkflowState(TypedDict):
    task: str
    context: str
    plan: Optional[list[str]]
    result: Optional[str]
    review: Optional[str]
    approved: Optional[bool]
    retry_count: int
    reviewer_feedback: Optional[str]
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
        result = run_executor(
            state["task"],
            state["plan"],
            reviewer_feedback=state.get("reviewer_feedback")
        )
        return {**state, "result": result}
    except Exception as e:
        return {**state, "error": f"Executor failed: {str(e)}"}

def reviewer_node(state: WorkflowState) -> WorkflowState:
    if state.get("error"):
        return state
    try:
        review_data = run_reviewer(state["task"], state["result"])
        return {
            **state,
            "review": review_data["review"],
            "approved": review_data["approved"],
            "reviewer_feedback": review_data["review"],  # Pass feedback to executor on retry
        }
    except Exception as e:
        return {**state, "error": f"Reviewer failed: {str(e)}"}

def increment_retry(state: WorkflowState) -> WorkflowState:
    return {**state, "retry_count": state.get("retry_count", 0) + 1}

def route_after_review(state: WorkflowState) -> str:
    """Decide what happens after the reviewer runs."""
    if state.get("error"):
        return "end"
    if state.get("approved"):
        return "end"
    if state.get("retry_count", 0) >= MAX_RETRIES:
        return "end"  # Give up after MAX_RETRIES, return best attempt
    return "retry"

def build_workflow():
    graph = StateGraph(WorkflowState)

    graph.add_node("planner", planner_node)
    graph.add_node("executor", executor_node)
    graph.add_node("reviewer", reviewer_node)
    graph.add_node("increment_retry", increment_retry)

    graph.set_entry_point("planner")
    graph.add_edge("planner", "executor")
    graph.add_edge("executor", "reviewer")
    graph.add_conditional_edges(
        "reviewer",
        route_after_review,
        {"retry": "increment_retry", "end": END}
    )
    graph.add_edge("increment_retry", "executor")

    return graph.compile()

workflow = build_workflow()