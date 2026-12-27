import os, json, sys, asyncio, hashlib, re
from pathlib import Path
from typing import TypedDict
import httpx, chromadb
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from fastapi import FastAPI, Path as Id
from langgraph.graph import StateGraph, START, END
from langchain_core.documents import Document

ROOT = Path(__file__).parent.resolve()
api = FastAPI(title="RecoverIQ advisory agent")
review = "ESCALATE_HUMAN"

def embed(text: str) -> list[float]:
    # Transparent lexical hashing, no remote model download.
    v = [0.0]*512
    for word in re.findall(r'\w+', text.lower()):
        v[int(hashlib.sha256(word.encode()).hexdigest(),16)%512] += 1
    return v

from knowledge import Knowledge
kb=Knowledge()
if os.getenv("EMBED_MODEL"):
    from semantic import Encoder
    embed=Encoder(os.environ["EMBED_MODEL"]).encode

db = chromadb.EphemeralClient().get_or_create_collection("policies",embedding_function=None)
seen=set()
for chunk in (ROOT/"policies.txt").read_text().strip().split("\n\n"):
    key, action, reason = chunk.split(" | ")
    if key in seen or kb.actions.get(key)!=action:
        raise ValueError("Policy and ontology conflict: "+key)
    seen.add(key)
    doc = Document(page_content=reason,metadata={"action":action})
    db.upsert(ids=[key], embeddings=[embed((key+" ")*5+reason)],
              documents=[doc.page_content],metadatas=[doc.metadata])

if seen!=set(kb.actions): raise ValueError("Missing policy")

class State(TypedDict, total=False):
    case_id: int
    case: dict
    policy: dict
    result: dict

def answer(action: str, reason: str, source: str="guard") -> dict:
    return {"result":dict(action=action,reason=reason,source=source,advisory_only=True)}

async def fetch(s: State) -> dict:
    params = StdioServerParameters(command=sys.executable,args=[str(ROOT/"server.py")],
        env={k:v for k,v in os.environ.items() if k in ("RECOVERY_URL","RECOVERY_TOKEN","TOKEN_URL","CLIENT_ID","CLIENT_SECRET","CLIENT_SCOPE")})
    try:
        async with asyncio.timeout(25), stdio_client(params) as (reader,writer):
            async with ClientSession(reader,writer) as client:
                await client.initialize()
                out = await client.call_tool("lookup",{"case_id":s["case_id"]})
                if out.isError:
                    return answer(review,"Tool returned an error")
                return {"case":json.loads(out.content[0].text)}
    except Exception:
        return answer(review,"Case lookup unavailable")

def guard(s: State) -> dict:
    c = s["case"]
    if c.get("status") in ("STOPPED","RECOVERED","FAILED") or c.get("failureCategory")=="MANDATE_CANCELLED":
        return answer("STOP","Closed case or cancelled mandate")
    if c.get("status")!="OPEN" or c.get("riskLevel") not in ("LOW","MEDIUM"):
        return answer(review,"Missing case, non-open status or elevated risk")
    return {}

def retrieve(s: State) -> dict:
    key = s["case"].get("failureCategory")
    if key not in kb.actions:
        return answer(review,"Missing category")
    rows = db.query(query_embeddings=[embed(key)],n_results=1)
    if rows["ids"][0] != [key] or rows["metadatas"][0][0]["action"]!=kb.actions[key]:
        return answer(review,"No matching policy")
    return {"policy":dict(id=key,action=rows["metadatas"][0][0]["action"],reason=rows["documents"][0][0])}

async def recommend(s: State) -> dict:
    p = s["policy"]
    model = os.getenv("OLLAMA_MODEL")
    if (model or os.getenv("LLAMA_MODEL")) and p["action"] != review:
        try:
            prompt='Return only JSON with key action matching this policy or ESCALATE_HUMAN. '+json.dumps([s["case"],p])
            if os.getenv("LLAMA_MODEL"):
                from local_model import generate
                raw=await asyncio.to_thread(generate,prompt)
            else:
                async with httpx.AsyncClient(timeout=60) as client:
                    r = await client.post("http://127.0.0.1:11434/api/generate",json={
                        "model":model,"stream":False,"format":"json","prompt":prompt})
                    r.raise_for_status()
                    raw=r.json()["response"]
            if json.loads(raw) != {"action":p["action"]}:
                    return answer(review,"Model disagreed with policy")
        except Exception:
            return answer(review,"Model unavailable or invalid output")
    return answer(p["action"],p["reason"],p["id"])

def build(loader=fetch):
    g = StateGraph(State)
    prior = START
    for name,fn in [("lookup",loader),("guard",guard),("retrieve",retrieve),("recommend",recommend)]:
        g.add_node(name,fn)
        if prior == START:
            g.add_edge(prior,name)
        else:
            g.add_conditional_edges(prior,lambda s,next_node=name: END if s.get("result") else next_node)
        prior = name
    g.add_edge(prior,END)
    return g.compile()

graph = build()

@api.get("/recommend/{case_id}")
async def advise(case_id: int = Id(gt=0)):
    state = await graph.ainvoke({"case_id":case_id})
    return {"case_id":case_id,"mode":"backend" if os.getenv("RECOVERY_URL") else "demo",**state["result"]}
