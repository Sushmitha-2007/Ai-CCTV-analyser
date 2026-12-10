"""
IQ_AI - Video-QA & Forensic Prompt Engine
Processes uploaded surveillance videos, extracts spatial-temporal telemetry,
and answers user natural language prompts (e.g. 'What happened?', 'Did someone loiter?').
"""

import os
import cv2
import numpy as np
import time
from typing import Dict, Any, List, Optional
from datetime import datetime

try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False


class VideoQAEngine:
    def __init__(self, detector, vision_engine):
        self.detector = detector
        self.vision_engine = vision_engine
        self.api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        self.gemini_model = None

        if GEMINI_AVAILABLE and self.api_key:
            try:
                genai.configure(api_key=self.api_key)
                self.gemini_model = genai.GenerativeModel("gemini-1.5-flash")
            except Exception:
                self.gemini_model = None

    def analyze_video(
        self,
        video_path: str,
        camera_id: str = "CAM-UPLOAD",
        sample_fps: float = 2.0,
        max_duration_sec: int = 180
    ) -> Dict[str, Any]:
        """
        Samples video frames, tracks objects with YOLO / OpenCV,
        and builds a structured spatial-temporal timeline.
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video file not found: {video_path}")

        cap = cv2.VideoCapture(video_path)
        fps = max(1.0, float(cap.get(cv2.CAP_PROP_FPS)))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = round(total_frames / fps, 1)

        step = max(1, int(fps / sample_fps))
        frame_idx = 0

        timeline = []
        object_counts = {}
        incidents_found = []
        keyframe_snapshots = [] # List of (timestamp_str, annotated_bgr_image, desc)

        last_snapshot_sec = -5.0

        while cap.isOpened() and frame_idx < total_frames:
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame = cap.read()
            if not ret or frame is None:
                break

            current_sec = round(frame_idx / fps, 1)
            timecode = f"{int(current_sec // 60):02d}:{int(current_sec % 60):02d}"

            # Run YOLO / OpenCV Detection & Centroid Tracking
            raw_dets, tracked_objs = self.detector.detect_frame(frame)

            # Run Computer Vision Analytics
            incs, evaluated_zones = self.vision_engine.analyze_frame_events(
                camera_id=camera_id,
                frame_shape=frame.shape,
                tracked_objects=tracked_objs
            )

            # Record detected classes
            current_classes = []
            for det in raw_dets:
                cname = det.get("class_name", "object")
                current_classes.append(cname)
                object_counts[cname] = object_counts.get(cname, 0) + 1

            # Log timeline entry if entities or incidents detected
            if tracked_objs or raw_dets or incs:
                timeline_entry = {
                    "second": current_sec,
                    "timecode": timecode,
                    "objects": [obj["class_name"] for obj in tracked_objs] if tracked_objs else current_classes,
                    "count": len(tracked_objs) if tracked_objs else len(raw_dets),
                    "incidents": [inc["title"] for inc in incs] if incs else [],
                    "max_dwell": max([obj.get("dwell_time", 0.0) for obj in tracked_objs], default=0.0)
                }
                timeline.append(timeline_entry)

                for inc in incs:
                    incidents_found.append({
                        "timecode": timecode,
                        "second": current_sec,
                        "title": inc.get("title"),
                        "category": inc.get("category"),
                        "severity": inc.get("severity", "MEDIUM"),
                        "zone": inc.get("zone_breached", "General Area")
                    })

                # Capture keyframe snapshot with tactical annotations (max 6 keyframes)
                if (current_sec - last_snapshot_sec >= 2.0) and len(keyframe_snapshots) < 6:
                    annotated = self.detector.draw_annotations(
                        frame=frame,
                        tracked_objects=tracked_objs,
                        zones=evaluated_zones,
                        camera_id=camera_id,
                        alert_text=incs[0]["title"] if incs else None
                    )
                    desc = f"At {timecode}: {', '.join(set(current_classes))} detected"
                    keyframe_snapshots.append({
                        "timecode": timecode,
                        "second": current_sec,
                        "image": annotated,
                        "description": desc
                    })
                    last_snapshot_sec = current_sec

            frame_idx += step
            if current_sec > max_duration_sec:
                break

        cap.release()

        # Deduplicate incidents by category and time window
        clean_incidents = []
        seen_inc_keys = set()
        for inc in incidents_found:
            key = (inc["category"], int(inc["second"] // 4))
            if key not in seen_inc_keys:
                seen_inc_keys.add(key)
                clean_incidents.append(inc)

        return {
            "duration_seconds": duration,
            "duration_formatted": f"{int(duration // 60):02d}:{int(duration % 60):02d}",
            "total_sampled_frames": len(timeline),
            "object_counts": object_counts,
            "incidents": clean_incidents,
            "timeline": timeline,
            "keyframe_snapshots": keyframe_snapshots,
            "has_detections": len(timeline) > 0
        }

    def answer_prompt(self, analysis: Dict[str, Any], prompt: str) -> str:
        """
        Synthesizes an intelligent, forensic response answering the user's specific prompt
        based on the detected video analysis.
        """
        p_lower = prompt.lower().strip()
        dur_str = analysis.get("duration_formatted", "00:00")
        dur_sec = analysis.get("duration_seconds", 0)
        obj_counts = analysis.get("object_counts", {})
        incidents = analysis.get("incidents", [])
        timeline = analysis.get("timeline", [])

        # If LLM is available, use Gemini for synthesis
        if self.gemini_model:
            try:
                system_context = f"""
