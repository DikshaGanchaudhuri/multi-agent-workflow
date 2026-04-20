import uuid
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from app.models.schemas import WorkflowRequest, WorkflowResponse, WorkflowStatus
from app.storage.database import init_db, save_workflow, get_workflow, list_workflows
from app.workflow.graph import workflow

app = FastAPI(
    title="Multi-Agent Workflow System",
    description="Orchestrate Planner, Executor, and Reviewer agents to complete tasks.",
    version="1.0.0"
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

@app.get("/")
def root():
    return {"message": "Multi-Agent Workflow API is running"}

@app.post("/workflow/run", response_model=WorkflowResponse)
def run_workflow(request: WorkflowRequest):
    workflow_id = str(uuid.uuid4())

    pending = WorkflowResponse(
        workflow_id=workflow_id,
        status=WorkflowStatus.PENDING,
        task=request.task
    )
    save_workflow(pending)

    try:
        initial_state = {
            "task": request.task,
            "context": request.context or "",
            "plan": None,
            "result": None,
            "review": None,
            "approved": None,
            "error": None
        }

        final_state = workflow.invoke(initial_state)

        if final_state.get("error"):
            result = WorkflowResponse(
                workflow_id=workflow_id,
                status=WorkflowStatus.FAILED,
                task=request.task,
                error=final_state["error"]
            )
        else:
            result = WorkflowResponse(
                workflow_id=workflow_id,
                status=WorkflowStatus.COMPLETED,
                task=request.task,
                plan=final_state.get("plan"),
                result=final_state.get("result"),
                review=final_state.get("review"),
                approved=final_state.get("approved")
            )

        save_workflow(result)
        return result

    except Exception as e:
        failed = WorkflowResponse(
            workflow_id=workflow_id,
            status=WorkflowStatus.FAILED,
            task=request.task,
            error=str(e)
        )
        save_workflow(failed)
        return failed

@app.get("/workflow/{workflow_id}", response_model=WorkflowResponse)
def get_workflow_status(workflow_id: str):
    wf = get_workflow(workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return wf

@app.get("/workflows", response_model=list[WorkflowResponse])
def get_all_workflows():
    return list_workflows()