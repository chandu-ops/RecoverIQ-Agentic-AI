# Recovery review playbook

## Workflow and responsibilities

1. Receive a positive case ID. MCP obtains a short-lived token when configured and reads the open case list. Three attempts cover transient GET failures only. Timeouts or missing data route to review.
2. Remove names and amounts before graph processing. Closed cases and revoked mandates stop. High risk and unsupported states go to a reviewer.
3. Ingest one policy per blank-line-delimited block. Resolve each failure and suggested action through RDFLib SPARQL. Fail startup on missing, duplicate or contradictory mappings. The seven mappings are proposed examples awaiting expert validation.
4. Retrieve from Chroma and require the same category and action as the ontology. Only eligible recommendations can reach the optional model. A malformed or conflicting response escalates.
5. Display advice. The existing Java policy engine owns authorization. Do not call execute from the agent.

## Where knowledge belongs

| Fact | Store | Reason |
| --- | --- | --- |
| Failure category and suggested action | OWL/RDF | Stable identifiers and explicit relationships can be checked at startup. |
| Human-readable payment guidance | Chroma index | Policy wording can change independently and be retrieved as context. |
| Output shape and escalation instruction | Prompt and code validator | Only exact schema and action matches may pass. |
| Status, retry budget and settlement | Backend | Mutable data must be checked before execution. |

## Regression triage

Use the same ordered golden.csv for both model runs. For a mismatch inspect the row, expected action and reason. Confirm the fixture with a reviewer before changing expectations. Reproduce lookup independently with the OAuth fixture test. Check policy IDs, mapping and retrieval-report.json before blaming the model. If only model mode fails, check serving logs and model version. Never log tokens or customer details.

During development, unweighted hash lookup selected unrelated policy text and caused six golden failures plus a failed MCP demo assertion. Repeating the structured key during indexing fixed those tests. The ID guard stayed enabled.

## Discovery and review template

Record reviewer, date, failure category, current workflow, allowed action, exception conditions, evidence, owner and approval status. Ask whether cancelled mandates always stop, which payment links require consent and what should happen after a provider timeout. Confirm that all synthetic cases reflect approved behavior. No domain sign-off is implied.

## Live regression exercise

The initial Qwen run used plain JSON mode. All six eligible rows returned JSON that failed exact equality with the approved one-key action object. The check cannot distinguish extra fields from a different action. Each mismatch safely escalated. In the second run llama-server restricts the response to a single action from a shared list of five actions. It does not see the golden CSV or an answer-specific enum. Neither the expected actions nor the graph guard changed. Compare initial-live.json and live-report.json. The six inputs represent only three categories at two risk levels, so this is a format and policy-following test, not evidence of broad model accuracy.
