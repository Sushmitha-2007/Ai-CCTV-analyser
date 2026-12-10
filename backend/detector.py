"""
IQ AI - Object & Person Detection Engine
Integrates YOLO (Ultralytics) and high-performance OpenCV Computer Vision models.
Performs object tracking, bounding box annotation, centroid tracking, and tactical HUD overlays.
"""

import cv2
import numpy as np
import time
from typing import List, Dict, Tuple, Any, Optional

try:
    from ultralytics import YOLO
    ULTRALYTICS_AVAILABLE = True
except Exception:
    ULTRALYTICS_AVAILABLE = False


class CentroidTracker:
    """Tracks centroids of detected bounding boxes across consecutive frames."""
    def __init__(self, max_disappeared: int = 30):
        self.next_object_id = 1
        self.objects: Dict[int, Tuple[int, int]] = {}  # id -> (x, y)
        self.disappeared: Dict[int, int] = {}
        self.bboxes: Dict[int, Tuple[int, int, int, int]] = {}
        self.first_seen: Dict[int, float] = {}
        self.last_seen: Dict[int, float] = {}
        self.classes: Dict[int, str] = {}
        self.max_disappeared = max_disappeared

    def register(self, centroid: Tuple[int, int], bbox: Tuple[int, int, int, int], cls_name: str):
        oid = self.next_object_id
        self.objects[oid] = centroid
        self.bboxes[oid] = bbox
        self.disappeared[oid] = 0
        now = time.time()
        self.first_seen[oid] = now
        self.last_seen[oid] = now
        self.classes[oid] = cls_name
        self.next_object_id += 1
        return oid

    def deregister(self, object_id: int):
        self.objects.pop(object_id, None)
        self.disappeared.pop(object_id, None)
        self.bboxes.pop(object_id, None)
        self.first_seen.pop(object_id, None)
        self.last_seen.pop(object_id, None)
        self.classes.pop(object_id, None)

    def update(self, rects: List[Tuple[Tuple[int, int, int, int], str, float]]) -> List[Dict[str, Any]]:
        """
        rects: list of ((x, y, w, h), class_name, confidence)
        Returns active tracked objects list.
        """
        now = time.time()
        if len(rects) == 0:
            for oid in list(self.disappeared.keys()):
                self.disappeared[oid] += 1
                if self.disappeared[oid] > self.max_disappeared:
                    self.deregister(oid)
            return self.get_active_tracks()

        input_centroids = []
        for (x, y, w, h), _, _ in rects:
            cx = int(x + w / 2.0)
            cy = int(y + h / 2.0)
            input_centroids.append((cx, cy))

        if len(self.objects) == 0:
            for i in range(len(rects)):
                bbox, cls_name, _ = rects[i]
                self.register(input_centroids[i], bbox, cls_name)
        else:
            object_ids = list(self.objects.keys())
            existing_centroids = list(self.objects.values())

            # Distance matrix
            distances = []
            for ec in existing_centroids:
                row = []
                for ic in input_centroids:
                    d = np.linalg.norm(np.array(ec) - np.array(ic))
                    row.append(d)
                distances.append(row)

            distances = np.array(distances)
            rows = distances.min(axis=1).argsort()
            cols = distances.argmin(axis=1)[rows]

            used_rows = set()
            used_cols = set()

            for r, c in zip(rows, cols):
                if r in used_rows or c in used_cols:
                    continue
                if distances[r, c] > 120.0:  # Distance threshold
                    continue

                oid = object_ids[r]
                self.objects[oid] = input_centroids[c]
                self.bboxes[oid] = rects[c][0]
                self.classes[oid] = rects[c][1]
                self.disappeared[oid] = 0
                self.last_seen[oid] = now

                used_rows.add(r)
                used_cols.add(c)

            unused_rows = set(range(len(object_ids))) - used_rows
            unused_cols = set(range(len(input_centroids))) - used_cols

            for r in unused_rows:
                oid = object_ids[r]
                self.disappeared[oid] += 1
                if self.disappeared[oid] > self.max_disappeared:
                    self.deregister(oid)

            for c in unused_cols:
                bbox, cls_name, _ = rects[c]
                self.register(input_centroids[c], bbox, cls_name)

        return self.get_active_tracks()

    def get_active_tracks(self) -> List[Dict[str, Any]]:
        now = time.time()
        tracks = []
        for oid, centroid in self.objects.items():
            dwell = now - self.first_seen.get(oid, now)
            bbox = self.bboxes.get(oid, (centroid[0]-20, centroid[1]-20, 40, 40))
            tracks.append({
                "track_id": oid,
                "centroid": centroid,
                "bbox": bbox,
                "class_name": self.classes.get(oid, "object"),
                "dwell_time": round(dwell, 1),
                "disappeared": self.disappeared.get(oid, 0)
            })
        return tracks


class SurveillanceDetector:
    """
    Unified detector supporting:
    1. YOLOv8 (when available)
    2. OpenCV HOG + Foreground Motion Detector (instant fallback)
    """
    def __init__(self, model_name: str = "yolov8n.pt", confidence_thresh: float = 0.40):
        self.model_name = model_name
        self.confidence_thresh = confidence_thresh
        self.yolo_model = None
        self.tracker = CentroidTracker()
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(history=300, varThreshold=32, detectShadows=True)
        self.hog = None
        if hasattr(cv2, "HOGDescriptor"):
            try:
                self.hog = cv2.HOGDescriptor()
                if hasattr(cv2, "HOGDescriptor_getDefaultPeopleDetector"):
                    self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
            except Exception:
                self.hog = None

        if ULTRALYTICS_AVAILABLE:
            try:
                self.yolo_model = YOLO(model_name)
            except Exception as e:
                print(f"[Detector] Ultralytics installed but model loading failed ({e}). Using OpenCV vision fallback.")
                self.yolo_model = None
        else:
            print("[Detector] Ultralytics YOLO not yet loaded. Using OpenCV Computer Vision engine.")

    @property
    def is_yolo_active(self) -> bool:
        return self.yolo_model is not None

    def detect_frame(self, frame: np.ndarray) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Detects objects in the frame and updates tracker.
        Returns (raw_detections, tracked_objects)
        """
        raw_detections = []

        if self.yolo_model is not None:
            # YOLO detection branch
            try:
                results = self.yolo_model(frame, conf=self.confidence_thresh, verbose=False)
                for r in results:
                    boxes = r.boxes
                    for box in boxes:
                        cls_id = int(box.cls[0].item())
                        cls_name = r.names.get(cls_id, "unknown")
                        conf = float(box.conf[0].item())
                        xyxy = box.xyxy[0].cpu().numpy().astype(int)
                        x1, y1, x2, y2 = xyxy
                        w = x2 - x1
                        h = y2 - y1
                        # Filter security-relevant categories
                        if cls_name in ["person", "car", "truck", "motorcycle", "bicycle", "backpack", "suitcase", "handbag"]:
                            raw_detections.append(((int(x1), int(y1), int(w), int(h)), cls_name, conf))
            except Exception as err:
                print(f"[Detector] YOLO error: {err}")

        if len(raw_detections) == 0:
            # OpenCV Computer Vision Fallback (HOG for people + MOG2 for vehicles/bags)
            h, w = frame.shape[:2]
            # 1. HOG Person Detection (if supported by cv2 build)
            if self.hog is not None:
                try:
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    boxes, weights = self.hog.detectMultiScale(gray, winStride=(8, 8), padding=(4, 4), scale=1.05)
                    for (x, y, bw, bh), weight in zip(boxes, weights):
                        if weight > 0.3:
                            raw_detections.append(((int(x), int(y), int(bw), int(bh)), "person", float(weight)))
                except Exception:
                    pass

            # 2. Motion / Contour Detection
            fg_mask = self.bg_subtractor.apply(frame)
            _, thresh = cv2.threshold(fg_mask, 200, 255, cv2.THRESH_BINARY)
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
            dilated = cv2.dilate(thresh, kernel, iterations=2)
            contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area > 1800:
                    x, y, bw, bh = cv2.boundingRect(cnt)
                    aspect_ratio = bh / float(bw)
                    if aspect_ratio > 1.6 and bh > 60:
                        raw_detections.append(((int(x), int(y), int(bw), int(bh)), "person", 0.85))
                    elif 0.8 <= aspect_ratio <= 1.5 and 1500 < area < 10000:
                        raw_detections.append(((int(x), int(y), int(bw), int(bh)), "backpack", 0.78))
                    elif aspect_ratio < 0.9 and area > 12000:
                        raw_detections.append(((int(x), int(y), int(bw), int(bh)), "car", 0.88))
                    else:
                        raw_detections.append(((int(x), int(y), int(bw), int(bh)), "object", 0.72))

        # Update tracker
        tracked_objects = self.tracker.update(raw_detections)
        
        parsed_raw = []
        for bbox, cname, conf in raw_detections:
            parsed_raw.append({
                "bbox": bbox,
                "class_name": cname,
                "confidence": round(conf, 2)
            })

        return parsed_raw, tracked_objects

    @staticmethod
    def draw_annotations(
        frame: np.ndarray,
        tracked_objects: List[Dict[str, Any]],
        zones: Optional[List[Dict[str, Any]]] = None,
        camera_id: str = "CAM-01",
        alert_text: Optional[str] = None
    ) -> np.ndarray:
        """
        Draws tactical high-tech surveillance HUD onto the video frame:
        - Bounding boxes with corner brackets & glow
        - Dwell timer badge
        - Restricted Zone polygons
        - Tactical Camera HUD (Timecode, REC badge, Resolution, Status)
        """
        annotated = frame.copy()
        h, w = annotated.shape[:2]

        # 1. Draw Zones
        if zones:
            for zone in zones:
                pts = np.array(zone.get("polygon", []), np.int32)
                if len(pts) >= 3:
                    pts = pts.reshape((-1, 1, 2))
                    is_breached = zone.get("breached", False)
                    color = (0, 0, 240) if is_breached else (0, 200, 255) # Red if breached, Amber if safe
                    overlay = annotated.copy()
                    cv2.fillPoly(overlay, [pts], color)
                    alpha = 0.25 if is_breached else 0.15
                    cv2.addWeighted(overlay, alpha, annotated, 1 - alpha, 0, annotated)
                    cv2.polylines(annotated, [pts], True, color, 2, cv2.LINE_AA)
                    
                    # Zone label
                    zx, zy = pts[0][0]
                    zname = zone.get("name", "RESTRICTED ZONE")
                    cv2.putText(annotated, f"[ZONE] {zname}", (zx + 5, zy - 8),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)

        # 2. Draw Tracked Objects
        color_map = {
            "person": (0, 255, 128),      # High-vis Neon Green
            "car": (255, 180, 0),         # Cyan/Blue
            "truck": (255, 140, 0),
            "backpack": (0, 140, 255),    # Orange
            "suitcase": (0, 140, 255),
            "bicycle": (180, 255, 0),
            "object": (200, 200, 200)
        }

        for obj in tracked_objects:
            x, y, bw, bh = obj["bbox"]
            cls_name = obj["class_name"]
            dwell = obj.get("dwell_time", 0.0)
            track_id = obj.get("track_id", 0)

            # Warning color if dwell > 15s or suspicious
            if dwell > 15.0:
                color = (0, 0, 255)  # Crimson Alert
            else:
                color = color_map.get(cls_name, (0, 255, 255))

            # Tactical corner bracket box
            corner_len = min(15, bw // 4, bh // 4)
            cv2.rectangle(annotated, (x, y), (x + bw, y + bh), color, 1)

            # Corners
            cv2.line(annotated, (x, y), (x + corner_len, y), color, 3)
            cv2.line(annotated, (x, y), (x, y + corner_len), color, 3)
            cv2.line(annotated, (x + bw, y), (x + bw - corner_len, y), color, 3)
            cv2.line(annotated, (x + bw, y), (x + bw, y + corner_len), color, 3)
            cv2.line(annotated, (x, y + bh), (x + corner_len, y + bh), color, 3)
            cv2.line(annotated, (x, y + bh), (x, y + bh - corner_len), color, 3)
            cv2.line(annotated, (x + bw, y + bh), (x + bw - corner_len, y + bh), color, 3)
            cv2.line(annotated, (x + bw, y + bh), (x + bw, y + bh - corner_len), color, 3)

            # Centroid dot
            cx, cy = obj.get("centroid", (x + bw // 2, y + bh // 2))
            cv2.circle(annotated, (cx, cy), 3, color, -1)

            # Badge Label
            label = f"ID #{track_id:02d} | {cls_name.upper()} | {dwell:.1f}s"
            (lw, lh), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.42, 1)
            cv2.rectangle(annotated, (x, max(0, y - lh - 8)), (x + lw + 8, y), (20, 20, 20), -1)
            cv2.putText(annotated, label, (x + 4, y - 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.42, color, 1, cv2.LINE_AA)

        # 3. Tactical CCTV HUD Bar (Top)
        cv2.rectangle(annotated, (0, 0), (w, 36), (15, 17, 23), -1)
        cv2.line(annotated, (0, 36), (w, 36), (60, 60, 70), 1)

        # Blinking REC badge
        is_blink = int(time.time() * 2) % 2 == 0
        rec_color = (0, 0, 255) if is_blink else (60, 60, 180)
        cv2.circle(annotated, (20, 18), 6, rec_color, -1)
        cv2.putText(annotated, "REC", (32, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (240, 240, 240), 1, cv2.LINE_AA)

        # Camera Tag
        cv2.putText(annotated, f"FEED: {camera_id}", (85, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 230, 255), 1, cv2.LINE_AA)

        # Timecode
        now_str = time.strftime("%Y-%m-%d  %H:%M:%S")
        cv2.putText(annotated, now_str, (w - 220, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (220, 220, 220), 1, cv2.LINE_AA)

        # 4. Critical Alert Banner (if active)
        if alert_text:
            cv2.rectangle(annotated, (0, h - 38), (w, h), (0, 0, 180), -1)
            cv2.putText(annotated, f"⚠️ CRITICAL ALERT: {alert_text.upper()}", (20, h - 14),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2, cv2.LINE_AA)

        return annotated
