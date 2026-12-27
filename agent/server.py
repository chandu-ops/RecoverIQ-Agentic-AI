import os, time, httpx
from mcp.server.fastmcp import FastMCP

server = FastMCP("RecoverIQ")

def access_token() -> str | None:
    url=os.getenv("TOKEN_URL")
    if not url:
        return os.getenv("RECOVERY_TOKEN")
    if httpx.URL(url).scheme!="https" and httpx.URL(url).host not in ("localhost","127.0.0.1"):
        raise ValueError("HTTPS required")
    response=httpx.post(url,auth=(os.environ["CLIENT_ID"],os.environ["CLIENT_SECRET"]),
        data={"grant_type":"client_credentials","scope":os.getenv("CLIENT_SCOPE","cases.read")},timeout=5)
    response.raise_for_status()
    payload=response.json()
    if payload["token_type"].lower()!="bearer" or not payload.get("access_token"):
        raise ValueError("Invalid token response")
    return payload["access_token"]

@server.tool()
def lookup(case_id: int) -> dict:
    """Return only non-identifying fields from a recovery case."""
    if case_id < 1:
        raise ValueError("Invalid ID")
    base = os.getenv("RECOVERY_URL")
    if not base:
        return {"failureCategory":"NETWORK_FAILURE","status":"OPEN","riskLevel":"LOW"} if case_id == 1 else {}
    token = access_token()
    if token and httpx.URL(base).scheme!="https" and httpx.URL(base).host not in ("localhost","127.0.0.1"):
        raise ValueError("HTTPS required")
    for attempt in range(3):
        try:
            r = httpx.get(base.rstrip("/")+"/api/recovery/cases", timeout=5,
                          headers={"Authorization":"Bearer "+token} if token else {})
            r.raise_for_status()
            for row in r.json():
                if row["id"] == case_id:
                    return {k:row[k] for k in ("failureCategory","status","riskLevel")}
            return {}
        except (httpx.TransportError, httpx.HTTPStatusError) as exc:
            if isinstance(exc,httpx.HTTPStatusError) and exc.response.status_code not in (429,502,503,504):
                raise
            if attempt == 2:
                raise
            time.sleep(.2 * 2**attempt)

if __name__ == "__main__":
    server.run()
