import os
from dotenv import load_dotenv
from falkordb import FalkorDB

load_dotenv()

db = FalkorDB(
    host=os.getenv("FALKORDB_HOST"),
    port=int(os.getenv("FALKORDB_PORT")),
    username=os.getenv("FALKORDB_USERNAME", "falkordb"),
    password=os.getenv("FALKORDB_PASSWORD"),
)

graph = db.select_graph("graphtrack")


# 1. Create or update a Person
def add_person(name: str, email: str):
    query = """
    MERGE (p:Person {email: $email})
    SET p.name = $name
    RETURN p.name, p.email
    """
    return graph.query(query, {"name": name, "email": email}).result_set


# 2. Create a Task and assign it to a Person
def add_task(task_id: str, title: str, status: str = "OPEN", assignee_email: str = None):
    query = """
    MERGE (t:Task {id: $task_id})
    SET t.title = $title, t.status = $status
    RETURN t.id, t.title, t.status
    """
    res = graph.query(query, {"task_id": task_id, "title": title, "status": status}).result_set

    if assignee_email:
        assign_query = """
        MATCH (t:Task {id: $task_id}), (p:Person {email: $email})
        MERGE (t)-[:ASSIGNED_TO]->(p)
        """
        graph.query(assign_query, {"task_id": task_id, "email": assignee_email})

    return res


# 3. Link a Task dependency (task_id DEPENDS_ON blocker_id) with cycle check
def add_dependency(task_id: str, blocker_id: str):
    if task_id == blocker_id:
        return {"error": "A task cannot depend on itself."}

    # Prevent circular dependency (if blocker already depends on task)
    check = graph.query(
        "MATCH (b:Task {id: $blocker_id})-[:DEPENDS_ON*]->(t:Task {id: $task_id}) RETURN b",
        {"task_id": task_id, "blocker_id": blocker_id},
    ).result_set
    if check:
        return {"error": "Circular dependency blocked!"}

    query = """
    MATCH (t:Task {id: $task_id}), (b:Task {id: $blocker_id})
    MERGE (t)-[:DEPENDS_ON]->(b)
    RETURN t.id, b.id
    """
    return graph.query(query, {"task_id": task_id, "blocker_id": blocker_id}).result_set


# 4. Save a GitHub Commit + Author + Changed Files
def add_commit(sha: str, message: str, author_name: str, author_email: str, files: list = None):
    query = """
    MERGE (p:Person {email: $email})
    ON CREATE SET p.name = $name
    MERGE (c:Commit {sha: $sha})
    SET c.message = $message
    MERGE (p)-[:AUTHORED]->(c)
    RETURN c.sha
    """
    graph.query(query, {"sha": sha, "message": message, "name": author_name, "email": author_email})

    if files:
        for file_path in files:
            file_query = """
            MATCH (c:Commit {sha: $sha})
            MERGE (f:File {path: $path})
            MERGE (c)-[:CHANGED]->(f)
            """
            graph.query(file_query, {"sha": sha, "path": file_path})


# 5. Get all Tasks and their Blockers
def get_all_tasks():
    query = """
    MATCH (t:Task)
    OPTIONAL MATCH (t)-[:ASSIGNED_TO]->(p:Person)
    OPTIONAL MATCH (t)-[:DEPENDS_ON]->(b:Task)
    RETURN t.id, t.title, t.status, p.name, collect(b.id)
    """
    return graph.query(query).result_set


# Quick test when running `python database.py` directly
if __name__ == "__main__":
    add_person("Srushti Kaware", "srushti@graphtrack.dev")
    add_person("Sharayu Jadhav", "sharayu@graphtrack.dev")
    add_task("T1", "Setup FalkorDB Schema", "DONE", "srushti@graphtrack.dev")
    add_task("T2", "Build FastAPI Backend", "IN_PROGRESS", "srushti@graphtrack.dev")
    add_dependency("T2", "T1")

    print("Current Tasks in Graph:")
    for row in get_all_tasks():
        print(row)
