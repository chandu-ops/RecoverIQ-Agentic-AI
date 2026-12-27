"""Run a golden evaluation as a retryable Temporal activity."""
from datetime import timedelta
from temporalio import workflow,activity
from temporalio.common import RetryPolicy

@activity.defn
async def golden_evaluation() -> dict:
    from evaluate import evaluate
    return await evaluate()

@workflow.defn
class EvaluationWorkflow:
    @workflow.run
    async def run(self) -> dict:
        return await workflow.execute_activity(golden_evaluation,
            start_to_close_timeout=timedelta(minutes=10),retry_policy=RetryPolicy(maximum_attempts=2))

async def main():
    import uuid
    from temporalio.client import Client
    from temporalio.worker import Worker
    client=await Client.connect("localhost:7233")
    async with Worker(client,task_queue="recoveriq",workflows=[EvaluationWorkflow],activities=[golden_evaluation]):
        report=await client.execute_workflow(EvaluationWorkflow.run,id="eval-"+str(uuid.uuid4()),task_queue="recoveriq")
        print(report["model"],report["passed"],"/100")

if __name__=="__main__":
    import asyncio
    asyncio.run(main())
