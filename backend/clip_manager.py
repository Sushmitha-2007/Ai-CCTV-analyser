"""
IQ AI - Video Clip & Evidence Manager
Handles CCTV video ingestion, temporal segment extraction, and synthetic video clip generation.
Embeds tactical telemetry, bounding boxes, and timestamped watermarks for forensic evidence retrieval.
"""

import os
import cv2
import numpy as np
import time
from datetime import datetime
from typing import Optional, Tuple
from .database import get_connection, CLIPS_DIR, THUMBS_DIR


class ClipManager:
    def __init__(self):
        os.makedirs(CLIPS_DIR, exist_ok=True)
        os.makedirs(THUMBS_DIR, exist_ok=True)

    @staticmethod
    def get_clip_filepath(event_id: str) -> str:
        return os.path.join(CLIPS_DIR, f"{event_id}.mp4")

    @staticmethod
    def get_thumbnail_filepath(event_id: str) -> str:
        return os.path.join(THUMBS_DIR, f"{event_id}.jpg")

    def create_synthetic_evidence_clip(
        self,
        event_id: str,
        camera_id: str,
        category: str,
        title: str,
        duration_seconds: int = 5,
        fps: int = 20,
        resolution: Tuple[int, int] = (640, 360)
    ) -> Tuple[str, str]:
        """
        Synthesizes a realistic surveillance video clip with motion, bounding boxes, and tactical HUD.
        Saves both .mp4 clip and .jpg keyframe thumbnail.
        """
        clip_path = self.get_clip_filepath(event_id)
        thumb_path = self.get_thumbnail_filepath(event_id)

        w, h = resolution
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(clip_path, fourcc, fps, (w, h))

        total_frames = int(duration_seconds * fps)

        # Base backdrop simulation (Security corridor / perimeter)
        base_canvas = np.zeros((h, w, 3), dtype=np.uint8)
        # Perspective floor & wall grid lines
        for y in range(h // 2, h, 25):
            cv2.line(base_canvas, (0, y), (w, y), (35, 40, 48), 1)
        for x in range(0, w, 40):
            cv2.line(base_canvas, (x, h // 2), (int((x - w / 2) * 1.5 + w / 2), h), (30, 35, 42), 1)
        # Upper ceiling/structure
        cv2.rectangle(base_canvas, (0, 0), (w, h // 3), (20, 24, 28), -1)

        # Trajectory parameters for the simulated subject
        start_x, start_y = int(w * 0.15), int(h * 0.55)
        end_x, end_y = int(w * 0.65), int(h * 0.60)

        middle_frame = None

        for f in range(total_frames):
            frame = base_canvas.copy()

            # Slight surveillance noise & vignette
            noise = np.random.normal(0, 4, (h, w, 3)).astype(np.int16)
            frame = np.clip(frame.astype(np.int16) + noise, 0, 255).astype(np.uint8)

            # Draw Restricted Zone
            zx1, zy1, zx2, zy2 = int(w * 0.4), int(h * 0.45), int(w * 0.8), int(h * 0.85)
            pts = np.array([[(zx1, zy1), (zx2, zy1), (zx2, zy2), (zx1, zy2)]], np.int32)
            zone_color = (0, 0, 220) if category in ["INTRUSION", "LOITERING"] else (0, 180, 240)
            overlay = frame.copy()
            cv2.fillPoly(overlay, pts, zone_color)
            cv2.addWeighted(overlay, 0.2, frame, 0.8, 0, frame)
            cv2.polylines(frame, pts, True, zone_color, 2)
            cv2.putText(frame, "RESTRICTED SECURITY ZONE", (zx1 + 5, zy1 - 6),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.38, zone_color, 1, cv2.LINE_AA)

            # Move subject
            progress = f / float(total_frames)
            # If loitering, linger in the middle
            if category == "LOITERING":
                cx = int(w * 0.5 + np.sin(progress * 6.28) * 10)
                cy = int(h * 0.65)
            elif category == "UNATTENDED_OBJECT":
                cx = int(w * 0.52)
                cy = int(h * 0.68)
            else:
                cx = int(start_x + (end_x - start_x) * progress)
                cy = int(start_y + (end_y - start_y) * progress)

            # Draw target entity
            bw, bh = 36, 75
            bx1, by1 = cx - bw // 2, cy - bh // 2
            
            if category == "UNATTENDED_OBJECT":
                # Static bag
                bag_w, bag_h = 24, 18
                cv2.rectangle(frame, (cx - 12, cy - 9), (cx + 12, cy + 9), (0, 140, 255), 2)
                cv2.putText(frame, "SUSPECT ITEM", (cx - 24, cy - 14),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 140, 255), 1)
            else:
                # Subject bounding box
                box_color = (0, 0, 255) if category in ["INTRUSION", "LOITERING"] else (0, 255, 128)
                cv2.rectangle(frame, (bx1, by1), (bx1 + bw, by1 + bh), box_color, 2)
                
                # Corner highlights
                c_len = 8
                cv2.line(frame, (bx1, by1), (bx1 + c_len, by1), (255, 255, 255), 2)
                cv2.line(frame, (bx1, by1), (bx1, by1 + c_len), (255, 255, 255), 2)
                
                dwell_val = round(f / fps * 3.5, 1)
                tag = f"ID#07 PERSON [{dwell_val}s]"
                cv2.putText(frame, tag, (bx1, max(12, by1 - 6)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.36, box_color, 1, cv2.LINE_AA)

            # Tactical CCTV Top HUD Bar
            cv2.rectangle(frame, (0, 0), (w, 28), (15, 17, 23), -1)
            cv2.line(frame, (0, 28), (w, 28), (60, 60, 70), 1)

            # Blinking REC indicator
            rec_blink = (f // 8) % 2 == 0
            rc = (0, 0, 255) if rec_blink else (60, 60, 150)
            cv2.circle(frame, (16, 14), 4, rc, -1)
            cv2.putText(frame, "REC", (25, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (240, 240, 240), 1)

            # Metadata tags
            cv2.putText(frame, f"CAM: {camera_id}", (65, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (0, 220, 255), 1)
            cv2.putText(frame, f"EVENT: {event_id}", (150, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (200, 200, 200), 1)
            timecode = f"2026-11-05 14:{20 + (f // 60):02d}:{f % 60:02d}"
            cv2.putText(frame, timecode, (w - 180, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (220, 220, 220), 1)

            # Alert ribbon at bottom
            cv2.rectangle(frame, (0, h - 24), (w, h), (10, 10, 180), -1)
            cv2.putText(frame, f"EVIDENCE LOG: {title[:45]}", (12, h - 7),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.36, (255, 255, 255), 1)

            out.write(frame)

            if f == total_frames // 2:
                middle_frame = frame.copy()

        out.release()

        # Save thumbnail
        if middle_frame is not None:
            cv2.imwrite(thumb_path, middle_frame)
        else:
            dummy = np.zeros((h, w, 3), dtype=np.uint8)
            cv2.imwrite(thumb_path, dummy)

        return clip_path, thumb_path

    def ensure_seed_clips(self):
        """Generates video clips and thumbnails for all seed events in database if missing."""
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT event_id, camera_id, category, title, clip_path, thumbnail_path FROM events")
        events = cursor.fetchall()

        for ev in events:
            eid = ev["event_id"]
            existing_clip = ev["clip_path"]
            existing_thumb = ev["thumbnail_path"]

            clip_file = self.get_clip_filepath(eid)
            thumb_file = self.get_thumbnail_filepath(eid)

            need_generate = False
            if not existing_clip or not os.path.exists(existing_clip):
                need_generate = True

            if need_generate:
                c_path, t_path = self.create_synthetic_evidence_clip(
                    event_id=eid,
                    camera_id=ev["camera_id"],
                    category=ev["category"],
                    title=ev["title"],
                    duration_seconds=4
                )
                cursor.execute("UPDATE events SET clip_path = ?, thumbnail_path = ? WHERE event_id = ?",
                               (c_path, t_path, eid))

        conn.commit()
        conn.close()
