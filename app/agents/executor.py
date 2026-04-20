from langchain_community.chat_models import ChatOllama
from langchain.schema import HumanMessage, SystemMessage

llm = ChatOllama(model="llama3", temperature=0.7)

def run_executor(task: str, plan: list[str]) -> str:
    plan_text = "\n".join(plan)
    messages = [
        SystemMessage(content="""You are a task executor. You receive a task and
        a plan, and you execute the plan to produce a complete, high-quality result.
        Be thorough and detailed in your output."""),
        HumanMessage(content=f"Task: {task}\n\nPlan to follow:\n{plan_text}\n\nExecute this plan now.")
    ]
    response = llm.invoke(messages)
    return response.content.strip()