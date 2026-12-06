"""Local FastAPI service. Static Pages reads the same published artifacts."""
import jsonschema
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from .config import settings
from .feedback import issue_catalog
from .jobs import Jobs
from .pangeai import PangeAI
from .rounds import run_round,undo,SCHEMA
from .store import Store,valid_slug

app=FastAPI()
app.add_middleware(CORSMiddleware,allow_origins=[f"http://{h}:{p}" for h in ("localhost","127.0.0.1") for p in (5173,4173,4174)],allow_methods=["GET","POST","DELETE"],allow_headers=["Content-Type"])
jobs=Jobs()
store=Store()

class Name(BaseModel):
    name: str=Field(min_length=1,max_length=100)

@app.get("/api/health")
def health():
    return dict(ok=True,pangeai_mode=settings.pangeai_mode,planner_mode=settings.planner_mode,analyst=settings.analyst,
                planner_problem=settings.planner_problem())

@app.get("/api/issues")
def issues():
    return issue_catalog()

@app.post("/api/rounds",status_code=202)
async def create_round(request:dict):
    try:jsonschema.validate(request,SCHEMA)
    except jsonschema.ValidationError as exc:raise HTTPException(422,exc.message) from exc
    if problem:=settings.planner_problem():raise HTTPException(503,problem)
    try:
        job_id=jobs.start(lambda stage:run_round(store,PangeAI(),request,stage,planner_mode=settings.planner_mode,analyst=settings.analyst))
    except RuntimeError as exc:raise HTTPException(409,str(exc)) from exc
    return {"job_id":job_id}

@app.get("/api/jobs/{job_id}")
def job(job_id:str):
    if job_id not in jobs.records:raise HTTPException(404,"Unknown job")
    record=jobs.records[job_id]
    if settings.pangeai_mode=="relay" and record["stage"] not in ("done","failed"):
        pending=any(PangeAI().relay.glob("*.request.json"))
        return dict(record,relay_status="Waiting for PangeAI relay" if pending else "PangeAI relay ready")
    return record

@app.get("/api/state")
def state():
    return store.state()

def mutate(fn):
    if jobs.busy:raise HTTPException(409,"A round is running")
    try:
        with store.lease():return fn()
    except RuntimeError as exc:raise HTTPException(409,str(exc)) from exc
    except (ValueError,OSError,KeyError,IndexError,jsonschema.ValidationError) as exc:
        raise HTTPException(400,str(exc)) from exc

@app.post("/api/undo")
def previous_round():
    return mutate(lambda:undo(store))

@app.post("/api/reset")
def reset():
    return mutate(store.reset)

@app.get("/api/utopias")
def list_saved():
    return store.index()

@app.post("/api/utopias")
def save(request:Name):
    from .cache import load_cache
    return mutate(lambda:store.save(request.name,model=settings.llm_model,version=load_cache()["data_version"]))

@app.post("/api/utopias/{slug}/load")
def load_saved(slug:str):
    return mutate(lambda:store.load_named(slug))

@app.get("/api/data/{slug}/{name:path}")
@app.get("/data/utopias/{slug}/{name:path}")
def city_file(slug:str,name:str):
    try:folder=store.root/("_draft" if slug=="_draft" else valid_slug(slug))
    except ValueError:raise HTTPException(404,"Unknown utopia") from None
    file=(folder/name).resolve()
    if not file.is_relative_to(folder.resolve()) or not file.is_file():raise HTTPException(404,"Unknown artifact")
    return FileResponse(file,headers={"Cache-Control":"no-store"})

@app.delete("/api/utopias/{slug}")
def delete_named(slug:str):
    return mutate(lambda:store.delete(slug))
