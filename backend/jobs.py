import asyncio
import time
from uuid import uuid4

class Jobs:
    def __init__(self):
        self.records={}
        self.task=None

    @property
    def busy(self):
        return self.task is not None and not self.task.done()

    def start(self,fn):
        if self.busy:raise RuntimeError("A round is already running")
        jid=uuid4().hex
        job=self.records[jid]=dict(job_id=jid,stage="request",stages_done=[],stage_times={},messages=[],error=None)
        start=time.monotonic()
        stage_start=start
        def stage(name,message=None):
            nonlocal stage_start
            now=time.monotonic()
            if name!=job["stage"]:
                previous=job["stage"]
                job["stage_times"][previous]=round(job["stage_times"].get(previous,0)+now-stage_start,2)
                if job["stage"] not in job["stages_done"]:job["stages_done"].append(job["stage"])
                job["stage"]=name
                stage_start=now
            job["elapsed_s"]=round(now-start,2)
            if message:job["messages"].append(message)
        stage.analyst_message=job["messages"].append
        async def run():
            try:
                job["result"]=await fn(stage)
                stage("done")
            except Exception as e:
                job["error"]=str(e)
                stage("failed")
        self.task=asyncio.create_task(run())
        return jid
