import os
from dotenv import load_dotenv
from openai import OpenAI
import database

load_dotenv(override=True)

client = OpenAI(
    base_url="https://api.groq.com/openai/v1",
    api_key=os.getenv("GROQ_API_KEY", "").strip(),
)

# Current free-tier model on Groq ($0, no card required)
MODEL = "openai/gpt-oss-120b"

SCHEMA = """
Nodes:
- Person(name, email)
- Task(id, title, status)
- Commit(sha, message)
- File(path)

Relationships:
- (:Task)-[:ASSIGNED_TO]->(:Person)
- (:Task)-[:DEPENDS_ON]->(:Task)
- (:Person)-[:AUTHORED]->(:Commit)
- (:Commit)-[:CHANGED]->(:File)
"""


def ask_llm(prompt: str) -> str:
    res = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    return res.choices[0].message.content.strip()


def ask_sigma(question: str):
    # Step 1: Convert English question -> Cypher query
    cypher_prompt = f"""
    You are a FalkorDB Cypher expert. Convert the user's question into a single valid Cypher query using ONLY this schema:
    {SCHEMA}

    Rules:
    - Return ONLY the raw Cypher query (no markdown, no backticks, no explanation).
    - Use read-only queries (MATCH / OPTIONAL MATCH / RETURN).

    Question: {question}
    """
    cypher = ask_llm(cypher_prompt).replace("```cypher", "").replace("```", "").strip()

    # Step 2: Run the Cypher query on FalkorDB
    try:
        rows = database.graph.query(cypher).result_set
    except Exception as e:
        return {"question": question, "cypher": cypher, "error": str(e)}

    # Step 3: Turn raw graph results into a clean human answer
    answer_prompt = f"""
    Question: {question}
    Database Result: {rows}
    Give a concise, clear 1-2 sentence answer based strictly on the database result.
    """
    answer = ask_llm(answer_prompt)

    return {"question": question, "cypher": cypher, "raw_data": rows, "answer": answer}


if __name__ == "__main__":
    print(ask_sigma("What task is blocking T2?"))
    print(ask_sigma("Who authored the latest commits?"))
