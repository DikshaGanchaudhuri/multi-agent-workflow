from langchain_community.chat_models import ChatOllama
from langchain.schema import HumanMessage, SystemMessage

llm = ChatOllama(model="llama3", temperature=0.3)

def run_planner(task: str, context: str = "") -> list[str]:
    messages = [
        SystemMessage(content="""You are a task planner. Break the given task into
        3-5 clear, actionable steps. Return ONLY a numbered list, one step per line.
        Example:
        1. Research the topic
        2. Write an outline
        3. Draft the content"""),
        HumanMessage(content=f"Task: {task}\nContext: {context}")
    ]
    response = llm.invoke(messages)
    lines = response.content.strip().split("\n")
    steps = [line.strip() for line in lines if line.strip()]
    return steps