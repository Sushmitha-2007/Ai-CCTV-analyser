"""
IQ_AI - Enterprise FastAPI REST & WebSocket Backend
Integrates existing AI modules (YOLO/OpenCV detector, VisionAnalyticsEngine, EventDescriptionGenerator,
InvestigatorQueryEngine, AlertDispatcher, VideoQAEngine, ClipManager, InvestigationReportGenerator)
with MongoDB Atlas (and graceful SQLite fallback), JWT authentication, and WebSockets.
"""

import asyncio
import base64
import json
import os
import shutil
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import bcrypt
import cv2
import jwt
from dotenv import load_dotenv, set_key
from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel

from .alerts_engine import AlertDispatcher
from .clip_manager import ClipManager
from .database import (
    BASE_DIR,
    CLIPS_DIR,
    ENV_PATH,
    REPORTS_DIR,
    THUMBS_DIR,
    UPLOADS_DIR,
    add_alert_rule,
    create_upload_record,
    create_user,
    delete_alert_rule,
    delete_camera,
    delete_search_history_item,
    delete_upload_record,
    get_alert_rules,
    get_alerts,
    get_camera_by_id,
    get_cameras,
    get_cases,
    get_dashboard_metrics,
    get_db_status,
    get_detection_result_by_upload,
    get_event_by_id,
    get_events,
    get_search_history,
    get_system_logs,
    get_upload_record,
    get_user_by_email,
    get_user_by_id,
    get_video_metadata,
    get_video_metadata_list,
    init_db,
    insert_alert,
    insert_event,
    list_user_uploads,
    log_search_history,
    log_system_activity,
    reconnect_mongo,
    save_case,
    save_video_metadata,
    update_alert_rule,
    update_alert_status,
    update_camera,
    update_event_status,
    update_upload_record,
    update_user_password,
    update_user_profile,
    upsert_camera,
)
from .detector import ULTRALYTICS_AVAILABLE, SurveillanceDetector
from .event_generator import EventDescriptionGenerator
from .media_pipeline import MediaAnalysisPipeline, maybe_upload_to_s3
from .query_engine import InvestigatorQueryEngine
from .report_generator import InvestigationReportGenerator
from .stream_manager import LiveCameraWorker, probe_camera_source, ws_hub
from .video_qa import VideoQAEngine
from .vision_analytics import VisionAnalyticsEngine

load_dotenv(ENV_PATH)

JWT_SECRET = os.getenv("JWT_SECRET_KEY", "iq-ai-command-center-local-jwt-secret-2026")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))

# -----------------------------------------------------------------------------
# Initialize Database & Existing AI Modules (Preserving All AI Logic)
# -----------------------------------------------------------------------------
init_db()
clip_manager = ClipManager()
clip_manager.ensure_seed_clips()

detector = SurveillanceDetector(
    model_name=os.path.join(BASE_DIR, "yolov8n.pt") if os.path.exists(os.path.join(BASE_DIR, "yolov8n.pt")) else "yolov8n.pt",
    confidence_thresh=0.40,
)
vision_engine = VisionAnalyticsEngine()
event_generator = EventDescriptionGenerator()
query_engine = InvestigatorQueryEngine()
alert_dispatcher = AlertDispatcher()
report_generator = InvestigationReportGenerator()
video_qa_engine = VideoQAEngine(detector=detector, vision_engine=vision_engine)
live_worker = LiveCameraWorker(
    detector=detector,
    vision_engine=vision_engine,
    event_generator=event_generator,
    alert_dispatcher=alert_dispatcher,
)

# In-memory cache of recently analyzed videos (including keyframe preview images)
VIDEO_ANALYSIS_CACHE: Dict[str, Dict[str, Any]] = {}
media_pipeline = MediaAnalysisPipeline(
    detector=detector,
    vision_engine=vision_engine,
    event_generator=event_generator,
    video_qa_engine=video_qa_engine,
    analysis_cache=VIDEO_ANALYSIS_CACHE,
)

# -----------------------------------------------------------------------------
# FastAPI App & CORS
# -----------------------------------------------------------------------------
app = FastAPI(
    title="IQ_AI — Enterprise AI Surveillance Command Center API",
    description="Unified YOLO/OpenCV detection, LLM incident narration, NLP video retrieval, and MongoDB Atlas telemetry API.",
    version="2.0.0",
)

