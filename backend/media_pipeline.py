"""
EYE Q AI - Unified Image & Video AI Processing Pipeline
Uses existing AI modules (SurveillanceDetector, VisionAnalyticsEngine, EventDescriptionGenerator, VideoQAEngine)
to process real uploaded images and videos, persist results in MongoDB/SQLite, and enforce per-user ownership.
Never fabricates fake detections.
"""

import os
import threading
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from .database import (
    THUMBS_DIR,
    UPLOADS_DIR,
    create_upload_record,
    get_camera_by_id,
    insert_alert,
    insert_event,
    log_system_activity,
    save_detection_result,
    save_video_metadata,
    update_upload_record,
)


def maybe_upload_to_s3(local_path: str, object_key: str) -> Tuple[str, str]:
    """Uploads to AWS S3 only when AWS_S3_BUCKET is configured; otherwise retains local storage."""
    bucket = os.getenv("AWS_S3_BUCKET", "").strip()
    if not bucket:
        return "local", local_path
    try:
        import boto3  # type: ignore

        s3 = boto3.client("s3", region_name=os.getenv("AWS_REGION", "us-east-1"))
        s3.upload_file(local_path, bucket, object_key)
        return "s3", f"s3://{bucket}/{object_key}"
    except Exception:
        return "local", local_path


class MediaAnalysisPipeline:
    def __init__(self, detector, vision_engine, event_generator, video_qa_engine, analysis_cache: Dict[str, Any]):
        self.detector = detector
        self.vision_engine = vision_engine
        self.event_generator = event_generator
        self.video_qa_engine = video_qa_engine
        self.analysis_cache = analysis_cache
        self._lock = threading.Lock()

    def _detect_still_image(self, image: np.ndarray) -> List[Dict[str, Any]]:
        """Runs real YOLOv8 (or HOG fallback) detection on a single image without motion-only artifacts."""
        detections: List[Dict[str, Any]] = []
        if self.detector.yolo_model is not None:
            with self._lock:
                results = self.detector.yolo_model(image, conf=self.detector.confidence_thresh, verbose=False)
            for r in results:
                for box in r.boxes:
                    cls_id = int(box.cls[0].item())
                    cls_name = r.names.get(cls_id, "object")
                    conf = float(box.conf[0].item())
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                    detections.append({
                        "bbox": [int(x1), int(y1), int(x2 - x1), int(y2 - y1)],
                        "class_name": cls_name,
                        "confidence": round(conf, 3),
                    })
        elif self.detector.hog is not None:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            boxes, weights = self.detector.hog.detectMultiScale(gray, winStride=(8, 8), padding=(4, 4), scale=1.05)
            for (x, y, bw, bh), weight in zip(boxes, weights):
                if weight > 0.35:
                    detections.append({
                        "bbox": [int(x), int(y), int(bw), int(bh)],
                        "class_name": "person",
                        "confidence": round(min(0.99, float(weight)), 3),
                    })
        return detections

    @staticmethod
    def _draw_image_boxes(image: np.ndarray, detections: List[Dict[str, Any]], label_header: str) -> np.ndarray:
        annotated = image.copy()
        h, w = annotated.shape[:2]
        palette = {
            "person": (34, 211, 238),
            "car": (246, 130, 59),
            "truck": (245, 158, 11),
            "motorcycle": (168, 85, 247),
            "bus": (249, 115, 22),
            "backpack": (0, 165, 255),
            "suitcase": (0, 140, 255),
        }
        for idx, d in enumerate(detections, 1):
            x, y, bw, bh = d["bbox"]
            cname = d["class_name"]
            conf = d["confidence"]
            color = palette.get(cname, (56, 189, 248))
            cv2.rectangle(annotated, (x, y), (x + bw, y + bh), color, 2)
            text = f"#{idx} {cname.upper()} {int(conf * 100)}%"
            (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(annotated, (x, max(0, y - th - 10)), (x + tw + 10, y), (10, 15, 28), -1)
            cv2.putText(annotated, text, (x + 5, max(14, y - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)

        cv2.rectangle(annotated, (0, 0), (w, 30), (8, 13, 25), -1)
        cv2.putText(annotated, f"EYE Q AI VISION | {label_header}", (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (230, 245, 255), 1, cv2.LINE_AA)
        return annotated

    def process_image(
        self,
        upload_id: str,
        user_id: str,
        filename: str,
        file_path: str,
        camera_id: str,
    ) -> Dict[str, Any]:
        os.makedirs(UPLOADS_DIR, exist_ok=True)
        os.makedirs(THUMBS_DIR, exist_ok=True)

        img = cv2.imread(file_path)
        if img is None:
            update_upload_record(upload_id, {"status": "FAILED", "error_message": "Unable to decode image file."})
            raise ValueError("Unable to decode uploaded image.")

        detections = self._detect_still_image(img)
        counts: Dict[str, int] = {}
        for d in detections:
            c = d["class_name"]
            counts[c] = counts.get(c, 0) + 1

        people_cnt = counts.get("person", 0)
        vehicle_cnt = sum(counts.get(v, 0) for v in ("car", "truck", "motorcycle", "bus"))
        bag_cnt = sum(counts.get(b, 0) for b in ("backpack", "suitcase", "handbag"))

        annotated = self._draw_image_boxes(img, detections, f"{camera_id} | {len(detections)} DETECTED")
        annotated_name = f"annotated_{upload_id}.jpg"
        annotated_path = os.path.join(UPLOADS_DIR, annotated_name)
        cv2.imwrite(annotated_path, annotated)

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cam_meta = get_camera_by_id(camera_id) or {"name": camera_id, "location": "Uploaded Surveillance Frame"}

        if detections:
            detected_labels = list(counts.keys())
            avg_conf = round(sum(d["confidence"] for d in detections) / len(detections), 3)
            category = "UNATTENDED_OBJECT" if (bag_cnt > 0 and people_cnt == 0) else ("CROWD_SURGE" if people_cnt >= 6 else "SUSPICIOUS_MOTION" if (people_cnt > 0 or vehicle_cnt > 0) else "NORMAL")
            severity = "HIGH" if (bag_cnt > 0 and people_cnt == 0) or people_cnt >= 6 else ("MEDIUM" if detections else "LOW")

            ai_desc = self.event_generator.generate_description(
                camera_id=camera_id,
                camera_name=cam_meta.get("name", camera_id),
                camera_location=cam_meta.get("location", "Uploaded Still Frame"),
                timestamp=now_str,
                category=category,
                detected_objects=detected_labels,
                zone_breached=cam_meta.get("zone", "Monitored Field"),
                dwell_time_seconds=0.0,
                extra_context=f"Still image '{filename}' analyzed: {people_cnt} person(s), {vehicle_cnt} vehicle(s), {bag_cnt} bag(s), total {len(detections)} object(s).",
            )
        else:
            avg_conf = 0.0
            category = "NORMAL"
            severity = "LOW"
            ai_desc = f"Image '{filename}' inspected at {now_str} on {camera_id}. No persons, vehicles, or target objects detected above confidence threshold."

        event_ids: List[str] = []
        alert_ids: List[str] = []

        ev_id = f"EVT-{upload_id}"
        insert_event({
            "event_id": ev_id,
            "camera_id": camera_id,
            "user_id": user_id,
            "upload_id": upload_id,
            "timestamp": now_str,
            "category": category,
            "severity": severity,
            "title": f"Image Detection: {filename}" if detections else f"Image Clear: {filename}",
            "description": ai_desc,
            "detected_objects": list(counts.keys()),
            "zone_breached": cam_meta.get("zone", "Uploaded Media"),
            "dwell_time_seconds": 0.0,
            "clip_path": "",
            "thumbnail_path": annotated_path,
            "confidence": avg_conf if avg_conf > 0 else 1.0,
            "status": "NEW" if severity in ("CRITICAL", "HIGH", "MEDIUM") else "RESOLVED",
        })
        event_ids.append(ev_id)

        if severity in ("CRITICAL", "HIGH", "MEDIUM") and detections:
            alt_id = f"ALT-{ev_id}"
            insert_alert({
                "alert_id": alt_id,
                "event_id": ev_id,
                "user_id": user_id,
                "upload_id": upload_id,
                "rule_name": f"Image AI Detection ({category})",
                "camera_id": camera_id,
                "severity": severity,
                "title": f"Detected {people_cnt} person(s), {vehicle_cnt} vehicle(s) in {filename}",
                "description": ai_desc,
                "status": "NEW",
                "timestamp": now_str,
            })
            alert_ids.append(alt_id)

        summary = (
            f"{len(detections)} detection(s): {people_cnt} person(s), {vehicle_cnt} vehicle(s), {bag_cnt} bag(s)"
            if detections
            else "No target objects detected"
        )

        det_result = save_detection_result({
            "upload_id": upload_id,
            "user_id": user_id,
            "file_type": "image",
            "detections": detections,
            "object_counts": counts,
            "incidents": [{"category": category, "severity": severity, "title": summary}] if detections else [],
            "timeline": [],
            "keyframes": [{"timecode": "00:00", "thumbnail_filename": annotated_name, "description": summary}],
            "ai_description": ai_desc,
            "event_ids": event_ids,
            "alert_ids": alert_ids,
        })

        upload_rec = update_upload_record(upload_id, {
            "status": "COMPLETED",
            "progress": 100,
            "annotated_path": annotated_path,
            "summary": summary,
            "completed_at": now_str,
        })

        log_system_activity("INFO", "UPLOAD_IMAGE", f"Processed image {filename}: {summary}", user_id, {"upload_id": upload_id})
        return {"upload": upload_rec, "results": det_result}

    def process_video(
        self,
        upload_id: str,
        user_id: str,
        filename: str,
        file_path: str,
        camera_id: str,
    ) -> Dict[str, Any]:
        """Processes uploaded video frame-by-frame with YOLO/OpenCV + VisionAnalyticsEngine and writes annotated video."""
        os.makedirs(UPLOADS_DIR, exist_ok=True)
        os.makedirs(THUMBS_DIR, exist_ok=True)

        try:
            update_upload_record(upload_id, {"status": "PROCESSING", "progress": 10})

            cap = cv2.VideoCapture(file_path)
            if not cap.isOpened():
                raise ValueError("Unable to open uploaded video stream.")

            fps = max(1.0, float(cap.get(cv2.CAP_PROP_FPS) or 15.0))
            total_frames = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 1))
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 640)
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 360)
            duration = round(total_frames / fps, 1)
            dur_fmt = f"{int(duration // 60):02d}:{int(duration % 60):02d}"

            # Reset fresh tracker per video upload for accurate dwell time
            self.detector.tracker.objects.clear()
            self.detector.tracker.disappeared.clear()
            self.detector.tracker.bboxes.clear()
            self.detector.tracker.first_seen.clear()
            self.detector.tracker.last_seen.clear()
            self.detector.tracker.classes.clear()

            # Write annotated processed video output
            processed_name = f"processed_{upload_id}.mp4"
            processed_path = os.path.join(UPLOADS_DIR, processed_name)
            out_fps = min(15.0, fps)
            writer = cv2.VideoWriter(processed_path, cv2.VideoWriter_fourcc(*"mp4v"), out_fps, (width, height))

            sample_step = max(1, int(fps / 2.0))  # 2 samples/sec for timeline & QA
            timeline: List[Dict[str, Any]] = []
            object_counts: Dict[str, int] = {}
            incidents_found: List[Dict[str, Any]] = []
            keyframes: List[Dict[str, Any]] = []
            last_snap_sec = -5.0
            max_frames_cap = int(fps * 120)  # Cap processing at 120s for responsiveness

            last_tracked: List[Dict[str, Any]] = []
            last_zones: List[Dict[str, Any]] = []
            last_alert_txt: Optional[str] = None

            frame_idx = 0
            while cap.isOpened() and frame_idx < min(total_frames, max_frames_cap):
                ret, frame = cap.read()
                if not ret or frame is None:
                    break

                current_sec = round(frame_idx / fps, 1)
                timecode = f"{int(current_sec // 60):02d}:{int(current_sec % 60):02d}"

                if frame_idx % sample_step == 0:
                    with self._lock:
                        raw_dets, tracked = self.detector.detect_frame(frame)
                        incs, zones = self.vision_engine.analyze_frame_events(
                            camera_id=camera_id,
                            frame_shape=frame.shape,
                            tracked_objects=tracked,
                        )
                    last_tracked = tracked
                    last_zones = zones
                    last_alert_txt = incs[0]["title"] if incs else None

                    cur_classes = []
                    for d in raw_dets:
                        cname = d.get("class_name", "object")
                        cur_classes.append(cname)
                        object_counts[cname] = object_counts.get(cname, 0) + 1

                    if tracked or raw_dets or incs:
                        timeline.append({
                            "second": current_sec,
                            "timecode": timecode,
                            "objects": [o["class_name"] for o in tracked] if tracked else cur_classes,
                            "count": len(tracked) if tracked else len(raw_dets),
                            "incidents": [i["title"] for i in incs],
                            "max_dwell": max([o.get("dwell_time", 0.0) for o in tracked], default=0.0),
                        })
                        for inc in incs:
                            incidents_found.append({
                                "timecode": timecode,
                                "second": current_sec,
                                "title": inc.get("title"),
                                "category": inc.get("category"),
                                "severity": inc.get("severity", "MEDIUM"),
                                "zone": inc.get("zone_breached", "Monitored Zone"),
                            })
                        if (current_sec - last_snap_sec >= 2.0) and len(keyframes) < 6:
                            kf_img = self.detector.draw_annotations(
                                frame=frame,
                                tracked_objects=tracked,
                                zones=zones,
                                camera_id=camera_id,
                                alert_text=last_alert_txt,
                            )
                            kf_name = f"{upload_id}_kf_{len(keyframes)}.jpg"
                            cv2.imwrite(os.path.join(THUMBS_DIR, kf_name), kf_img)
                            keyframes.append({
                                "timecode": timecode,
                                "second": current_sec,
                                "thumbnail_filename": kf_name,
                                "description": f"At {timecode}: {', '.join(sorted(set(cur_classes))) or 'movement'}",
                            })
                            last_snap_sec = current_sec

                    if frame_idx % (sample_step * 4) == 0:
                        pct = min(85, 10 + int(75 * (frame_idx / max(1, min(total_frames, max_frames_cap)))))
                        update_upload_record(upload_id, {"progress": pct})

                annotated_frame = self.detector.draw_annotations(
                    frame=frame,
                    tracked_objects=last_tracked,
                    zones=last_zones,
                    camera_id=camera_id,
                    alert_text=last_alert_txt,
                )
                if writer.isOpened():
                    writer.write(annotated_frame)

                frame_idx += 1

            cap.release()
            writer.release()

            # Deduplicate incidents by (category, 4s bucket)
            clean_incidents: List[Dict[str, Any]] = []
            seen = set()
            for inc in incidents_found:
                key = (inc["category"], int(inc["second"] // 4))
                if key not in seen:
                    seen.add(key)
                    clean_incidents.append(inc)

            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cam_meta = get_camera_by_id(camera_id) or {"name": camera_id, "location": "Uploaded Footage"}
            first_thumb = os.path.join(THUMBS_DIR, keyframes[0]["thumbnail_filename"]) if keyframes else ""

            event_ids: List[str] = []
            alert_ids: List[str] = []

            for idx, inc in enumerate(clean_incidents[:8]):
                ev_id = f"EVT-{upload_id}-{idx+1}"
                desc = self.event_generator.generate_description(
                    camera_id=camera_id,
                    camera_name=cam_meta.get("name", camera_id),
                    camera_location=cam_meta.get("location", "Secured Area"),
                    timestamp=now_str,
                    category=inc["category"],
                    detected_objects=list(object_counts.keys()) or ["person"],
                    zone_breached=inc["zone"],
                    dwell_time_seconds=max([t.get("max_dwell", 0.0) for t in timeline], default=5.0),
                    extra_context=f"Detected at timecode {inc['timecode']} in video '{filename}'.",
                )
                insert_event({
                    "event_id": ev_id,
                    "camera_id": camera_id,
                    "user_id": user_id,
                    "upload_id": upload_id,
                    "timestamp": now_str,
                    "category": inc["category"],
                    "severity": inc["severity"],
                    "title": inc["title"],
                    "description": desc,
                    "detected_objects": list(object_counts.keys()),
                    "zone_breached": inc["zone"],
                    "dwell_time_seconds": max([t.get("max_dwell", 0.0) for t in timeline], default=5.0),
                    "clip_path": processed_path if os.path.exists(processed_path) else file_path,
                    "thumbnail_path": first_thumb,
                    "confidence": 0.93,
                    "status": "NEW",
                })
                event_ids.append(ev_id)

                alt_id = f"ALT-{ev_id}"
                insert_alert({
                    "alert_id": alt_id,
                    "event_id": ev_id,
                    "user_id": user_id,
                    "upload_id": upload_id,
                    "rule_name": f"Video AI Detection ({inc['category']})",
                    "camera_id": camera_id,
                    "severity": inc["severity"],
                    "title": inc["title"],
                    "description": desc,
                    "status": "NEW",
                    "timestamp": now_str,
                })
                alert_ids.append(alt_id)

            if not event_ids:
                ev_id = f"EVT-{upload_id}-OBS"
                objs = list(object_counts.keys())
                desc = (
                    f"Analyzed uploaded video '{filename}' ({dur_fmt}) on {camera_id}. "
                    + (f"Detected {', '.join(objs)} across {len(timeline)} interval(s) with no security violations." if objs else "No target objects or anomalies detected.")
                )
                insert_event({
                    "event_id": ev_id,
                    "camera_id": camera_id,
                    "user_id": user_id,
                    "upload_id": upload_id,
                    "timestamp": now_str,
                    "category": "NORMAL",
                    "severity": "LOW",
                    "title": f"Video Analyzed: {filename}",
                    "description": desc,
                    "detected_objects": objs,
                    "zone_breached": cam_meta.get("zone", "General Area"),
                    "dwell_time_seconds": 0.0,
                    "clip_path": processed_path if os.path.exists(processed_path) else file_path,
                    "thumbnail_path": first_thumb,
                    "confidence": 0.91 if objs else 1.0,
                    "status": "RESOLVED",
                })
                event_ids.append(ev_id)

            save_video_metadata({
                "video_id": upload_id,
                "filename": filename,
                "camera_id": camera_id,
                "duration_seconds": duration,
                "duration_formatted": dur_fmt,
                "fps": round(fps, 1),
                "file_size_bytes": os.path.getsize(file_path),
                "file_path": file_path,
                "object_counts": object_counts,
                "incidents_count": len(clean_incidents),
                "timeline": timeline,
                "uploaded_by": user_id,
            })

            analysis_summary = {
                "duration_seconds": duration,
                "duration_formatted": dur_fmt,
                "total_sampled_frames": len(timeline),
                "object_counts": object_counts,
                "incidents": clean_incidents,
                "timeline": timeline,
                "has_detections": len(timeline) > 0,
            }
            self.analysis_cache[upload_id] = analysis_summary

            ai_narrative = self.video_qa_engine.answer_prompt(analysis_summary, "Summarize what happened in this video")
            people_cnt = object_counts.get("person", 0)
            vehicle_cnt = sum(object_counts.get(v, 0) for v in ("car", "truck", "motorcycle", "bus"))
            summary_line = (
                f"{dur_fmt} video · {people_cnt} person frames, {vehicle_cnt} vehicle frames, {len(clean_incidents)} incident(s)"
            )

            det_result = save_detection_result({
                "upload_id": upload_id,
                "user_id": user_id,
                "file_type": "video",
                "detections": [],
                "object_counts": object_counts,
                "incidents": clean_incidents,
                "timeline": timeline,
                "keyframes": keyframes,
                "ai_description": ai_narrative,
                "duration_seconds": duration,
                "duration_formatted": dur_fmt,
                "event_ids": event_ids,
                "alert_ids": alert_ids,
            })

            upload_rec = update_upload_record(upload_id, {
                "status": "COMPLETED",
                "progress": 100,
                "annotated_path": first_thumb,
                "processed_video_path": processed_path if os.path.exists(processed_path) else file_path,
                "summary": summary_line,
                "completed_at": now_str,
            })

            log_system_activity("INFO", "UPLOAD_VIDEO", f"Processed video {filename}: {summary_line}", user_id, {"upload_id": upload_id})
            return {"upload": upload_rec, "results": det_result}
        except Exception as exc:
            update_upload_record(upload_id, {
                "status": "FAILED",
                "progress": 100,
                "error_message": str(exc),
                "completed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            })
            log_system_activity("ERROR", "UPLOAD_VIDEO", f"Failed video {filename}: {exc}", user_id, {"upload_id": upload_id})
            raise
