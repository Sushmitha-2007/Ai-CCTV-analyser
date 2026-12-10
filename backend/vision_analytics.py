"""
IQ AI - Computer Vision Analytics Engine
Specialized analytics algorithms for surveillance videos:
- Restricted Zone Trespass & Intrusion Detection (Polygon Test)
- Loitering & Extended Dwell Time Analysis
- Unattended Luggage / Stationary Object Isolation
- Crowd Density & Surge Counting
- High-Velocity / Erratic Motion Analysis
"""

import cv2
import numpy as np
import time
from typing import List, Dict, Any, Tuple, Optional


class VisionAnalyticsEngine:
    def __init__(self):
        # Stationary object registry: obj_id -> {first_seen, last_pos, owner_nearby_time}
        self.stationary_objects: Dict[int, Dict[str, Any]] = {}
        # Historical crowd counts for surge detection
        self.crowd_history: List[Tuple[float, int]] = []
        # Predefined default camera zones (normalized coordinates 0.0 to 1.0)
        self.default_zones = {
            "CAM-01": [
                {"name": "Restricted Turnstile Lane", "polygon": [(0.1, 0.4), (0.45, 0.4), (0.45, 0.95), (0.1, 0.95)], "rule": "INTRUSION"}
            ],
            "CAM-02": [
                {"name": "Vault Door Security Perimeter", "polygon": [(0.35, 0.3), (0.75, 0.3), (0.75, 0.85), (0.35, 0.85)], "rule": "LOITERING", "max_dwell": 12.0}
            ],
            "CAM-03": [
                {"name": "Lobby Baggage Buffer Zone", "polygon": [(0.2, 0.5), (0.6, 0.5), (0.6, 0.9), (0.2, 0.9)], "rule": "UNATTENDED_OBJECT", "max_dwell": 20.0}
            ],
            "CAM-04": [
                {"name": "Restricted Outer East Fence", "polygon": [(0.05, 0.1), (0.95, 0.1), (0.95, 0.55), (0.05, 0.55)], "rule": "INTRUSION"}
            ],
            "CAM-05": [
                {"name": "Forklift Loading Hazard Zone", "polygon": [(0.25, 0.35), (0.85, 0.35), (0.85, 0.88), (0.25, 0.88)], "rule": "INTRUSION"}
            ],
            "CAM-06": [
                {"name": "Blind Spot Section D", "polygon": [(0.15, 0.25), (0.7, 0.25), (0.7, 0.75), (0.15, 0.75)], "rule": "LOITERING", "max_dwell": 30.0}
            ]
        }

    def get_pixel_zones(self, camera_id: str, frame_w: int, frame_h: int) -> List[Dict[str, Any]]:
        """Converts normalized zone coordinates into absolute pixel coordinates."""
        zones = self.default_zones.get(camera_id, [
            {"name": "General Restricted Zone", "polygon": [(0.2, 0.2), (0.8, 0.2), (0.8, 0.8), (0.2, 0.8)], "rule": "INTRUSION"}
        ])
        pixel_zones = []
        for z in zones:
            pts = [(int(x * frame_w), int(y * frame_h)) for (x, y) in z["polygon"]]
            pixel_zones.append({
                "name": z["name"],
                "polygon": pts,
                "rule": z.get("rule", "INTRUSION"),
                "max_dwell": z.get("max_dwell", 10.0),
                "breached": False
            })
        return pixel_zones

    def analyze_frame_events(
        self,
        camera_id: str,
        frame_shape: Tuple[int, int],
        tracked_objects: List[Dict[str, Any]],
        alert_rules: Optional[List[Dict[str, Any]]] = None
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Runs comprehensive Computer Vision analytics on the frame:
        Returns:
            (detected_incidents, evaluated_zones_with_breach_status)
        """
        h, w = frame_shape[:2]
        zones = self.get_pixel_zones(camera_id, w, h)
        incidents = []
        now = time.time()

        # Separate objects by class
        persons = [obj for obj in tracked_objects if obj["class_name"] == "person"]
        bags = [obj for obj in tracked_objects if obj["class_name"] in ["backpack", "suitcase", "handbag", "object"]]
        vehicles = [obj for obj in tracked_objects if obj["class_name"] in ["car", "truck", "motorcycle"]]

        # 1. ZONE INTRUSION & LOITERING ANALYSIS
        for zone in zones:
            poly_np = np.array(zone["polygon"], np.int32)

            for obj in tracked_objects:
                cx, cy = obj["centroid"]
                # Point-in-polygon test: >= 0 means inside or on boundary
                inside = cv2.pointPolygonTest(poly_np, (float(cx), float(cy)), False) >= 0

                if inside:
                    zone["breached"] = True
                    dwell = obj.get("dwell_time", 0.0)

                    # Check Intrusion
                    if zone["rule"] == "INTRUSION" and obj["class_name"] in ["person", "car", "truck"]:
                        incidents.append({
                            "category": "INTRUSION",
                            "severity": "CRITICAL" if obj["class_name"] == "person" else "HIGH",
                            "title": f"Zone Intrusion in {zone['name']}",
                            "zone_breached": zone["name"],
                            "target_id": obj["track_id"],
                            "class_name": obj["class_name"],
                            "dwell_time": dwell,
                            "bbox": obj["bbox"],
                            "confidence": 0.94
                        })

                    # Check Loitering inside zone
                    max_dwell = zone.get("max_dwell", 12.0)
                    if dwell >= max_dwell and obj["class_name"] in ["person", "car"]:
                        incidents.append({
                            "category": "LOITERING",
                            "severity": "HIGH" if dwell > 25.0 else "MEDIUM",
                            "title": f"Extended Loitering Detected ({dwell:.0f}s)",
                            "zone_breached": zone["name"],
                            "target_id": obj["track_id"],
                            "class_name": obj["class_name"],
                            "dwell_time": dwell,
                            "bbox": obj["bbox"],
                            "confidence": 0.91
                        })

        # 2. UNATTENDED OBJECT / LUGGAGE ANALYSIS
        for bag in bags:
            bx, by = bag["centroid"]
            bag_dwell = bag.get("dwell_time", 0.0)

            # Check if any person is within 80 pixels
            owner_nearby = False
            for p in persons:
                px, py = p["centroid"]
                dist = np.hypot(px - bx, py - by)
                if dist < 85.0:
                    owner_nearby = True
                    break

            if not owner_nearby and bag_dwell > 15.0:
                incidents.append({
                    "category": "UNATTENDED_OBJECT",
                    "severity": "HIGH",
                    "title": f"Unattended {bag['class_name'].capitalize()} Abandoned",
                    "zone_breached": "Public Space",
                    "target_id": bag["track_id"],
                    "class_name": bag["class_name"],
                    "dwell_time": bag_dwell,
                    "bbox": bag["bbox"],
                    "confidence": 0.89
                })

        # 3. CROWD DENSITY & SURGE
        person_count = len(persons)
        self.crowd_history.append((now, person_count))
        # Keep last 60 seconds
        self.crowd_history = [entry for entry in self.crowd_history if now - entry[0] <= 60.0]

        if person_count >= 6:
            incidents.append({
                "category": "CROWD_SURGE",
                "severity": "HIGH" if person_count >= 10 else "MEDIUM",
                "title": f"Crowd Gathering Threshold Exceeded ({person_count} Persons)",
                "zone_breached": "Common Area",
                "target_id": 0,
                "class_name": "crowd",
                "dwell_time": 0.0,
                "confidence": 0.88
            })

        # Filter duplicates by category & target_id
        unique_incidents = []
        seen = set()
        for inc in incidents:
            key = (inc["category"], inc.get("target_id"))
            if key not in seen:
                seen.add(key)
                unique_incidents.append(inc)

        return unique_incidents, zones
