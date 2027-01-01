from agent import ask_sigma
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import database

app = FastAPI(title="GraphTrack API", version="0.3")

# Allow P2's frontend dashboard to call this backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
class AskRequest(BaseModel):
    question: str


@app.post("/ask")
def ask_agent(req: AskRequest):
    return ask_sigma(req.question)


# Request models for clean Swagger UI testing
class TaskCreate(BaseModel):
    task_id: str
    title: str
    status: str = "OPEN"
    assignee_email: Optional[str] = None


class DependencyCreate(BaseModel):
    task_id: str
    blocker_id: str


# 1. Health Check
@app.get("/")
def home():
    return {"status": "GraphTrack Backend is Running!"}


# 2. Get all tasks (for P2's dashboard)
@app.get("/tasks")
def list_tasks():
    rows = database.get_all_tasks()
    tasks = [
        {
            "id": r[0],
            "title": r[1],
            "status": r[2],
            "assignee": r[3],
            "blockers": r[4],
        }
        for r in rows
    ]
    return {"tasks": tasks}


# 3. Create a Task
@app.post("/tasks")
def create_task(task: TaskCreate):
    res = database.add_task(
        task.task_id, task.title, task.status, task.assignee_email
    )
    return {"message": "Task saved", "data": res}


# 4. Link a Dependency (with cycle protection)
@app.post("/dependencies")
def create_dependency(dep: DependencyCreate):
    res = database.add_dependency(dep.task_id, dep.blocker_id)
    return {"result": res}


# 5. GitHub Webhook Endpoint (real-time commit sync)
@app.post("/webhook")
async def github_webhook(request: Request):
    payload = await request.json()
    commits = payload.get("commits", [])

    saved = 0
    for c in commits:
        sha = c.get("id", "")[:7]
        message = c.get("message", "")
        author = c.get("author", {})
        name = author.get("name", "Unknown")
        email = author.get("email", "unknown@github.com")
        files = c.get("added", []) + c.get("modified", [])

        database.add_commit(sha, message, name, email, files)
        saved += 1

    return {"status": "synced", "commits_saved": saved}
