import uuid
import asyncio
from fastapi import FastAPI, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from fastapi.responses import HTMLResponse
from pathlib import Path
from app.models.schemas import WorkflowRequest, WorkflowResponse, WorkflowStatus
from app.storage.database import init_db, save_workflow, get_workflow, list_workflows
from app.workflow.graph import workflow
from app.agents.planner import run_planner
from app.agents.reviewer import run_reviewer

app = FastAPI(
    title="Multi-Agent Workflow System",
    description="Orchestrate Planner, Executor, and Reviewer agents to complete tasks.",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def startup():
    init_db()

@app.get("/ui")
def serve_ui():
    file_path = Path(__file__).resolve().parent.parent / "frontend" / "index.html"
    
    html_content = file_path.read_text(encoding="utf-8")
    
    return HTMLResponse(content=html_content, status_code=200)

@app.get("/")
def root():
    return {"message": "Multi-Agent Workflow API v2.0 — visit /ui for the interface, /docs for API reference"}

def _run_workflow_sync(workflow_id: str, task: str, context: str):
    """Runs in a background thread. Saves status updates to the database."""
    running = WorkflowResponse(
        workflow_id=workflow_id,
        status=WorkflowStatus.RUNNING,
        task=task
    )
    save_workflow(running)

    try:
        initial_state = {
            "task": task,
            "context": context,
            "plan": None,
            "result": None,
            "review": None,
            "approved": None,
            "retry_count": 0,
            "reviewer_feedback": None,
            "error": None
        }

        final_state = workflow.invoke(initial_state)

        if final_state.get("error"):
            outcome = WorkflowResponse(
                workflow_id=workflow_id,
                status=WorkflowStatus.FAILED,
                task=task,
                error=final_state["error"]
            )
        else:
            outcome = WorkflowResponse(
                workflow_id=workflow_id,
                status=WorkflowStatus.COMPLETED,
                task=task,
                plan=final_state.get("plan"),
                result=final_state.get("result"),
                review=final_state.get("review"),
                approved=final_state.get("approved"),
                retry_count=final_state.get("retry_count", 0)
            )

        save_workflow(outcome)

    except Exception as e:
        save_workflow(WorkflowResponse(
            workflow_id=workflow_id,
            status=WorkflowStatus.FAILED,
            task=task,
            error=str(e)
        ))

@app.post("/workflow/run", response_model=WorkflowResponse)
def run_workflow(request: WorkflowRequest, background_tasks: BackgroundTasks):
    """Submit a task. Returns immediately with a workflow_id. Poll GET /workflow/{id} for results."""
    workflow_id = str(uuid.uuid4())

    pending = WorkflowResponse(
        workflow_id=workflow_id,
        status=WorkflowStatus.PENDING,
        task=request.task
    )
    save_workflow(pending)

    background_tasks.add_task(
        _run_workflow_sync,
        workflow_id,
        request.task,
        request.context or ""
    )

    return pending


@app.get("/workflow/{workflow_id}", response_model=WorkflowResponse)
def get_workflow_status(workflow_id: str):
    """Poll this endpoint to check if a workflow has completed."""
    wf = get_workflow(workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return wf


@app.get("/workflows", response_model=list[WorkflowResponse])
def get_all_workflows():
    return list_workflows()

@app.websocket("/workflow/stream")
async def stream_workflow(websocket: WebSocket):
    """
    Connect, send {"task": "...", "context": "..."} as JSON.
    Receives a stream of events: status updates, the plan, tokens, and the final review.
    """
    await websocket.accept()
    try:
        data = await websocket.receive_json()
        task = data.get("task", "").strip()
        context = data.get("context", "")

        if not task:
            await websocket.send_json({"type": "error", "message": "task is required"})
            return

        # ── Stage 1: Plan ──
        await websocket.send_json({"type": "status", "stage": "planner", "message": "Planning task..."})
        loop = asyncio.get_event_loop()
        plan = await loop.run_in_executor(None, run_planner, task, context)
        await websocket.send_json({"type": "plan", "data": plan})

        # ── Stage 2: Execute (streaming tokens) ──
        await websocket.send_json({"type": "status", "stage": "executor", "message": "Executing plan..."})

        from langchain_community.chat_models import ChatOllama
        from langchain_community.tools import DuckDuckGoSearchRun
        from langchain.schema import HumanMessage, SystemMessage

        plan_text = "\n".join(plan)
        search_context = ""
        research_keywords = ["research", "find", "search", "latest", "current", "news"]
        if any(w in task.lower() for w in research_keywords):
            try:
                results = await loop.run_in_executor(None, DuckDuckGoSearchRun().run, task[:120])
                search_context = f"\n\nSearch context:\n{results[:500]}"
            except Exception:
                pass

        llm = ChatOllama(model="llama3", temperature=0.7)
        messages = [
            SystemMessage(content="You are a task executor. Execute the plan thoroughly."),
            HumanMessage(content=f"Task: {task}\n\nPlan:\n{plan_text}{search_context}\n\nExecute now.")
        ]

        full_result = ""
        async for chunk in llm.astream(messages):
            token = chunk.content
            if token:
                full_result += token
                await websocket.send_json({"type": "token", "data": token})

        # ── Stage 3: Review ──
        await websocket.send_json({"type": "status", "stage": "reviewer", "message": "Reviewing output..."})
        review_data = await loop.run_in_executor(None, run_reviewer, task, full_result)

        await websocket.send_json({
            "type": "complete",
            "result": full_result,
            "review": review_data["review"],
            "approved": review_data["approved"]
        })

    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass