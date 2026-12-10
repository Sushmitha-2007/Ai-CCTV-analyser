"""
IQ_AI - Real Camera Stream & WebSocket Broadcast Manager
Handles authentic OpenCV VideoCapture connections (RTSP, HTTP, USB Webcam, or real video file),
runs YOLO/OpenCV detection & VisionAnalyticsEngine on live frames, and broadcasts real-time updates.
NEVER fabricates synthetic live camera feeds when a camera source is unavailable.
"""

import asyncio
import base64
import os
import threading
import time
from typing import Any, Dict, List, Optional, Set, Tuple

import cv2
from fastapi import WebSocket

from .database import get_camera_by_id, update_camera, log_system_activity


class WebSocketHub:
    """Manages active WebSocket clients for live dashboard, alerts, and camera telemetry."""

    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)

    async def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)

    async def broadcast(self, message: Dict[str, Any]):
        targets = list(self.active_connections)
        for ws in targets:
            try:
                await ws.send_json(message)
            except Exception:
                self.active_connections.discard(ws)


ws_hub = WebSocketHub()


def _parse_source(stream_source: str):
    """Converts numeric webcam strings like '0' to int, otherwise returns string URL/path."""
    s = (stream_source or "").strip()
    if s.isdigit():
        return int(s)
    return s


def probe_camera_source(stream_source: str) -> Dict[str, Any]:
    """
    Tests whether a real OpenCV VideoCapture source (RTSP URL, HTTP stream, webcam index, or video file)
    is genuinely reachable and returning frames.
    """
    src = (stream_source or "").strip()
    if not src:
        return {
            "reachable": False,
            "reason": "No stream source configured (RTSP URL, webcam index, or video file path required).",
            "width": 0,
            "height": 0,
            "fps": 0.0,
        }

    parsed = _parse_source(src)
    if isinstance(parsed, str) and not parsed.startswith(("rtsp://", "http://", "https://")):
        if not os.path.exists(parsed):
            return {
                "reachable": False,
                "reason": f"Video file path does not exist: {parsed}",
                "width": 0,
                "height": 0,
                "fps": 0.0,
            }

    cap = cv2.VideoCapture(parsed)
    try:
        if not cap.isOpened():
            return {
                "reachable": False,
                "reason": f"OpenCV could not open stream source '{src}'.",
                "width": 0,
                "height": 0,
                "fps": 0.0,
            }
        ret, frame = cap.read()
        if not ret or frame is None:
            return {
                "reachable": False,
                "reason": f"Stream opened '{src}' but no video frame could be decoded.",
                "width": 0,
                "height": 0,
                "fps": 0.0,
            }
        h, w = frame.shape[:2]
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        return {
            "reachable": True,
            "reason": "Stream connected and decoding frames.",
            "width": int(w),
            "height": int(h),
            "fps": round(fps, 1) if fps > 0 else 25.0,
        }
    finally:
        cap.release()


class LiveCameraWorker:
    """Reads frames from a real VideoCapture source and executes AI detection."""

    def __init__(self, detector, vision_engine, event_generator, alert_dispatcher):
        self.detector = detector
        self.vision_engine = vision_engine
        self.event_generator = event_generator
        self.alert_dispatcher = alert_dispatcher
        self._detect_lock = threading.Lock()

    def process_single_frame(self, camera: Dict[str, Any], frame) -> Tuple[bytes, Dict[str, Any]]:
        camera_id = camera["camera_id"]
        ai_enabled = camera.get("ai_enabled", True)

        raw_dets = []
        tracked = []
        incidents = []
        zones = []
        alert_msg = None

        if ai_enabled:
            with self._detect_lock:
                raw_dets, tracked = self.detector.detect_frame(frame)
                incidents, zones = self.vision_engine.analyze_frame_events(
                    camera_id=camera_id,
                    frame_shape=frame.shape,
                    tracked_objects=tracked,
                )
                if incidents:
                    dispatched = self.alert_dispatcher.evaluate_and_dispatch(
                        camera_id=camera_id,
                        incidents=incidents,
                        event_generator=self.event_generator,
                        camera_meta=camera,
                    )
                    if dispatched:
                        alert_msg = dispatched[0].get("title")

            annotated = self.detector.draw_annotations(
                frame=frame,
                tracked_objects=tracked,
                zones=zones,
                camera_id=camera_id,
                alert_text=alert_msg,
            )
        else:
            annotated = frame

        ok, buf = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        jpg_bytes = buf.tobytes() if ok else b""

        people_cnt = sum(1 for d in raw_dets if d.get("class_name") == "person")
        vehicle_cnt = sum(1 for d in raw_dets if d.get("class_name") in ("car", "truck", "motorcycle", "bus"))
        avg_conf = round(sum(d.get("confidence", 0.0) for d in raw_dets) / max(1, len(raw_dets)), 2) if raw_dets else 0.0

        telemetry = {
            "camera_id": camera_id,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "people_count": people_cnt,
            "vehicle_count": vehicle_cnt,
            "total_detections": len(raw_dets),
            "avg_confidence": avg_conf,
            "detections": raw_dets,
            "tracked_objects": tracked,
            "incidents": incidents,
            "alert_triggered": alert_msg,
        }
        return jpg_bytes, telemetry

    def open_capture(self, camera: Dict[str, Any]) -> Tuple[Optional[cv2.VideoCapture], Optional[str]]:
        src = (camera.get("stream_source") or "").strip()
        if not src:
            return None, "No live stream source configured for this camera."
        parsed = _parse_source(src)
        if isinstance(parsed, str) and not parsed.startswith(("rtsp://", "http://", "https://")) and not os.path.exists(parsed):
            return None, f"Configured video source not found: {parsed}"

        cap = cv2.VideoCapture(parsed)
        if not cap.isOpened():
            cap.release()
            return None, f"Unable to open camera feed '{src}'."
        return cap, None

    def get_snapshot(self, camera_id: str) -> Tuple[Optional[bytes], Optional[Dict[str, Any]], Optional[str]]:
        cam = get_camera_by_id(camera_id)
        if not cam:
            return None, None, "Camera not found."
        cap, err = self.open_capture(cam)
        if err or cap is None:
            return None, None, err
        try:
            ret, frame = cap.read()
            if not ret or frame is None:
                return None, None, "Connected to source, but failed to capture a video frame."
            jpg_bytes, telemetry = self.process_single_frame(cam, frame)
            return jpg_bytes, telemetry, None
        finally:
            cap.release()
