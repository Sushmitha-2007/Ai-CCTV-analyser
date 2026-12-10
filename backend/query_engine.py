"""
IQ_AI - Natural Language Processing (NLP) & Investigator Search Engine
Parses investigator queries in simple English (location, camera, time window, event type, objects),
retrieves matching events from the database, and grounds findings with timestamped video evidence clips.
"""

import re
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from .database import get_events, get_cameras


class InvestigatorQueryEngine:
    def __init__(self):
        self.camera_synonyms = {
            "CAM-01": ["cam-01", "cam 01", "cam 1", "camera 01", "camera 1", "camera-01", "main gate", "barrier", "turnstile", "entrance"],
            "CAM-02": ["cam-02", "cam 02", "cam 2", "camera 02", "camera 2", "camera-02", "vault", "basement", "secure corridor", "server room"],
            "CAM-03": ["cam-03", "cam 03", "cam 3", "camera 03", "camera 3", "camera-03", "lobby", "reception", "waiting area", "counter"],
            "CAM-04": ["cam-04", "cam 04", "cam 4", "camera 04", "camera 4", "camera-04", "east fence", "fence", "outer wall", "emergency exit", "perimeter"],
            "CAM-05": ["cam-05", "cam 05", "cam 5", "camera 05", "camera 5", "camera-05", "loading dock", "warehouse", "logistics", "bay 3", "forklift"],
            "CAM-06": ["cam-06", "cam 06", "cam 6", "camera 06", "camera 6", "camera-06", "parking", "parking area", "parking deck", "level 2", "garage", "sedan"]
        }

        self.category_keywords = {
            "INTRUSION": ["intrusion", "trespass", "breach", "fence", "scaled", "unauthorized", "hazard zone", "penetrated", "entering"],
            "LOITERING": ["loiter", "loitering", "linger", "lingering", "stationary", "dwell", "waiting", "standing"],
            "UNATTENDED_OBJECT": ["unattended", "bag", "backpack", "suitcase", "duffle", "parcel", "abandoned", "luggage"],
            "CROWD_SURGE": ["crowd", "surge", "gathering", "rush", "stampede", "congestion", "group"],
            "SUSPICIOUS_MOTION": ["suspicious", "vehicle", "vehicles", "car", "cars", "motion", "running", "erratic", "speeding", "blind spot"]
        }

        self.severity_keywords = {
            "CRITICAL": ["critical", "severe", "urgent", "emergency"],
            "HIGH": ["high", "danger", "serious"],
            "MEDIUM": ["medium", "moderate"],
            "LOW": ["low", "minor", "info"]
        }

    @staticmethod
    def _to_24h(hour: int, ampm: Optional[str]) -> int:
        if not ampm:
            return hour % 24
        ap = ampm.lower().strip()
        if ap == "pm" and hour != 12:
            return hour + 12
        if ap == "am" and hour == 12:
            return 0
        return hour % 24

    def parse_query(self, query: str) -> Dict[str, Any]:
        """
        Extracts structured intent parameters from plain English text.
        """
        q_lower = query.lower()
        extracted: Dict[str, Any] = {
            "camera_id": None,
            "category": None,
            "severity": None,
            "time_window": None,
            "hour_start": None,
            "hour_end": None,
            "search_keywords": [],
            "raw_query": query
        }

        # 1. Camera ID or Location Match (static synonyms + dynamic DB cameras)
        for cam_id, synonyms in self.camera_synonyms.items():
            for syn in synonyms:
                if syn in q_lower:
                    extracted["camera_id"] = cam_id
                    break
            if extracted["camera_id"]:
                break

        if not extracted["camera_id"]:
            try:
                for cam in get_cameras():
                    cid = cam.get("camera_id", "")
                    cname = cam.get("name", "").lower()
                    cloc = cam.get("location", "").lower()
                    if cid.lower() in q_lower or (cname and cname in q_lower) or (cloc and cloc in q_lower):
                        extracted["camera_id"] = cid
                        break
            except Exception:
                pass

        # 2. Incident Category Match
        for cat, keywords in self.category_keywords.items():
            for kw in keywords:
                if kw in q_lower:
                    extracted["category"] = cat
                    break
            if extracted["category"]:
                break

        # 3. Severity Match
        for sev, keywords in self.severity_keywords.items():
            for kw in keywords:
                if kw in q_lower:
                    extracted["severity"] = sev
                    break
            if extracted["severity"]:
                break

        # 4. Time heuristics (today, yesterday, last night, between X PM and Y PM)
        now = datetime.now()
        start_time = None
        end_time = None

        if "yesterday" in q_lower:
            start_time = (now - timedelta(days=1)).replace(hour=0, minute=0, second=0).strftime("%Y-%m-%d %H:%M:%S")
            end_time = (now - timedelta(days=1)).replace(hour=23, minute=59, second=59).strftime("%Y-%m-%d %H:%M:%S")
            extracted["time_window"] = "Yesterday"
        elif "today" in q_lower:
            start_time = now.replace(hour=0, minute=0, second=0).strftime("%Y-%m-%d %H:%M:%S")
            extracted["time_window"] = "Today"
        elif "last 24 hours" in q_lower or "past 24 hours" in q_lower:
            start_time = (now - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")
            extracted["time_window"] = "Last 24 Hours"
        elif "last night" in q_lower:
            start_time = (now - timedelta(days=1)).replace(hour=20, minute=0, second=0).strftime("%Y-%m-%d %H:%M:%S")
            end_time = now.replace(hour=6, minute=0, second=0).strftime("%Y-%m-%d %H:%M:%S")
            extracted["time_window"] = "Last Night (20:00 - 06:00)"

        # Hour-of-day window: "between 10 PM and 11 PM" / "from 1 AM to 5 AM"
        time_match = re.search(
            r"(?:between|from)\s+(\d{1,2})(?::\d{2})?\s*(am|pm)?\s+(?:and|to|-)\s+(\d{1,2})(?::\d{2})?\s*(am|pm)?",
            q_lower,
        )
        if time_match:
            h1, ap1, h2, ap2 = time_match.groups()
            ap1_eff = ap1 or ap2
            ap2_eff = ap2 or ap1
            h_start = self._to_24h(int(h1), ap1_eff)
            h_end = self._to_24h(int(h2), ap2_eff)
            extracted["hour_start"] = h_start
            extracted["hour_end"] = h_end
            extracted["time_window"] = f"{h_start:02d}:00 - {h_end:02d}:59"

        extracted["start_time"] = start_time
        extracted["end_time"] = end_time

        # Retain clean search keywords
        stop_words = {
            "show", "find", "were", "there", "what", "where", "when", "that", "this",
            "from", "with", "between", "near", "recorded", "detected", "activities", "activity",
            "incidents", "incident", "events", "event", "camera"
        }
        clean_words = [w for w in re.findall(r"\w+", q_lower) if len(w) > 2 and w not in stop_words]
        extracted["search_keywords"] = clean_words

        return extracted

    def search_evidence(self, query: str, limit: int = 12, user_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Executes multi-factor retrieval and builds RAG grounded evidence summary.
        """
        parsed = self.parse_query(query)

        # Query database with parsed filters
        candidate_events = get_events(
            camera_id=parsed["camera_id"],
            category=parsed["category"],
            severity=parsed["severity"],
            start_time=parsed["start_time"],
            end_time=parsed["end_time"],
            limit=100,
            user_id=user_id,
        )

        # Optional hour-of-day filter when "between X PM and Y PM" is specified
        if parsed["hour_start"] is not None and parsed["hour_end"] is not None and candidate_events:
            hs, he = parsed["hour_start"], parsed["hour_end"]
            hour_filtered = []
            for ev in candidate_events:
                ts = str(ev.get("timestamp", ""))
                if len(ts) >= 13:
                    try:
                        ev_hour = int(ts[11:13])
                        if hs <= he:
                            in_window = hs <= ev_hour <= he
                        else:
                            in_window = ev_hour >= hs or ev_hour <= he
                        if in_window:
                            hour_filtered.append(ev)
                    except ValueError:
                        pass
            if hour_filtered:
                candidate_events = hour_filtered

        # If structured filters were not matched, perform keyword filtering across all events
        if not candidate_events and not (parsed["camera_id"] or parsed["severity"] or parsed["start_time"]):
            all_evs = get_events(limit=100, user_id=user_id)
            q_words = set(parsed["search_keywords"])
            candidate_events = [
                ev for ev in all_evs
                if any(
                    w in f"{ev.get('title', '')} {ev.get('description', '')} {ev.get('zone_breached', '')} {ev.get('detected_objects', '')} {ev.get('category', '')}".lower()
                    for w in q_words
                )
            ]

        # Score and rank candidates based on structured + keyword overlap
        scored_events: List[Tuple[float, Dict[str, Any]]] = []
        q_words = set(parsed["search_keywords"])
        if parsed["camera_id"]:
            q_words.add(parsed["camera_id"].lower())
        if parsed["category"]:
            q_words.add(parsed["category"].lower())

        for ev in candidate_events:
            objs_str = " ".join(ev.get("detected_objects", [])) if isinstance(ev.get("detected_objects"), list) else str(ev.get("detected_objects", ""))
            text_corpus = f"{ev.get('title', '')} {ev.get('description', '')} {ev.get('zone_breached', '')} {ev.get('camera_id', '')} {ev.get('category', '')} {objs_str}".lower()
            overlap = sum(1 for w in q_words if w in text_corpus)
            base_score = 0.45 + (0.12 * overlap)

            if parsed["camera_id"] and ev.get("camera_id") == parsed["camera_id"]:
                base_score += 0.30
            if parsed["category"] and ev.get("category") == parsed["category"]:
                base_score += 0.25
            if parsed["severity"] and ev.get("severity") == parsed["severity"]:
                base_score += 0.15

            # Require minimum relevance when no strict filters were applied
            if not (parsed["camera_id"] or parsed["category"] or parsed["severity"] or parsed["start_time"]) and overlap == 0:
                continue

            match_score = min(0.99, round(base_score, 2))
            enriched = dict(ev)
            enriched["relevance_score"] = match_score
            scored_events.append((match_score, enriched))

        scored_events.sort(key=lambda x: (x[0], x[1].get("timestamp", "")), reverse=True)
        top_matches = [ev for _, ev in scored_events[:limit]]

        synthesis = self._build_synthesis_summary(query, parsed, top_matches)

        return {
            "query": query,
            "parsed_intent": parsed,
            "total_matches": len(top_matches),
            "evidence_events": top_matches,
            "investigator_summary": synthesis
        }

    def _build_synthesis_summary(self, query: str, parsed: Dict[str, Any], matches: List[Dict[str, Any]]) -> str:
        if not matches:
            return f"No matching surveillance incidents found for query: '{query}'. All indexed camera records were checked within the parsed parameters."

        count = len(matches)
        top = matches[0]
        summary_lines = [
            f"Query \"{query}\" matched {count} indexed CCTV event(s).",
            f"Primary Finding [{top.get('camera_id')}] at {top.get('timestamp')} ({top.get('severity')} — {top.get('category')} at {top.get('zone_breached')}): {top.get('description')}",
        ]
        if count > 1:
            summary_lines.append(f"Additionally, {count - 1} corroborating record(s) were retrieved with tracking confidence up to {float(top.get('confidence', 0.9)) * 100:.1f}%.")

        return " ".join(summary_lines)
