from langchain_community.chat_models import ChatOllama
from langchain.schema import HumanMessage, SystemMessage
import json

llm = ChatOllama(model="llama3", temperature=0.2)

def run_reviewer(task: str, result: str) -> dict:
    messages = [
        SystemMessage(content="""You are a quality reviewer. Evaluate if the result
        fully completes the original task. Respond in this exact JSON format:
        {
          "approved": true or false,
          "review": "your feedback here"
        }"""),
        HumanMessage(content=f"Original task: {task}\n\nResult to review:\n{result}")
    ]
    response = llm.invoke(messages)
    try:
        content = response.content.strip()
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        data = json.loads(content)
        return {"approved": data.get("approved", False), "review": data.get("review", "")}
    except Exception:
        return {"approved": False, "review": "Could not parse reviewer response."}