"""Compare graph outputs on synthetic data. Optional live Ollama or Qwen LLAMA_MODEL."""
import asyncio,os,csv,json,sys
from pathlib import Path
import app

async def evaluate() -> dict:
    g=app.build(lambda s:{"case":s["case"]})
    with (app.ROOT/"golden.csv").open() as f:
        rows=list(csv.DictReader(f))
    results=[]
    for i,row in enumerate(rows):
        expected=row.pop("expected")
        state=await g.ainvoke({"case":row})
        result=state["result"]
        cause=None
        if result["action"]!=expected:
            cause="model/tool" if "Model" in result["reason"] else "retrieval/data" if "policy" in result["reason"] else "agent/fixture"
        results.append(dict(id=i+1,expected=expected,actual=result["action"],triage=cause,
                            reason=result["reason"],model_called="policy" in state and state["policy"]["action"]!=app.review and bool(os.getenv("OLLAMA_MODEL") or os.getenv("LLAMA_MODEL"))))
    return dict(model=Path(os.getenv("LLAMA_MODEL") or os.getenv("OLLAMA_MODEL") or "rules").name,
        embedding=os.getenv("EMBED_MODEL","hash"),passed=sum(not r["triage"] for r in results),
        calls=sum(r["model_called"] for r in results),rows=results)

if __name__=="__main__":
    report=asyncio.run(evaluate())
    if len(sys.argv)>1:
        old=json.loads(Path(sys.argv[1]).read_text())
        report["regressions"]=[r["id"] for r,b in zip(report["rows"],old["rows"],strict=True) if not b["triage"] and r["triage"]]
    Path("evaluation.json").write_text(json.dumps(report,indent=2))
    print({k:v for k,v in report.items() if k!="rows"})
    sys.exit(report["passed"]!=100)
