import csv, asyncio, pytest, httpx
from fastapi.testclient import TestClient
import app, server

@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    for key in ("RECOVERY_URL","RECOVERY_TOKEN","OLLAMA_MODEL","TOKEN_URL","LLAMA_MODEL"):
        monkeypatch.delenv(key,raising=False)

with (app.ROOT/"golden.csv").open() as file:
    rows=list(csv.DictReader(file))
assert len(rows)==100
graph=app.build(lambda s: {"case":s["case"]})

@pytest.mark.parametrize("row",rows)
def test_golden(row):
    case={k:v for k,v in row.items() if k!="expected"}
    result=asyncio.run(graph.ainvoke({"case":case}))["result"]
    assert result["action"]==row["expected"]
    assert result["advisory_only"]

def test_mcp():
    with TestClient(app.api) as client:
        data=client.get("/recommend/1").json()
        assert data["action"]=="RETRY_PAYMENT",data
        assert client.get("/recommend/0").status_code==422

def test_retry(monkeypatch):
    monkeypatch.setenv("RECOVERY_URL","http://localhost:8080")
    req=httpx.Request("GET","http://localhost")
    responses=iter([httpx.Response(503,request=req),httpx.Response(200,request=req,json=[
        dict(id=1,status="OPEN",riskLevel="LOW",failureCategory="UNKNOWN",customerName="private")])])
    monkeypatch.setattr(httpx,"get",lambda *a,**kw: next(responses))
    assert server.lookup(1)==dict(status="OPEN",riskLevel="LOW",failureCategory="UNKNOWN")

def test_disagreement(monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL","mock")
    async def post(*args,**kwargs):
        return httpx.Response(200,request=httpx.Request("POST","http://localhost"),json={"response":'{"action":"RETRY_PAYMENT"}'})
    monkeypatch.setattr(httpx.AsyncClient,"post",post)
    assert asyncio.run(graph.ainvoke({"case":dict(failureCategory="CARD_EXPIRED",status="OPEN",riskLevel="LOW")}))["result"]["action"]==app.review

def test_ontology():
    assert len(app.kb.actions)==7
    assert app.kb.actions["MANDATE_CANCELLED"]=="STOP"

def test_no_insecure_token(monkeypatch):
    monkeypatch.setenv("TOKEN_URL","http://example.org/token")
    with pytest.raises(ValueError):
        server.access_token()

def test_oauth_mcp(monkeypatch):
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from threading import Thread
    import json
    class Fixture(BaseHTTPRequestHandler):
        def reply(self,data):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())
        def do_POST(self):
            assert self.path=="/token"
            assert self.headers["Authorization"]=="Basic YTpi"
            assert b"grant_type=client_credentials" in self.rfile.read(int(self.headers["Content-Length"]))
            self.reply({"token_type":"Bearer","access_token":"fixture"})
        def do_GET(self):
            assert self.path=="/api/recovery/cases"
            assert self.headers["Authorization"]=="Bearer fixture"
            self.reply([dict(id=7,status="OPEN",riskLevel="MEDIUM",failureCategory="CARD_EXPIRED")])
    with ThreadingHTTPServer(("127.0.0.1",0),Fixture) as fixture:
        url="http://127.0.0.1:"+str(fixture.server_port)
        for k,v in dict(RECOVERY_URL=url,TOKEN_URL=url+"/token",CLIENT_ID="a",CLIENT_SECRET="b").items():
            monkeypatch.setenv(k,v)
        t=Thread(target=fixture.serve_forever,daemon=True)
        t.start()
        try:
            with TestClient(app.api) as client:
                assert client.get("/recommend/7").json()["action"]=="SEND_PAYMENT_LINK"
        finally:
            fixture.shutdown()
            t.join()

def test_temporal_activity():
    from orchestration import golden_evaluation
    assert asyncio.run(golden_evaluation())["passed"]==100
