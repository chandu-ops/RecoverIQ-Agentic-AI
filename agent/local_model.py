import httpx,os

def generate(prompt: str) -> str:
    response=httpx.post("http://127.0.0.1:17772/v1/chat/completions",
        json={"model":os.environ["LLAMA_MODEL"],"messages":[{"role":"user","content":prompt}],
              "temperature":0,"max_tokens":40,"response_format":{"type":"json_object","schema":{
                  "type":"object","properties":{"action":{"type":"string","enum":[
                      "WAIT","STOP","SEND_PAYMENT_LINK","ESCALATE_HUMAN","RETRY_PAYMENT"]}},
                  "required":["action"],"additionalProperties":False}}},timeout=60,trust_env=False)
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]