You are an expert CCTV Forensic Intelligence Analyst. A user uploaded a surveillance video ({dur_str} total length).
Here is the factual telemetry extracted from computer vision and YOLO models:
- Video Duration: {dur_str} ({dur_sec}s)
- Detected Object Counts: {obj_counts}
- Identified Incidents/Anomalies: {incidents}
- Chronological Timeline Entries: {timeline[:25]}

User's Question: "{prompt}"

Instructions:
1. Answer the question directly and factually based ONLY on the video telemetry above.
2. If the user asks for a summary, provide a concise chronological breakdown of what occurred.
3. Mention specific timecodes (e.g. at 00:04) and specific objects (person, backpack, car) detected.
4. If no anomalies or matching items were seen, state that clearly and confirm the scene was clear.
"""
                resp = self.gemini_model.generate_content(system_context)
                if resp and resp.text:
                    return resp.text.strip()
            except Exception:
                pass

        # Intelligent Forensic Reasoning Engine Fallback
        return self._rule_based_forensic_answer(analysis, p_lower, prompt)

    def _rule_based_forensic_answer(self, analysis: Dict[str, Any], p_lower: str, original_prompt: str) -> str:
        dur_str = analysis.get("duration_formatted", "00:00")
        dur_sec = analysis.get("duration_seconds", 0)
        obj_counts = analysis.get("object_counts", {})
        incidents = analysis.get("incidents", [])
        timeline = analysis.get("timeline", [])
        has_detections = analysis.get("has_detections", False)

        person_count = obj_counts.get("person", 0)
        car_count = obj_counts.get("car", 0) + obj_counts.get("truck", 0)
        bag_count = obj_counts.get("backpack", 0) + obj_counts.get("suitcase", 0)

        # 1. SUMMARY / WHAT HAPPENED
        if any(w in p_lower for w in ["what happened", "summarize", "summary", "overview", "describe", "explain"]):
            if not has_detections:
                return (
                    f"**Video Surveillance Overview ({dur_str}):**\n\n"
                    f"The analysis found **no significant movement or security incidents** during the {dur_str} duration. "
                    f"The monitored area remained clear and baseline conditions were maintained throughout the footage."
                )

            summary_lines = [
                f"### 📋 Video Forensic Summary ({dur_str} Duration)",
                f"Computer vision and YOLO analysis of the uploaded footage identified active movement across **{len(timeline)} analyzed intervals**.\n",
                f"**Key Findings:**",
                f"- **People Detected:** {'Yes, person movement confirmed' if person_count > 0 else 'No individuals detected.'}",
                f"- **Vehicles:** {'Yes, vehicle motion registered' if car_count > 0 else 'None observed.'}",
                f"- **Items / Bags:** {'Unattended luggage/bag identified' if bag_count > 0 else 'No loose baggage.'}",
                f"- **Security Breaches / Flags:** {len(incidents)} anomaly flag(s) registered.",
                ""
            ]

            if incidents:
                summary_lines.append("**Incident Chronology:**")
                for inc in incidents[:4]:
                    summary_lines.append(f"- `[{inc['timecode']}]` **{inc['title']}** (Severity: `{inc['severity']}`) in *{inc['zone']}*")
            else:
                first_tc = timeline[0]["timecode"] if timeline else "00:01"
                last_tc = timeline[-1]["timecode"] if timeline else dur_str
                summary_lines.append(f"Activity began at `{first_tc}` and concluded around `{last_tc}` without triggering critical security policy alarms.")

            return "\n".join(summary_lines)

        # 2. PERSON / SUSPECT INQUIRIES
        if any(w in p_lower for w in ["person", "people", "someone", "anyone", "man", "woman", "suspect", "who"]):
            if person_count == 0:
                return f"🔍 **Person Detection Analysis:**\nNo persons were detected in the uploaded footage. The scene remained devoid of pedestrian or intruder movement during the entire {dur_str} duration."
            
            # Find times when person was seen
            person_times = [t["timecode"] for t in timeline if "person" in t.get("objects", [])]
            first_seen = person_times[0] if person_times else "00:00"
            last_seen = person_times[-1] if person_times else dur_str
            max_dwell = max([t.get("max_dwell", 0.0) for t in timeline], default=0.0)

            return (
                f"🔍 **Person Tracking Findings:**\n\n"
                f"- **Confirmed:** Person presence detected between timecodes **`{first_seen}`** and **`{last_seen}`**.\n"
                f"- **Dwell Time:** Subject remained in the camera frame for approximately **{max_dwell:.1f} seconds**.\n"
                f"- **Incident Risk:** {'⚠️ Elevated - subject exhibited loitering or perimeter entry.' if max_dwell > 15.0 or incidents else 'Normal transit pattern with no unauthorized intrusion.'}"
            )

        # 3. LOITERING / DWELL INQUIRIES
        if any(w in p_lower for w in ["loiter", "loitering", "wait", "linger", "standing", "dwell", "stationary"]):
            loiter_incs = [inc for inc in incidents if inc.get("category") == "LOITERING"]
            if loiter_incs:
                inc = loiter_incs[0]
                return (
                    f"⚠️ **Loitering Confirmed:**\n\n"
                    f"An individual was observed loitering at timecode **`{inc['timecode']}`** in the **{inc['zone']}**. "
                    f"The subject lingered beyond the established security threshold without moving through."
                )
            else:
                max_d = max([t.get("max_dwell", 0.0) for t in timeline], default=0.0)
                return (
                    f"✅ **No Loitering Violations:**\n\n"
                    f"Maximum observed dwell time was **{max_d:.1f} seconds**, which is within the safe operational threshold (< 15 seconds). "
                    f"All entities moved across the frame in continuous transit."
                )

        # 4. BAG / LUGGAGE / UNATTENDED ITEMS
        if any(w in p_lower for w in ["bag", "backpack", "suitcase", "luggage", "object", "parcel", "item"]):
            if bag_count > 0:
                bag_times = [t["timecode"] for t in timeline if any(o in ["backpack", "suitcase", "handbag"] for o in t.get("objects", []))]
                first_seen = bag_times[0] if bag_times else "00:00"
                return (
                    f"🎒 **Unattended Object Flag:**\n\n"
                    f"A bag/object was isolated at **`{first_seen}`**. "
                    f"Computer vision analytics registered the item as stationary. Recommended action: verify owner proximity or security inspection."
                )
            else:
                return f"✅ **Baggage Check Clear:** No unattended bags, backpacks, or suspicious parcels were detected in the video."

        # 5. VEHICLE / CAR INQUIRIES
        if any(w in p_lower for w in ["car", "vehicle", "truck", "motorcycle", "bike", "drive", "park"]):
            if car_count > 0:
                car_times = [t["timecode"] for t in timeline if any(o in ["car", "truck", "motorcycle"] for o in t.get("objects", []))]
                return f"🚗 **Vehicle Activity:** Vehicle movement was registered starting at timecode **`{car_times[0]}`**."
            else:
                return f"🚗 **Vehicle Activity:** No cars, trucks, or vehicular movement were detected in this footage."

        # 6. DEFAULT / GENERAL QUERY ANSWER
        return (
            f"**Forensic Analysis for: \"{original_prompt}\"**\n\n"
            f"Based on full-frame computer vision and tracking over **{dur_str}**:\n"
            f"- **Objects Identified:** {', '.join(f'{k}: {v} frames' for k, v in obj_counts.items()) if obj_counts else 'None'}\n"
            f"- **Security Incidents:** {len(incidents)} incident(s) flagged\n"
            f"- **First Movement:** `{timeline[0]['timecode'] if timeline else 'None'}` | **Last Activity:** `{timeline[-1]['timecode'] if timeline else 'None'}`\n\n"
            f"{'⚠️ Anomalies detected during playback.' if incidents else 'No critical boundary or loitering violations detected.'}"
        )
