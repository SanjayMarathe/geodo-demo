"""FastAPI server for the recording service."""

import os
import sys
import logging
import traceback
from pathlib import Path
from typing import Optional
from contextlib import asynccontextmanager

# Configure logging to stdout
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("geodo")

# Load .env file from project root
from dotenv import load_dotenv
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(env_path)
logger.info(f"Loaded .env from {env_path}")
logger.info(f"ANTHROPIC_API_KEY set: {bool(os.environ.get('ANTHROPIC_API_KEY'))}")

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from . import capture, input_hooks, session, accessibility


class StartRecordingRequest(BaseModel):
    """Request body for starting a recording."""
    name: Optional[str] = None
    fps: float = 1.0


class StartRecordingResponse(BaseModel):
    """Response for starting a recording."""
    session_id: str
    message: str


class StopRecordingResponse(BaseModel):
    """Response for stopping a recording."""
    session_id: str
    duration_ms: int
    event_count: int
    message: str


class StatusResponse(BaseModel):
    """Response for status check."""
    recording: bool
    session_id: Optional[str] = None
    screenshot_count: int = 0
    accessibility_permission: bool = True


class SessionSummary(BaseModel):
    """Summary of a session for listing."""
    session_id: str
    created_at: str
    name: Optional[str]
    duration_ms: int
    event_count: int


class AnalyzeRequest(BaseModel):
    """Request body for analyzing a session."""
    session_id: str


class AnalyzeResponse(BaseModel):
    """Response for session analysis."""
    workflow_id: str
    name: str
    description: str
    steps_count: int


class ExecuteRequest(BaseModel):
    """Request body for executing a workflow."""
    workflow_id: str
    dry_run: bool = False


class ExecuteResponse(BaseModel):
    """Response for workflow execution."""
    success: bool
    state: str
    steps_completed: int
    error: Optional[str] = None


# Track recording state
_is_recording = False
_current_session_id: Optional[str] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    print("Recorder service starting...")

    # Check accessibility permission
    if not accessibility.check_accessibility_permission():
        print("WARNING: Accessibility permission not granted. Window titles may not be captured.")
        print("Please grant permission in System Preferences > Privacy & Security > Accessibility")

    yield

    # Shutdown - stop any active recording
    global _is_recording
    if _is_recording:
        _stop_recording()
    print("Recorder service stopped.")


app = FastAPI(
    title="Geodo Recorder",
    description="Recording service for desktop automation",
    version="0.1.0",
    lifespan=lifespan
)

# Enable CORS for Electron app
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _on_input_event(event: input_hooks.InputEvent) -> None:
    """Callback for input events."""
    session.add_input_event(event)


def _on_screenshot_event(event: capture.ScreenshotEvent) -> None:
    """Callback for screenshot events."""
    session.add_screenshot_event(event)


def _start_recording(name: Optional[str] = None, fps: float = 1.0) -> str:
    """Start a new recording session."""
    global _is_recording, _current_session_id

    # Create session
    sess = session.create_session(name)
    _current_session_id = sess.session_id

    # Get session directory for screenshots
    session_dir = session.get_session_dir()

    # Start capture and hooks
    capture.start_capture(str(session_dir), fps=fps, callback=_on_screenshot_event)
    input_hooks.start_hooks(_on_input_event)

    _is_recording = True

    return sess.session_id


def _stop_recording() -> Optional[session.Session]:
    """Stop the current recording."""
    global _is_recording, _current_session_id

    if not _is_recording:
        return None

    # Stop capture and hooks
    capture.stop_capture()
    input_hooks.stop_hooks()

    # End session and save
    sess = session.end_session()

    _is_recording = False
    _current_session_id = None

    return sess


