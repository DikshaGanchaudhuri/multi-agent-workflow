from langchain_community.chat_models import ChatOllama
from langchain_community.tools import DuckDuckGoSearchRun
from langchain.schema import HumanMessage, SystemMessage

llm = ChatOllama(model="llama3", temperature=0.7)
search_tool = DuckDuckGoSearchRun()

def run_executor(task: str, plan: list[str], reviewer_feedback: str = None) -> str:
    plan_text = "\n".join(plan)

    # If a previous attempt was rejected, tell the executor what to fix
    feedback_section = ""
    if reviewer_feedback:
        feedback_section = (
            f"\n\nIMPORTANT: A previous attempt at this task was rejected. "
            f"Reviewer feedback:\n{reviewer_feedback}\n"
            f"You must address this feedback in your response."
        )

    # Use search tool for tasks that need current or factual information
    search_context = ""
    research_keywords = ["research", "find", "search", "latest", "current", "news", "what is", "who is"]
    if any(word in task.lower() for word in research_keywords):
        try:
            search_results = search_tool.run(task[:120])
            search_context = f"\n\nWeb search results for additional context:\n{search_results[:600]}"
        except Exception:
            pass  # Search failing should never block execution

    messages = [
        SystemMessage(content="""You are a task executor. You receive a task and a plan,
        and you execute the plan to produce a complete, high-quality result.
        Be thorough and detailed in your output."""),
        HumanMessage(content=(
            f"Task: {task}\n\n"
            f"Plan to follow:\n{plan_text}"
            f"{search_context}"
            f"{feedback_section}"
            f"\n\nExecute this plan now."
        ))
    ]
    response = llm.invoke(messages)
    return response.content.strip()