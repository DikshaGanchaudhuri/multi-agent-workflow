# Multi-Agent Workflow System

> An orchestration API that decomposes arbitrary tasks into a structured pipeline of specialized LLM agents — planner, executor, and reviewer — running fully locally with no external API dependencies.

---

## Overview

Most LLM applications hand a single prompt to a single model and hope for the best. This project takes a different approach: it breaks task execution into discrete, auditable stages, each handled by an agent with a focused role and a tightly scoped system prompt.

The result is a backend that handles complex, open-ended tasks with significantly higher reliability than single-shot prompting — and exposes the entire pipeline through a clean REST API.

**What happens when you submit a task:**

1. The **Planner** receives the raw task and produces a structured, step-by-step execution plan
2. The **Executor** works through that plan and produces a complete output
3. The **Reviewer** independently evaluates whether the output actually satisfies the original task, returning a structured pass/fail verdict with written feedback
4. The full workflow state — plan, result, review, approval status — is persisted and retrievable by ID

All inference runs locally via [Ollama](https://ollama.com) (Llama 3).

---

## User Interface

The system includes a lightweight browser-based UI for interacting with the workflow in real time.

- Submit tasks directly from the browser  
- View planner output as structured steps  
- Watch execution stream token-by-token  
- See final review and approval status  

Access it at:

http://localhost:8000/ui

---

## Tech Stack

| Layer | Technology |
|---|---|
| API framework | FastAPI |
| Agent orchestration | LangGraph |
| LLM runtime | Ollama (Llama 3) |
| LLM integration | LangChain Community |
| State persistence | SQLite |
| Data validation | Pydantic v2 |
| Server | Uvicorn |
| Real-time communication | WebSockets |

---

## Architecture

```
Client
  │
  ▼
FastAPI (REST + WebSocket server)  ────────────────────┐
  │                                                    │
  ▼                                                    ▼
LangGraph Workflow                                   SQLite
  │                                              (workflow state)
  ├──▶ Planner agent   →  structured step plan
  │
  ├──▶ Executor agent  →  full task output
  │
  └──▶ Reviewer agent  →  approval + feedback
```

The orchestration graph is built with LangGraph's `StateGraph`. Each node receives the full workflow state, performs its work, and returns an updated state. If any node encounters a failure, the error is captured in state and propagated cleanly to the API response — no uncaught exceptions reaching the client.

---

## Real-Time Execution

The system uses WebSockets to stream execution events to the UI in real time:

- Stage updates (planner → executor → reviewer)  
- Structured plan output  
- Token-level streaming during execution  
- Final review and approval

### Demo

▶️<a href= "https://drive.google.com/file/d/1tNwfxAOQ7zQAV3BYBKLERIS-iJCoh3Il/view?usp=drive_link"> Watch here </a>

Example event flow:

```json
{ "type": "status", "stage": "planner" }
{ "type": "plan", "data": [...] }
{ "type": "token", "data": "partial output..." }
{ "type": "complete", "approved": true }
```

---

## Getting Started

### Prerequisites

- Python 3.10+
- [Ollama](https://ollama.com) installed and running

### 1. Pull the model

```bash
ollama pull llama3
```

Leave Ollama running in the background before starting the server.

### 2. Clone and install

```bash
git clone repo_url
cd multi-agent-workflow

python -m venv venv
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Start the server

```bash
uvicorn app.main:app --reload
```

The API will be live at `http://localhost:8000`.

---

## API Reference

### `POST /workflow/run`

Submit a task and run it through the full agent pipeline synchronously.

**Request body:**
```json
{
  "task": "Write a concise technical explanation of how transformer attention works",
  "context": "Target audience is a software engineer with no ML background"
}
```

**Response:**
```json
{
  "workflow_id": "...",
  "status": "completed",
  "task": "Write a concise technical explanation of how transformer attention works",
  "plan": [
    "1. Define the problem attention solves",
    "2. Explain query, key, and value vectors intuitively",
    "3. Describe the scaled dot-product calculation",
    "4. Explain how outputs are weighted and combined",
    "5. Summarise why this is powerful"
  ],
  "result": "...",
  "review": "The explanation is accurate, well-structured, and appropriate for the stated audience. Covers all key concepts without unnecessary jargon.",
  "approved": true,
  "error": null
}
```

---

### `GET /workflow/{workflow_id}`

Retrieve the full state of a previously run workflow by its ID.

```bash
curl http://localhost:8000/workflow/...
```

---

### `GET /workflows`

List all workflows that have been run, including their status and results.

```bash
curl http://localhost:8000/workflows
```

---

### Workflow status values

| Status | Meaning |
|---|---|
| `pending` | Workflow created, not yet started |
| `running` | Agents are actively processing |
| `completed` | All three agents finished without error |
| `failed` | One or more agents encountered an unrecoverable error |
| GET | /ui | Browser-based workflow interface |
| WS  | /workflow/stream | Real-time token streaming via WebSocket |

---

## Project Structure

```
multi-agent-workflow/
├── app/
│   ├── agents/
│   │   ├── planner.py 
│   │   ├── executor.py 
│   │   └── reviewer.py
│   ├── workflow/
│   │   └── graph.py
│   ├── models/
│   │   └── schemas.py
│   ├── storage/
│   │   └── database.py
│   └── main.py
├── frontend/
│   ├── index.html
├── requirements.txt
└── README.md
```

---

## Design Decisions

**Why LangGraph over a simple sequential function call?**
LangGraph makes the workflow a first-class stateful object. Each node transition is explicit, state mutations are traceable, and the graph can be extended to include conditional routing (e.g. retry execution if the reviewer rejects the output) without rewriting the control flow logic.

**Why a separate reviewer agent?**
Self-evaluation by the same model that produced an output is unreliable — the model tends to approve its own work regardless of quality. A reviewer with a separate, skeptical system prompt and no visibility into how the output was produced provides a more honest quality signal.

**Why SQLite?**
This project is scoped as a portfolio demonstration, not a production service. SQLite requires zero infrastructure, keeps the setup to a single `pip install`, and is more than adequate for local or low-volume use. Swapping it for PostgreSQL would require changes to `database.py` only.