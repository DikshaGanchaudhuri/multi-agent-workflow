import json
import sqlite3
from typing import Optional
from app.models.schemas import WorkflowResponse, WorkflowStatus

DB_PATH = "workflows.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS workflows (
            id TEXT PRIMARY KEY,
            status TEXT,
            task TEXT,
            plan TEXT,
            result TEXT,
            review TEXT,
            approved INTEGER,
            error TEXT
        )
    """)
    conn.commit()
    conn.close()

def save_workflow(wf: WorkflowResponse):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        INSERT OR REPLACE INTO workflows
        (id, status, task, plan, result, review, approved, error)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        wf.workflow_id,
        wf.status.value,
        wf.task,
        json.dumps(wf.plan) if wf.plan else None,
        wf.result,
        wf.review,
        1 if wf.approved else (0 if wf.approved is False else None),
        wf.error
    ))
    conn.commit()
    conn.close()

def get_workflow(workflow_id: str) -> Optional[WorkflowResponse]:
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute(
        "SELECT * FROM workflows WHERE id = ?", (workflow_id,)
    ).fetchone()
    conn.close()
    if not row:
        return None
    return WorkflowResponse(
        workflow_id=row[0],
        status=WorkflowStatus(row[1]),
        task=row[2],
        plan=json.loads(row[3]) if row[3] else None,
        result=row[4],
        review=row[5],
        approved=bool(row[6]) if row[6] is not None else None,
        error=row[7]
    )

def list_workflows() -> list[WorkflowResponse]:
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT * FROM workflows").fetchall()
    conn.close()
    return [
        WorkflowResponse(
            workflow_id=r[0],
            status=WorkflowStatus(r[1]),
            task=r[2],
            plan=json.loads(r[3]) if r[3] else None,
            result=r[4],
            review=r[5],
            approved=bool(r[6]) if r[6] is not None else None,
            error=r[7]
        )
        for r in rows
    ]