cors_env = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000")
cors_origins = [o.strip() for o in cors_env.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# -----------------------------------------------------------------------------
# Pydantic Request Models
# -----------------------------------------------------------------------------
class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    email: str
    full_name: str
    password: str
    department: str = "Security Operations Center"
    badge_id: str = ""


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    department: Optional[str] = None
    phone: Optional[str] = None
    badge_id: Optional[str] = None
    preferences: Optional[Dict[str, Any]] = None


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str


class SearchRequest(BaseModel):
    query: str
    limit: int = 12


class StatusUpdateRequest(BaseModel):
    status: str = "INVESTIGATING"
    notes: str = ""


class AlertStatusRequest(BaseModel):
    status: str
    actor: Optional[str] = None


class CameraCreateRequest(BaseModel):
    camera_id: str
    name: str
    location: str
    zone: str = "General Perimeter"
    resolution: str = "1920x1080"
    fps: int = 30
    stream_type: str = "RTSP"
    stream_source: str = ""
    ai_enabled: bool = True


class CameraUpdateRequest(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    zone: Optional[str] = None
    resolution: Optional[str] = None
    fps: Optional[int] = None
    status: Optional[str] = None
    stream_type: Optional[str] = None
    stream_source: Optional[str] = None
    ai_enabled: Optional[bool] = None


class RuleCreateRequest(BaseModel):
    rule_name: str
    camera_id: str = "ALL"
    event_type: str = "INTRUSION"
    threshold_seconds: float = 10.0
    severity: str = "HIGH"
    notify_channel: str = "DASHBOARD,AUDIO"


class RuleUpdateRequest(BaseModel):
    is_enabled: bool = True
    threshold_seconds: Optional[float] = None


class CaseReportRequest(BaseModel):
    case_id: Optional[str] = None
    title: str = "Forensic Investigation Review"
    investigator: str = "Commander R. Vance"
    query: str = "Manual Selection"
    event_ids: List[str] = []
    notes: str = ""


class VideoAskRequest(BaseModel):
    video_id: str
    prompt: str


class MongoConfigRequest(BaseModel):
    mongodb_uri: str
    db_name: str = "iq_ai_surveillance"
    save_to_env: bool = True


# -----------------------------------------------------------------------------
# Auth Helpers
# -----------------------------------------------------------------------------
def _sanitize_user(user: Dict[str, Any]) -> Dict[str, Any]:
    u = dict(user)
    u.pop("password_hash", None)
    return u


def _create_jwt(user: Dict[str, Any]) -> str:
    payload = {
        "sub": user["user_id"],
        "email": user["email"],
        "role": user.get("role", "OPERATOR"),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def get_optional_user(authorization: Optional[str] = Header(None)) -> Optional[Dict[str, Any]]:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user = get_user_by_id(payload.get("sub", ""))
        return _sanitize_user(user) if user else None
    except Exception:
        return None


def require_user(user: Optional[Dict[str, Any]] = Depends(get_optional_user)) -> Dict[str, Any]:
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return user


# -----------------------------------------------------------------------------
# Health & System Status
# -----------------------------------------------------------------------------
@app.get("/api/health")
def health():
    db_status = get_db_status()
    return {
        "status": "ONLINE",
        "system": "EYE Q AI Surveillance Command Center",
        "version": "2.0.0",
        "yolo_active": detector.is_yolo_active,
        "ultralytics_available": ULTRALYTICS_AVAILABLE,
        "opencv_version": cv2.__version__,
        "llm_configured": bool(event_generator.gemini_client is not None),
        "database": db_status,
    }


@app.get("/api/health/db")
def health_db():
    """Live MongoDB Atlas / Server health-check endpoint. Never hides connection errors."""
    status = get_db_status(live_ping=True)
    mongo = status["mongodb"]
    ping_ms = mongo.get("ping_ms")
    if not mongo["connected"] and not status["sqlite_fallback_active"]:
        return JSONResponse(status_code=503, content={"healthy": False, "ping_ms": ping_ms, **status})
    return {"healthy": mongo["connected"], "ping_ms": ping_ms, **status}


@app.get("/api/system/status")
def system_status():
    return health()


@app.get("/api/system/logs")
def system_logs(limit: int = Query(50), level: Optional[str] = Query(None)):
    return {"logs": get_system_logs(limit=limit, level=level)}


@app.post("/api/system/test-db")
def test_and_configure_mongo(payload: MongoConfigRequest):
    uri = payload.mongodb_uri.strip()
    db_name = payload.db_name.strip() or "iq_ai_surveillance"
    if not uri:
        raise HTTPException(status_code=400, detail="MongoDB Atlas connection URI is required.")

    status = reconnect_mongo(uri=uri, db_name=db_name)
    if payload.save_to_env and status["mongodb"]["connected"]:
        try:
            if not os.path.exists(ENV_PATH):
                with open(ENV_PATH, "w", encoding="utf-8") as f:
                    f.write("")
            set_key(ENV_PATH, "MONGODB_URI", uri)
            set_key(ENV_PATH, "MONGODB_DB_NAME", db_name)
        except Exception as exc:
            log_system_activity("WARNING", "SYSTEM", f"Could not persist .env: {exc}")

    return status


# -----------------------------------------------------------------------------
# Auth & User Profile Routes
# -----------------------------------------------------------------------------
@app.post("/api/auth/login")
def login(payload: LoginRequest):
    user = get_user_by_email(payload.email)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    try:
        valid = bcrypt.checkpw(payload.password.encode("utf-8"), user["password_hash"].encode("utf-8"))
    except Exception:
        valid = False

    if not valid:
        log_system_activity("WARNING", "AUTH", f"Failed login attempt for {payload.email}", payload.email)
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    updated = update_user_profile(user["user_id"], {"last_login": now_str})
    token = _create_jwt(user)
    log_system_activity("INFO", "AUTH", "User signed in", user["email"])
    return {"token": token, "user": _sanitize_user(updated or user)}


@app.post("/api/auth/register")
def register(payload: RegisterRequest):
    if get_user_by_email(payload.email):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    if len(payload.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")

    pw_hash = bcrypt.hashpw(payload.password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    user = create_user({
        "username": payload.username,
        "email": payload.email,
        "full_name": payload.full_name,
        "password_hash": pw_hash,
        "department": payload.department,
        "badge_id": payload.badge_id or f"BADGE-{uuid.uuid4().hex[:4].upper()}",
        "role": "OPERATOR",
    })
    token = _create_jwt(user)
    log_system_activity("INFO", "AUTH", "New operator registered", user["email"])
    return {"token": token, "user": _sanitize_user(user)}


@app.get("/api/auth/me")
def get_me(user: Dict[str, Any] = Depends(require_user)):
    return {"user": user}


@app.patch("/api/auth/profile")
def patch_profile(payload: ProfileUpdateRequest, user: Dict[str, Any] = Depends(require_user)):
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    updated = update_user_profile(user["user_id"], updates)
    log_system_activity("INFO", "PROFILE", "Operator profile updated", user["email"])
    return {"user": _sanitize_user(updated)}


@app.post("/api/auth/change-password")
def change_password(payload: PasswordChangeRequest, user: Dict[str, Any] = Depends(require_user)):
    full_user = get_user_by_id(user["user_id"])
    if not full_user or not bcrypt.checkpw(payload.current_password.encode("utf-8"), full_user["password_hash"].encode("utf-8")):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    if len(payload.new_password) < 6:
        raise HTTPException(status_code=400, detail="New password must be at least 6 characters.")
    new_hash = bcrypt.hashpw(payload.new_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    update_user_password(user["user_id"], new_hash)
    log_system_activity("INFO", "AUTH", "Password changed", user["email"])
    return {"message": "Password updated successfully."}


# -----------------------------------------------------------------------------
# Dashboard & Analytics Routes
# -----------------------------------------------------------------------------
@app.get("/api/dashboard/summary")
def dashboard_summary(user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    uid = user["user_id"] if user else None
    metrics = get_dashboard_metrics(user_id=uid)
    db_st = get_db_status()
    metrics["system_health"] = {
        "yolo_active": detector.is_yolo_active,
        "db_engine": db_st["active_engine"],
        "mongodb_connected": db_st["mongodb"]["connected"],
    }
    return metrics


# -----------------------------------------------------------------------------
# Cameras & Real Live Monitoring Routes
# -----------------------------------------------------------------------------
@app.get("/api/cameras")
def list_cameras():
    cams = get_cameras()
    return {"cameras": cams, "count": len(cams)}


@app.post("/api/cameras")
def create_camera(payload: CameraCreateRequest):
    probe = probe_camera_source(payload.stream_source) if payload.stream_source.strip() else {"reachable": False}
    status = "ACTIVE" if probe.get("reachable") else "OFFLINE"
    cam = upsert_camera({
        **payload.model_dump(),
        "status": status,
    })
    log_system_activity("INFO", "CAMERAS", f"Camera {cam['camera_id']} registered ({status})", "operator", {"source": payload.stream_source})
    return {"camera": cam, "probe": probe}


@app.patch("/api/cameras/{camera_id}")
def patch_camera(camera_id: str, payload: CameraUpdateRequest):
    existing = get_camera_by_id(camera_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Camera not found")
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if "stream_source" in updates:
        probe = probe_camera_source(updates["stream_source"])
        updates["status"] = "ACTIVE" if probe["reachable"] else "OFFLINE"
    updated = update_camera(camera_id, updates)
    log_system_activity("INFO", "CAMERAS", f"Camera {camera_id} updated", "operator", updates)
    return {"camera": updated}


@app.delete("/api/cameras/{camera_id}")
def remove_camera(camera_id: str):
    if not delete_camera(camera_id):
        raise HTTPException(status_code=404, detail="Camera not found")
    log_system_activity("WARNING", "CAMERAS", f"Camera {camera_id} removed", "operator")
    return {"message": f"Camera {camera_id} deleted."}


@app.post("/api/cameras/probe-webcam")
def probe_local_webcam():
    res = probe_camera_source("0")
    return {"device_index": 0, **res}


@app.post("/api/cameras/{camera_id}/probe")
def probe_camera(camera_id: str):
    cam = get_camera_by_id(camera_id)
    if not cam:
        raise HTTPException(status_code=404, detail="Camera not found")
    probe = probe_camera_source(cam.get("stream_source", ""))
    new_status = "ACTIVE" if probe["reachable"] else "OFFLINE"
    updated = update_camera(camera_id, {"status": new_status})
    return {"camera": updated, "probe": probe}


@app.get("/api/cameras/{camera_id}/snapshot")
def camera_snapshot(camera_id: str):
    jpg_bytes, telemetry, err = live_worker.get_snapshot(camera_id)
    if err or not jpg_bytes:
        raise HTTPException(status_code=503, detail=err or "Camera feed unavailable.")
    return {
        "camera_id": camera_id,
        "telemetry": telemetry,
        "image_base64": base64.b64encode(jpg_bytes).decode("utf-8"),
    }


@app.get("/api/cameras/{camera_id}/stream")
def camera_mjpeg_stream(camera_id: str):
    cam = get_camera_by_id(camera_id)
    if not cam:
        raise HTTPException(status_code=404, detail="Camera not found")

    cap, err = live_worker.open_capture(cam)
    if err or cap is None:
        update_camera(camera_id, {"status": "OFFLINE"})
        raise HTTPException(status_code=503, detail=err or "Live camera feed unavailable.")

    update_camera(camera_id, {"status": "ACTIVE"})
    is_file = not (cam.get("stream_source", "").isdigit() or cam.get("stream_source", "").startswith(("rtsp://", "http://", "https://")))

    def frame_generator():
        try:
            while True:
                ret, frame = cap.read()
                if not ret or frame is None:
                    if is_file:
                        # Loop real video file source when attached to a camera feed
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        ret, frame = cap.read()
                        if not ret or frame is None:
                            break
                    else:
                        break
                jpg_bytes, _ = live_worker.process_single_frame(cam, frame)
                if jpg_bytes:
                    yield (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n\r\n" + jpg_bytes + b"\r\n"
                    )
                time.sleep(0.08)
        finally:
            cap.release()

    return StreamingResponse(frame_generator(), media_type="multipart/x-mixed-replace; boundary=frame")


@app.websocket("/ws/live")
async def websocket_live_hub(websocket: WebSocket):
    await ws_hub.connect(websocket)
    try:
        await websocket.send_json({
            "type": "connected",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "db_engine": get_db_status()["active_engine"],
        })
        while True:
            # Keep connection alive and handle client ping
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong", "timestamp": time.time()})
    except WebSocketDisconnect:
        await ws_hub.disconnect(websocket)
    except Exception:
        await ws_hub.disconnect(websocket)


@app.websocket("/ws/camera/{camera_id}")
async def websocket_camera_feed(websocket: WebSocket, camera_id: str):
    await websocket.accept()
    cam = get_camera_by_id(camera_id)
    if not cam:
        await websocket.send_json({"type": "unavailable", "camera_id": camera_id, "reason": "Camera not found."})
        await websocket.close()
        return

    cap, err = live_worker.open_capture(cam)
    if err or cap is None:
        update_camera(camera_id, {"status": "OFFLINE"})
        await websocket.send_json({
            "type": "unavailable",
            "camera_id": camera_id,
            "reason": err or "Actual camera integration unavailable for this camera.",
        })
        await websocket.close()
        return

    update_camera(camera_id, {"status": "ACTIVE"})
    is_file = not (cam.get("stream_source", "").isdigit() or cam.get("stream_source", "").startswith(("rtsp://", "http://", "https://")))

    try:
        while True:
            ret, frame = cap.read()
            if not ret or frame is None:
                if is_file:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ret, frame = cap.read()
                    if not ret or frame is None:
                        await websocket.send_json({"type": "unavailable", "camera_id": camera_id, "reason": "Stream ended."})
                        break
                else:
                    await websocket.send_json({"type": "unavailable", "camera_id": camera_id, "reason": "Camera signal lost."})
                    break

            jpg_bytes, telemetry = live_worker.process_single_frame(cam, frame)
            await websocket.send_json({
                "type": "frame",
                "camera_id": camera_id,
                "image": base64.b64encode(jpg_bytes).decode("utf-8"),
                "telemetry": telemetry,
            })

            if telemetry.get("alert_triggered"):
                await ws_hub.broadcast({
                    "type": "new_alert",
                    "camera_id": camera_id,
                    "title": telemetry["alert_triggered"],
                    "timestamp": telemetry["timestamp"],
                })

            await asyncio.sleep(0.12)
    except WebSocketDisconnect:
        pass
    finally:
        cap.release()


# -----------------------------------------------------------------------------
# Events & Incident Detection Routes
# -----------------------------------------------------------------------------
@app.get("/api/events")
def list_events(
    camera_id: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(100),
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
    start_ts = f"{start_date} 00:00:00" if start_date and len(start_date) == 10 else start_date
    end_ts = f"{end_date} 23:59:59" if end_date and len(end_date) == 10 else end_date
    events = get_events(
        camera_id=camera_id,
        category=category,
        severity=severity,
        status=status,
        start_time=start_ts,
        end_time=end_ts,
        search_query=search,
        limit=limit,
        user_id=user["user_id"] if user else None,
    )
    return {"events": events, "count": len(events)}


@app.get("/api/events/{event_id}")
def get_event(event_id: str, user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    ev = get_event_by_id(event_id)
    if not ev:
        raise HTTPException(status_code=404, detail="Event not found")
    if user and ev.get("user_id") and ev.get("user_id") != user["user_id"]:
        raise HTTPException(status_code=403, detail="Access denied to another user's incident.")
    return {"event": ev}


@app.patch("/api/events/{event_id}/status")
async def patch_event_status(event_id: str, payload: StatusUpdateRequest, user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    ev = get_event_by_id(event_id)
    if not ev:
        raise HTTPException(status_code=404, detail="Event not found")
    if user and ev.get("user_id") and ev.get("user_id") != user["user_id"]:
        raise HTTPException(status_code=403, detail="Access denied to another user's incident.")
    update_event_status(event_id, payload.status, payload.notes)
    log_system_activity("INFO", "INCIDENTS", f"Event {event_id} marked {payload.status}", user["email"] if user else "operator")
    await ws_hub.broadcast({"type": "event_updated", "event_id": event_id, "status": payload.status})
    return {"event": get_event_by_id(event_id), "message": f"Event {event_id} updated to {payload.status}"}


# -----------------------------------------------------------------------------
# Natural Language Video Search Routes
# -----------------------------------------------------------------------------
@app.post("/api/search")
def search_nlp(payload: SearchRequest, user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    query = payload.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Query string is required")

    uid = user["user_id"] if user else None
    results = query_engine.search_evidence(query=query, limit=payload.limit, user_id=uid)
    top_ids = [ev.get("event_id", "") for ev in results.get("evidence_events", [])]
    log_search_history(
        query_text=query,
        parsed_intent=results.get("parsed_intent", {}),
        results_count=results.get("total_matches", 0),
        top_event_ids=top_ids,
        user_id=user["user_id"] if user else "operator",
    )
    log_system_activity("INFO", "SEARCH", f"NLP search executed: '{query}' ({results.get('total_matches', 0)} matches)", user["email"] if user else "operator")
    return results


@app.get("/api/search/history")
def search_history(limit: int = Query(25), user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    return {"history": get_search_history(limit=limit, user_id=user["user_id"] if user else None)}


@app.delete("/api/search/history/{query_id}")
def remove_search_history(query_id: str):
    if not delete_search_history_item(query_id):
        raise HTTPException(status_code=404, detail="Search record not found")
    return {"message": "Removed"}


# -----------------------------------------------------------------------------
# Video Upload, Processing, & Video-QA Routes
# -----------------------------------------------------------------------------
@app.get("/api/videos")
def list_videos(limit: int = Query(50)):
    return {"videos": get_video_metadata_list(limit=limit)}


@app.post("/api/videos/analyze")
async def analyze_uploaded_video(
    file: UploadFile = File(...),
    camera_id: str = Form("CAM-01"),
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
    os.makedirs(UPLOADS_DIR, exist_ok=True)
    os.makedirs(CLIPS_DIR, exist_ok=True)
    os.makedirs(THUMBS_DIR, exist_ok=True)

    video_id = f"VID-{uuid.uuid4().hex[:8].upper()}"
    safe_name = os.path.basename(file.filename or "upload.mp4")
    ext = os.path.splitext(safe_name)[1] or ".mp4"
    stored_filename = f"{video_id}{ext}"
    clip_dest = os.path.join(CLIPS_DIR, stored_filename)

    with open(clip_dest, "wb") as out_f:
        shutil.copyfileobj(file.file, out_f)

    file_size = os.path.getsize(clip_dest)
    cap = cv2.VideoCapture(clip_dest)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
    cap.release()

    # Run existing VideoQAEngine (YOLO/OpenCV + VisionAnalyticsEngine)
    analysis = video_qa_engine.analyze_video(clip_dest, camera_id=camera_id, sample_fps=2.0)

    # Save keyframe snapshots to thumbnails/ for REST retrieval
    keyframe_urls = []
    for idx, snap in enumerate(analysis.get("keyframe_snapshots", [])):
        snap_name = f"{video_id}_kf_{idx}.jpg"
        snap_path = os.path.join(THUMBS_DIR, snap_name)
        cv2.imwrite(snap_path, snap["image"])
        keyframe_urls.append({
            "timecode": snap["timecode"],
            "second": snap["second"],
            "description": snap["description"],
            "thumbnail_filename": snap_name,
        })

    # Persist Video Metadata
    meta = save_video_metadata({
        "video_id": video_id,
        "filename": safe_name,
        "camera_id": camera_id,
        "duration_seconds": analysis.get("duration_seconds", 0.0),
        "duration_formatted": analysis.get("duration_formatted", "00:00"),
        "fps": round(fps, 1),
        "file_size_bytes": file_size,
        "file_path": clip_dest,
        "object_counts": analysis.get("object_counts", {}),
        "incidents_count": len(analysis.get("incidents", [])),
        "timeline": analysis.get("timeline", []),
        "uploaded_by": user["email"] if user else "operator",
    })

    # Cache raw analysis for instant Video-QA prompting
    VIDEO_ANALYSIS_CACHE[video_id] = analysis

    # Persist detected incidents to events & alerts collections
    cam_meta = get_camera_by_id(camera_id) or {"name": camera_id, "location": "Monitored Zone"}
    created_events = []
    for idx, inc in enumerate(analysis.get("incidents", [])[:8]):
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ev_id = f"EVT-{video_id}-{idx+1}"
        thumb_path = os.path.join(THUMBS_DIR, keyframe_urls[0]["thumbnail_filename"]) if keyframe_urls else ""
        desc = event_generator.generate_description(
            camera_id=camera_id,
            camera_name=cam_meta.get("name", camera_id),
            camera_location=cam_meta.get("location", "Secured Perimeter"),
            timestamp=now_str,
            category=inc.get("category", "SUSPICIOUS_MOTION"),
            detected_objects=list(analysis.get("object_counts", {}).keys()) or ["person"],
            zone_breached=inc.get("zone", "Monitored Zone"),
            dwell_time_seconds=max([t.get("max_dwell", 0.0) for t in analysis.get("timeline", [])], default=5.0),
            extra_context=f"Detected at video timecode {inc.get('timecode')} in uploaded footage '{safe_name}'.",
        )
        ev_record = {
            "event_id": ev_id,
            "user_id": user["user_id"] if user else "USR-ADMIN-01",
            "camera_id": camera_id,
            "timestamp": now_str,
            "category": inc.get("category", "SUSPICIOUS_MOTION"),
            "severity": inc.get("severity", "HIGH"),
            "title": inc.get("title", "AI Detected Video Incident"),
            "description": desc,
            "detected_objects": list(analysis.get("object_counts", {}).keys()),
            "zone_breached": inc.get("zone", "Monitored Zone"),
            "dwell_time_seconds": max([t.get("max_dwell", 0.0) for t in analysis.get("timeline", [])], default=5.0),
            "clip_path": clip_dest,
            "thumbnail_path": thumb_path,
            "confidence": 0.93,
            "status": "NEW",
        }
        insert_event(ev_record)
        insert_alert({
            "alert_id": f"ALT-{ev_id}",
            "event_id": ev_id,
            "user_id": user["user_id"] if user else "USR-ADMIN-01",
            "rule_name": f"Video Analysis ({inc.get('category')})",
            "camera_id": camera_id,
            "severity": inc.get("severity", "HIGH"),
            "title": inc.get("title", "AI Detected Video Incident"),
            "description": desc,
            "status": "NEW",
            "timestamp": now_str,
        })
        created_events.append(ev_record)

    # If no specific rule incident was raised but objects were detected, log a normal observation event
    if not created_events and analysis.get("has_detections"):
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ev_id = f"EVT-{video_id}-OBS"
        objs = list(analysis.get("object_counts", {}).keys())
        desc = f"Analyzed uploaded footage '{safe_name}' ({analysis.get('duration_formatted')}) on {camera_id}. Detected {', '.join(objs)} across {analysis.get('total_sampled_frames')} intervals with no perimeter breach."
        ev_record = {
            "event_id": ev_id,
            "user_id": user["user_id"] if user else "USR-ADMIN-01",
            "camera_id": camera_id,
            "timestamp": now_str,
            "category": "NORMAL",
            "severity": "LOW",
            "title": f"Footage Indexed: {safe_name}",
            "description": desc,
            "detected_objects": objs,
            "zone_breached": cam_meta.get("zone", "General Area"),
            "dwell_time_seconds": 0.0,
            "clip_path": clip_dest,
            "thumbnail_path": os.path.join(THUMBS_DIR, keyframe_urls[0]["thumbnail_filename"]) if keyframe_urls else "",
            "confidence": 0.91,
            "status": "RESOLVED",
        }
        insert_event(ev_record)
        created_events.append(ev_record)

    log_system_activity("INFO", "VIDEO_QA", f"Analyzed video {safe_name} ({video_id})", user["email"] if user else "operator")
    await ws_hub.broadcast({"type": "video_analyzed", "video_id": video_id, "incidents_count": len(created_events)})

    return {
        "video_id": video_id,
        "metadata": meta,
        "clip_filename": stored_filename,
        "duration_formatted": analysis.get("duration_formatted"),
        "duration_seconds": analysis.get("duration_seconds"),
        "object_counts": analysis.get("object_counts", {}),
        "incidents": analysis.get("incidents", []),
        "timeline": analysis.get("timeline", []),
        "keyframes": keyframe_urls,
        "created_events": created_events,
    }


@app.post("/api/videos/ask")
def ask_video_question(payload: VideoAskRequest, user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    # Enforce per-user ownership if video_id belongs to an upload record
    up_rec = get_upload_record(payload.video_id)
    if up_rec and user and up_rec.get("user_id") != user["user_id"]:
        raise HTTPException(status_code=403, detail="Access denied to another user's video.")

    analysis = VIDEO_ANALYSIS_CACHE.get(payload.video_id)
    if not analysis:
        det_res = get_detection_result_by_upload(payload.video_id)
        if det_res:
            analysis = {
                "duration_seconds": det_res.get("duration_seconds", 0.0),
                "duration_formatted": det_res.get("duration_formatted", "00:00"),
                "object_counts": det_res.get("object_counts", {}),
                "incidents": det_res.get("incidents", []),
                "timeline": det_res.get("timeline", []),
                "has_detections": len(det_res.get("timeline", [])) > 0,
            }
        else:
            meta = get_video_metadata(payload.video_id)
            if not meta:
                raise HTTPException(status_code=404, detail="Analyzed video not found.")
            analysis = {
                "duration_seconds": meta.get("duration_seconds", 0.0),
                "duration_formatted": meta.get("duration_formatted", "00:00"),
                "object_counts": meta.get("object_counts", {}),
                "incidents": [],
                "timeline": meta.get("timeline", []),
                "has_detections": len(meta.get("timeline", [])) > 0,
            }
    answer = video_qa_engine.answer_prompt(analysis, payload.prompt)
    return {"video_id": payload.video_id, "prompt": payload.prompt, "answer": answer}


# -----------------------------------------------------------------------------
# Upload Center & My Uploads APIs (Strictly Authenticated & Per-User Isolated)
# -----------------------------------------------------------------------------
ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_VIDEO_EXTS = {".mp4", ".avi", ".mov", ".mkv"}


@app.post("/api/uploads/image")
async def upload_and_analyze_image(
    file: UploadFile = File(...),
    camera_id: str = Form("CAM-UPLOAD"),
    user: Dict[str, Any] = Depends(require_user),
):
    safe_name = os.path.basename(file.filename or "image.jpg")
    ext = os.path.splitext(safe_name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        raise HTTPException(status_code=400, detail="Unsupported image format. Allowed: JPG, JPEG, PNG, WEBP.")

    os.makedirs(UPLOADS_DIR, exist_ok=True)
    upload_id = f"UPL-IMG-{uuid.uuid4().hex[:8].upper()}"
    stored_name = f"{upload_id}{ext}"
    local_path = os.path.join(UPLOADS_DIR, stored_name)

    with open(local_path, "wb") as out_f:
        shutil.copyfileobj(file.file, out_f)

    file_size = os.path.getsize(local_path)
    provider, storage_ref = maybe_upload_to_s3(local_path, f"uploads/{user['user_id']}/{stored_name}")

    create_upload_record({
        "upload_id": upload_id,
        "user_id": user["user_id"],
        "filename": safe_name,
        "file_type": "image",
        "mime_type": file.content_type or "image/jpeg",
        "file_size_bytes": file_size,
        "storage_provider": provider,
        "storage_path": local_path,
        "camera_id": camera_id,
        "status": "PROCESSING",
        "progress": 30,
    })

    try:
        out = media_pipeline.process_image(
            upload_id=upload_id,
            user_id=user["user_id"],
            filename=safe_name,
            file_path=local_path,
            camera_id=camera_id,
        )
        await ws_hub.broadcast({"type": "upload_completed", "upload_id": upload_id, "file_type": "image"})
        return out
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Image analysis failed: {exc}")


@app.post("/api/uploads/video")
async def upload_and_analyze_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    camera_id: str = Form("CAM-UPLOAD"),
    sync: bool = Query(False),
    user: Dict[str, Any] = Depends(require_user),
):
    safe_name = os.path.basename(file.filename or "footage.mp4")
    ext = os.path.splitext(safe_name)[1].lower()
    if ext not in ALLOWED_VIDEO_EXTS:
        raise HTTPException(status_code=400, detail="Unsupported video format. Allowed: MP4, AVI, MOV.")

    os.makedirs(UPLOADS_DIR, exist_ok=True)
    upload_id = f"UPL-VID-{uuid.uuid4().hex[:8].upper()}"
    stored_name = f"{upload_id}{ext}"
    local_path = os.path.join(UPLOADS_DIR, stored_name)

    with open(local_path, "wb") as out_f:
        shutil.copyfileobj(file.file, out_f)

    file_size = os.path.getsize(local_path)
    provider, _ = maybe_upload_to_s3(local_path, f"uploads/{user['user_id']}/{stored_name}")

    rec = create_upload_record({
        "upload_id": upload_id,
        "user_id": user["user_id"],
        "filename": safe_name,
        "file_type": "video",
        "mime_type": file.content_type or "video/mp4",
        "file_size_bytes": file_size,
        "storage_provider": provider,
        "storage_path": local_path,
        "camera_id": camera_id,
        "status": "PROCESSING",
        "progress": 5,
    })

    if sync:
        out = media_pipeline.process_video(upload_id, user["user_id"], safe_name, local_path, camera_id)
        await ws_hub.broadcast({"type": "upload_completed", "upload_id": upload_id, "file_type": "video"})
        return out

    background_tasks.add_task(media_pipeline.process_video, upload_id, user["user_id"], safe_name, local_path, camera_id)
    return {"upload_id": upload_id, "status": "PROCESSING", "upload": rec}


@app.get("/api/uploads")
def get_my_uploads(
    file_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(100),
    user: Dict[str, Any] = Depends(require_user),
):
    uploads = list_user_uploads(
        user_id=user["user_id"],
        file_type=file_type,
        status=status,
        search=search,
        limit=limit,
    )
    return {"uploads": uploads, "count": len(uploads)}


@app.get("/api/uploads/{upload_id}/status")
def get_upload_status(upload_id: str, user: Dict[str, Any] = Depends(require_user)):
    rec = get_upload_record(upload_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Upload record not found.")
    if rec.get("user_id") != user["user_id"]:
        raise HTTPException(status_code=403, detail="Access denied: you do not own this upload.")
    return {
        "upload_id": upload_id,
        "status": rec.get("status"),
        "progress": rec.get("progress", 0),
        "error_message": rec.get("error_message", ""),
        "summary": rec.get("summary", ""),
    }


@app.get("/api/uploads/{upload_id}/results")
def get_upload_results(upload_id: str, user: Dict[str, Any] = Depends(require_user)):
    rec = get_upload_record(upload_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Upload record not found.")
    if rec.get("user_id") != user["user_id"]:
        raise HTTPException(status_code=403, detail="Access denied: you do not own this upload.")
    res = get_detection_result_by_upload(upload_id)
    return {"upload": rec, "results": res}


@app.delete("/api/uploads/{upload_id}")
def remove_upload(upload_id: str, user: Dict[str, Any] = Depends(require_user)):
    ok, err = delete_upload_record(upload_id, user["user_id"])
    if not ok:
        if err == "FORBIDDEN":
            raise HTTPException(status_code=403, detail="Access denied: cannot delete another user's upload.")
        raise HTTPException(status_code=404, detail="Upload not found.")
    log_system_activity("INFO", "UPLOADS", f"Deleted upload {upload_id}", user["email"])
    return {"message": f"Upload {upload_id} deleted."}


# -----------------------------------------------------------------------------
# Alerts & Alert Rules Routes
# -----------------------------------------------------------------------------
@app.get("/api/alerts")
def list_alerts(
    severity: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    camera_id: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(100),
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
    alerts = get_alerts(
        severity=severity,
        status=status,
        camera_id=camera_id,
        search=search,
        limit=limit,
        user_id=user["user_id"] if user else None,
    )
    return {"alerts": alerts, "count": len(alerts)}


@app.patch("/api/alerts/{alert_id}/status")
async def patch_alert_status(alert_id: str, payload: AlertStatusRequest, user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    if user:
        existing = get_alerts(user_id=user["user_id"], limit=500)
        if not any(a["alert_id"] == alert_id for a in existing):
            all_al = get_alerts(limit=500)
            if any(a["alert_id"] == alert_id for a in all_al):
                raise HTTPException(status_code=403, detail="Access denied to another user's alert.")
    actor = payload.actor or (user["full_name"] if user else "Security Operator")
    updated = update_alert_status(alert_id, payload.status, actor=actor)
    if not updated:
        raise HTTPException(status_code=404, detail="Alert not found")
    log_system_activity("INFO", "ALERTS", f"Alert {alert_id} marked {payload.status}", actor)
    await ws_hub.broadcast({"type": "alert_updated", "alert_id": alert_id, "status": payload.status})
    return {"alert": updated}


@app.get("/api/rules")
def list_rules():
    return {"rules": get_alert_rules()}


@app.post("/api/rules")
def create_rule(payload: RuleCreateRequest):
    rule = add_alert_rule(
        rule_name=payload.rule_name,
        camera_id=payload.camera_id,
        event_type=payload.event_type,
        threshold_seconds=payload.threshold_seconds,
        severity=payload.severity,
        notify_channel=payload.notify_channel,
    )
    log_system_activity("INFO", "RULES", f"Created alert rule '{payload.rule_name}'", "operator")
    return {"rule": rule}


@app.patch("/api/rules/{rule_id}")
def patch_rule(rule_id: int, payload: RuleUpdateRequest):
    update_alert_rule(rule_id, payload.is_enabled, payload.threshold_seconds)
    log_system_activity("INFO", "RULES", f"Updated alert rule #{rule_id}", "operator")
    return {"message": f"Rule {rule_id} updated"}


@app.delete("/api/rules/{rule_id}")
def remove_rule(rule_id: int):
    if not delete_alert_rule(rule_id):
        raise HTTPException(status_code=404, detail="Rule not found")
    return {"message": f"Rule {rule_id} deleted"}


# -----------------------------------------------------------------------------
# Forensic Case Dossiers & Reports Routes
# -----------------------------------------------------------------------------
@app.get("/api/cases")
def list_cases():
    return {"cases": get_cases()}


@app.post("/api/case/report")
def create_report(payload: CaseReportRequest):
    case_id = payload.case_id or f"CASE-{os.urandom(3).hex().upper()}"
    events = [get_event_by_id(eid) for eid in payload.event_ids if get_event_by_id(eid)]
    if not events:
        events = get_events(limit=5)
    report_res = report_generator.generate_case_report(
        case_id=case_id,
        case_title=payload.title,
        investigator_name=payload.investigator,
        query_used=payload.query,
        events=events,
        notes=payload.notes,
    )
    save_case(case_id, payload.title, payload.investigator, payload.query, [e["event_id"] for e in events], payload.notes)
    log_system_activity("INFO", "REPORTS", f"Generated forensic dossier {case_id}", payload.investigator)
    return {
        "case_id": case_id,
        "markdown_report_path": report_res["markdown_path"],
        "html_report_path": report_res["html_path"],
        "markdown_content": report_res["markdown_content"],
    }


@app.get("/api/case/report/{case_id}/download")
def download_case_report(case_id: str, format: str = Query("html")):
    ext = "md" if format == "md" else "html"
    file_path = os.path.join(REPORTS_DIR, f"{case_id}_report.{ext}")
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Report file not found")
    media = "text/markdown" if ext == "md" else "text/html"
    return FileResponse(file_path, media_type=media, filename=f"{case_id}_report.{ext}")


# -----------------------------------------------------------------------------
# Media Serving: Clips (Range + MJPEG fallback) & Thumbnails
# -----------------------------------------------------------------------------
def _resolve_media_file(filename: str, primary_dir: str) -> Optional[str]:
    safe_name = os.path.basename(filename)
    for d in (primary_dir, UPLOADS_DIR, CLIPS_DIR, THUMBS_DIR):
        candidate = os.path.join(d, safe_name)
        if os.path.exists(candidate):
            return candidate
    return None


@app.get("/api/clips/{filename}")
def stream_clip(filename: str, request: Request):
    file_path = _resolve_media_file(filename, CLIPS_DIR)
    if not file_path:
        raise HTTPException(status_code=404, detail="Clip not found")

    file_size = os.path.getsize(file_path)
    range_header = request.headers.get("range")
    if range_header:
        byte_range = range_header.replace("bytes=", "").split("-")
        start = int(byte_range[0]) if byte_range[0] else 0
        end = int(byte_range[1]) if len(byte_range) > 1 and byte_range[1] else file_size - 1
        end = min(end, file_size - 1)
        length = end - start + 1
        with open(file_path, "rb") as f:
            f.seek(start)
            data = f.read(length)
        return Response(
            content=data,
            status_code=206,
            media_type="video/mp4",
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(length),
            },
        )

    return FileResponse(file_path, media_type="video/mp4")


@app.get("/api/clips/{filename}/mjpeg")
def stream_clip_mjpeg(filename: str):
    """Browser-universal MJPEG playback for any OpenCV-generated evidence clip."""
    file_path = _resolve_media_file(filename, CLIPS_DIR)
    if not file_path:
        raise HTTPException(status_code=404, detail="Clip not found")

    def mjpeg_frames():
        cap = cv2.VideoCapture(file_path)
        try:
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 15.0)
            delay = 1.0 / max(5.0, min(30.0, fps))
            while True:
                ret, frame = cap.read()
                if not ret or frame is None:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ret, frame = cap.read()
                    if not ret or frame is None:
                        break
                ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
                if ok:
                    yield (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n\r\n" + buf.tobytes() + b"\r\n"
                    )
                time.sleep(delay)
        finally:
            cap.release()

    return StreamingResponse(mjpeg_frames(), media_type="multipart/x-mixed-replace; boundary=frame")


@app.get("/api/thumbnails/{filename}")
def get_thumbnail(filename: str):
    file_path = _resolve_media_file(filename, THUMBS_DIR)
    if not file_path:
        raise HTTPException(status_code=404, detail="Thumbnail not found")
    return FileResponse(file_path)


@app.get("/api/media/{filename}")
def get_media_file(filename: str, request: Request):
    file_path = _resolve_media_file(filename, UPLOADS_DIR)
    if not file_path:
        raise HTTPException(status_code=404, detail="Media file not found")
    if file_path.lower().endswith((".mp4", ".avi", ".mov", ".mkv")):
        return stream_clip(filename, request)
    return FileResponse(file_path)


@app.get("/api/media/{filename}/mjpeg")
def get_media_mjpeg(filename: str):
    return stream_clip_mjpeg(filename)


# -----------------------------------------------------------------------------
# Serve Prebuilt Frontend SPA (Portable Zero-NodeJS Support)
# -----------------------------------------------------------------------------
FRONTEND_DIST_DIR = os.path.join(BASE_DIR, "frontend", "dist")


@app.get("/{full_path:path}")
def serve_spa_frontend(full_path: str):
    if full_path.startswith(("api/", "ws/")) or full_path in ("api", "ws"):
        raise HTTPException(status_code=404, detail="Endpoint not found")
    if os.path.isdir(FRONTEND_DIST_DIR):
        clean_rel = os.path.normpath(full_path).lstrip("\\/")
        candidate = os.path.abspath(os.path.join(FRONTEND_DIST_DIR, clean_rel))
        if clean_rel and candidate.startswith(os.path.abspath(FRONTEND_DIST_DIR)) and os.path.isfile(candidate):
            return FileResponse(candidate)
        index_html = os.path.join(FRONTEND_DIST_DIR, "index.html")
        if os.path.isfile(index_html):
            return FileResponse(index_html)
    raise HTTPException(status_code=404, detail="Frontend build not found; start Vite dev server or run npm run build.")


def run_api_server(host: Optional[str] = None, port: Optional[int] = None):
    import uvicorn
    h = host or os.getenv("API_HOST", "0.0.0.0")
    p = port or int(os.getenv("API_PORT", "8000"))
    print(f"[IQ_AI API] Starting FastAPI server on http://{h}:{p} ...")
    uvicorn.run(app, host=h, port=p)


if __name__ == "__main__":
    run_api_server()
