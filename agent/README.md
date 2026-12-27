# RecoverIQ advisory agent

This local prototype adds a separate FastAPI service to the chandu-ops/recoveriq main branch snapshot. The existing dashboard and Java code are unchanged. The new service never calls analyze, execute or stop. It cannot authorize payments.

## Windows PowerShell

From the extracted RecoverIQ folder, use Python 3.12.

    cd agent
    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m pytest -q
    .\.venv\Scripts\python.exe -m uvicorn app:api --port 8000

Open http://127.0.0.1:8000/recommend/1 for a simulated network failure. Expect RETRY_PAYMENT with a settlement check and advisory_only true. Other demo IDs go to human review. Explore /docs for interactive requests.

## Connect the original application

Start PostgreSQL and Spring Boot per the parent README. Stop uvicorn with Ctrl+C. Set the following variable in that same terminal and restart uvicorn.

    $env:RECOVERY_URL = "http://localhost:8080"

Use an open ID from http://localhost:8080/api/recovery/cases. Confirm mode is backend. The MCP subprocess reads the entire ranked list on each request because the original controller exposes a list endpoint. The backend may update scores. Only status, failure category and risk level pass into the graph. RECOVERY_TOKEN optionally forwards a bearer token to a trusted backend. This does not implement OAuth. Keep both services on localhost with synthetic data.

## Retrieval and knowledge checks

The default demo uses deterministic lexical hashing. For semantic search, set the following variables before starting uvicorn or pytest. Python downloads two public quantized Sentence Transformers models on the first benchmark run. Use an x86 CPU with AVX2. Weights are not bundled.

    $env:EMBED_MODEL = "all-MiniLM-L6-v2"
    .\.venv\Scripts\python.exe semantic.py
    .\.venv\Scripts\python.exe -m pytest -q

The benchmark in retrieval-report.json measures top-1 cosine similarity for 21 hand-written paraphrases against seven category/description pairs. L6 matched 17, L3 matched 15. Small synthetic sets cannot establish general performance. Production-style lookup here uses structured category codes with extra category weighting and a strict ID check. It escalates mismatches. See PLAYBOOK.md for rationale and review questions.

## OAuth client

Optional environment variables TOKEN_URL, CLIENT_ID, CLIENT_SECRET and CLIENT_SCOPE configure an OAuth 2.0 client-credentials exchange with HTTP Basic client authentication. Default scope is cases.read. Use a trusted HTTPS gateway configured to enforce scopes. Supply credentials through your secret store. The bundled Spring application does not validate OAuth tokens. The test suite supplies a loopback token issuer and resource endpoint. Keep secrets out of Git.

## Model evaluation

Default run from agent directory, with model variables unset

    .\.venv\Scripts\python.exe evaluate.py
    Copy-Item evaluation.json baseline.json

For Ollama set OLLAMA_MODEL to an installed model tag. Alternatively run llama-server in a second terminal with a local Qwen2.5-0.5B-Instruct Q4_K_M GGUF. The model must be obtained separately. Use the model name matching the loaded weights. LLAMA_MODEL takes precedence over Ollama.

    llama-server -m model.gguf --port 17772 -t 3 -c 1024
    $env:LLAMA_MODEL = "Qwen2.5-0.5B-Instruct-Q4_K_M"
    .\.venv\Scripts\python.exe evaluate.py baseline.json

The script overwrites evaluation.json, lists regressions by row number and exits nonzero on any mismatch. Save each version's report before switching models. Only six rows call a model. The other 94 use closed-case, cancellation, risk, data or manual-review paths. Model output cannot expand the policy's allowed action. Live evaluations replay fixtures, bypassing MCP. No payment is made. Use synthetic data only.

## Temporal and CI

Run temporal server start-dev locally. In another terminal run .\.venv\Scripts\python.exe orchestration.py to register a worker, execute the evaluation activity and print the result. The workflow retries activity exceptions once. Inspect evaluation rows for failed expectations. Each server run is independent of GitHub Actions. The CI job replays offline tests on pushes and pull requests. For model updates run the local comparison above before merging. The original backend and frontend are unchanged.

To compare two archived model reports without running inference, use python compare.py old.json new.json. The comparison rejects different ID sets or expected actions and exits nonzero on newly failing rows. Keep the exact same CSV and row order for both runs. This is a regression signal, not a statistical model assessment.

## Results included in this release

Default pytest suite 107/107. Local Temporal rules workflow 100/100. With lexical retrieval and llama.cpp b6000 serving Qwen2.5-0.5B-Instruct Q4_K_M, initial JSON mode matched 0/6 model cases and schema-constrained JSON matched 6/6. The other 94 cases did not use generation. To reproduce, leave EMBED_MODEL unset. The separate MiniLM benchmark completed, but the full semantic pytest run was interrupted by blocked runtime telemetry. Live Spring Boot integration, production OAuth and hosted GitHub Actions are unverified. See PLAYBOOK.md for review steps.