@app.post("/start", response_model=StartRecordingResponse)
async def start_recording(request: StartRecordingRequest):
    """Start a new recording session."""
    global _is_recording

    if _is_recording:
        raise HTTPException(status_code=400, detail="Recording already in progress")

    try:
        session_id = _start_recording(request.name, request.fps)
        return StartRecordingResponse(
            session_id=session_id,
            message="Recording started"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/stop", response_model=StopRecordingResponse)
async def stop_recording():
    """Stop the current recording session."""
    global _is_recording

    if not _is_recording:
        raise HTTPException(status_code=400, detail="No recording in progress")

    try:
        sess = _stop_recording()
        if not sess:
            raise HTTPException(status_code=500, detail="Failed to stop recording")

        return StopRecordingResponse(
            session_id=sess.session_id,
            duration_ms=sess.duration_ms,
            event_count=len(sess.events),
            message="Recording stopped"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/status", response_model=StatusResponse)
async def get_status():
    """Get current recording status."""
    return StatusResponse(
        recording=_is_recording,
        session_id=_current_session_id,
        screenshot_count=capture.get_screenshot_count() if _is_recording else 0,
        accessibility_permission=accessibility.check_accessibility_permission()
    )


@app.get("/sessions", response_model=list[SessionSummary])
async def list_sessions():
    """List all recorded sessions."""
    sessions = session.list_sessions()
    return [SessionSummary(**s) for s in sessions]


@app.get("/sessions/{session_id}")
async def get_session(session_id: str):
    """Get a specific session by ID."""
    sess = session.load_session(session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")

    return sess.to_dict()


@app.delete("/sessions/{session_id}")
async def delete_session_endpoint(session_id: str):
    """Delete a session by ID."""
    if not session.delete_session(session_id):
        raise HTTPException(status_code=404, detail="Session not found")

    return {"message": "Session deleted", "session_id": session_id}


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


# Workflow analysis and execution endpoints

# Persistent workflow storage
WORKFLOWS_DIR = Path(__file__).parent.parent / "workflows"
WORKFLOWS_DIR.mkdir(exist_ok=True)


def _load_workflows() -> dict:
    """Load all workflows from disk."""
    workflows = {}
    for f in WORKFLOWS_DIR.glob("*.json"):
        try:
            import json
            with open(f) as fp:
                w = json.load(fp)
                workflows[w["workflow_id"]] = w
        except Exception as e:
            logger.error(f"Failed to load workflow {f}: {e}")
    logger.info(f"Loaded {len(workflows)} workflows from disk")
    return workflows


def _save_workflow(workflow: dict) -> None:
    """Save a workflow to disk."""
    import json
    filepath = WORKFLOWS_DIR / f"{workflow['workflow_id']}.json"
    with open(filepath, "w") as f:
        json.dump(workflow, f, indent=2)
    logger.info(f"Saved workflow to {filepath}")


def _delete_workflow_file(workflow_id: str) -> None:
    """Delete a workflow file from disk."""
    filepath = WORKFLOWS_DIR / f"{workflow_id}.json"
    if filepath.exists():
        filepath.unlink()
        logger.info(f"Deleted workflow file: {filepath}")


# Load existing workflows on startup
_workflows: dict = _load_workflows()


@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze_session_endpoint(request: AnalyzeRequest):
    """Analyze a recorded session and generate a workflow."""
    from pathlib import Path
    from engine.analyzer import WorkflowAnalyzer

    logger.info(f"=== ANALYZE REQUEST: session_id={request.session_id} ===")

    # Get session path
    sessions_dir = Path(__file__).parent.parent / "sessions"
    session_path = sessions_dir / request.session_id
    logger.debug(f"Session path: {session_path}")

    if not session_path.exists():
        logger.error(f"Session not found: {session_path}")
        raise HTTPException(status_code=404, detail="Session not found")

    try:
        logger.info("Creating WorkflowAnalyzer...")
        analyzer = WorkflowAnalyzer()
        logger.info("Analyzing session...")
        workflow = analyzer.analyze_session(str(session_path))
        logger.info(f"Analysis complete. Workflow: {workflow.get('name')}, {len(workflow.get('steps', []))} steps")

        # Store workflow in memory and on disk
        _workflows[workflow["workflow_id"]] = workflow
        _save_workflow(workflow)
        logger.info(f"Stored workflow: {workflow['workflow_id']}")

        return AnalyzeResponse(
            workflow_id=workflow["workflow_id"],
            name=workflow.get("name", "Unnamed"),
            description=workflow.get("description", ""),
            steps_count=len(workflow.get("steps", []))
        )
    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/workflows")
async def list_workflows():
    """List all generated workflows."""
    logger.info(f"=== LIST WORKFLOWS: {len(_workflows)} workflows ===")
    return [
        {
            "workflow_id": w["workflow_id"],
            "name": w.get("name", "Unnamed"),
            "description": w.get("description", ""),
            "steps_count": len(w.get("steps", [])),
            "created_at": w.get("created_at")
        }
        for w in _workflows.values()
    ]


@app.get("/workflows/{workflow_id}")
async def get_workflow(workflow_id: str):
    """Get a specific workflow by ID."""
    logger.info(f"=== GET WORKFLOW: {workflow_id} ===")
    logger.debug(f"Available workflows: {list(_workflows.keys())}")

    workflow = _workflows.get(workflow_id)
    if not workflow:
        logger.error(f"Workflow not found: {workflow_id}")
        raise HTTPException(status_code=404, detail="Workflow not found")

    logger.info(f"Returning workflow: {workflow.get('name')}")
    return workflow


@app.delete("/workflows/{workflow_id}")
async def delete_workflow(workflow_id: str):
    """Delete a workflow by ID."""
    logger.info(f"=== DELETE WORKFLOW: {workflow_id} ===")

    if workflow_id not in _workflows:
        logger.error(f"Workflow not found: {workflow_id}")
        raise HTTPException(status_code=404, detail="Workflow not found")

    del _workflows[workflow_id]
    _delete_workflow_file(workflow_id)
    logger.info(f"Deleted workflow: {workflow_id}")
    return {"message": "Workflow deleted", "workflow_id": workflow_id}


@app.post("/execute", response_model=ExecuteResponse)
async def execute_workflow_endpoint(request: ExecuteRequest):
    """Execute a workflow."""
    from agent.executor import WorkflowExecutor

    logger.info(f"=== EXECUTE REQUEST: workflow_id={request.workflow_id}, dry_run={request.dry_run} ===")

    workflow = _workflows.get(request.workflow_id)
    if not workflow:
        logger.error(f"Workflow not found: {request.workflow_id}")
        logger.debug(f"Available workflows: {list(_workflows.keys())}")
        raise HTTPException(status_code=404, detail="Workflow not found")

    logger.info(f"Found workflow: {workflow.get('name')}")
    logger.debug(f"Workflow steps: {workflow.get('steps')}")

    try:
        logger.info("Creating WorkflowExecutor...")
        executor = WorkflowExecutor(dry_run=request.dry_run)
        logger.info("Starting execution...")
        result = executor.execute(workflow)
        logger.info(f"Execution complete. Success={result.success}, State={result.state}, Steps={result.steps_completed}")

        return ExecuteResponse(
            success=result.success,
            state=result.state.value,
            steps_completed=result.steps_completed,
            error=result.error
        )
    except Exception as e:
        logger.error(f"Execution failed: {e}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8765)
