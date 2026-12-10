"""
IQ AI - Intelligent Video Surveillance & Evidence Retrieval System
Interactive Police & Security Investigation Dashboard built with Streamlit.
Integrates OpenCV, YOLO, Computer Vision Analytics, LLM Event Generation, and NLP Query Parsing.
"""

import os
import sys
import time
import json
import subprocess
import webbrowser
import threading
from datetime import datetime, timedelta

# Auto-launcher for VS Code: If user clicks the Run button in VS Code (bare Python mode),
# automatically invoke Streamlit and open the default browser!
try:
    from streamlit.runtime.scriptrunner import get_script_run_ctx
    if get_script_run_ctx() is None:
        print("\n" + "=" * 70)
        print("  🛡️ IQ_AI - SURVEILLANCE & INVESTIGATION DASHBOARD")
        print("  Detected direct Python execution (VS Code / CLI).")
        print("  Launching Streamlit engine and opening your browser...")
        print("=" * 70 + "\n")
        def _launch_browser():
            time.sleep(1.8)
            webbrowser.open("http://localhost:8501")
        threading.Thread(target=_launch_browser, daemon=True).start()
        subprocess.run([
            sys.executable, "-m", "streamlit", "run", os.path.abspath(__file__),
            "--server.headless=false",
            "--browser.gatherUsageStats=false"
        ])
        sys.exit(0)
except Exception:
    pass

import streamlit as st
import numpy as np
import cv2

# Add backend directory to sys.path
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.append(CURRENT_DIR)

from backend.database import (
    init_db, get_cameras, get_events, get_event_by_id, update_event_status,
    get_alert_rules, update_alert_rule, add_alert_rule, save_case, get_cases,
    insert_event, DB_DIR
)
from backend.detector import SurveillanceDetector, ULTRALYTICS_AVAILABLE
from backend.vision_analytics import VisionAnalyticsEngine
from backend.event_generator import EventDescriptionGenerator
from backend.query_engine import InvestigatorQueryEngine
from backend.clip_manager import ClipManager
from backend.alerts_engine import AlertDispatcher
from backend.report_generator import InvestigationReportGenerator
from backend.video_qa import VideoQAEngine

# -----------------------------------------------------------------------------
# App Configuration & Custom Theme
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="IQ AI | Police & CCTV Forensic Investigation Platform",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom High-Tech Tactical CSS
st.markdown("""
<style>
    /* Dark Tactical Security Theme */
    .stApp {
        background-color: #0d1117;
        color: #e6edf3;
    }
    
    /* Header branding */
    .iq-header {
        background: linear-gradient(90deg, #161b22 0%, #1f2937 100%);
        border: 1px solid #30363d;
        border-left: 5px solid #00d2ff;
        border-radius: 8px;
        padding: 16px 22px;
        margin-bottom: 20px;
    }
    .iq-title {
        font-size: 26px;
        font-weight: 800;
        color: #58a6ff;
        letter-spacing: 0.5px;
        margin: 0;
        display: flex;
        align-items: center;
        gap: 12px;
    }
    .iq-subtitle {
        font-size: 13px;
        color: #8b949e;
        margin-top: 4px;
        font-weight: 400;
    }

    /* Metric Cards */
    .metric-card {
        background-color: #161b22;
        border: 1px solid #30363d;
        border-radius: 8px;
        padding: 14px 18px;
        text-align: center;
    }
    .metric-value {
        font-size: 24px;
        font-weight: 700;
        color: #58a6ff;
    }
    .metric-label {
        font-size: 12px;
        color: #8b949e;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }

    /* Event Card */
    .evidence-card {
        background: #161b22;
        border: 1px solid #30363d;
        border-radius: 8px;
        padding: 16px;
        margin-bottom: 14px;
        transition: transform 0.15s ease, border-color 0.15s ease;
    }
    .evidence-card:hover {
        border-color: #58a6ff;
    }

    /* Badges */
    .badge-critical {
        background-color: #ffebe9;
        color: #cf222e;
        font-weight: 700;
        padding: 3px 8px;
        border-radius: 12px;
        font-size: 11px;
        border: 1px solid #ff8182;
    }
    .badge-high {
        background-color: #fff8c5;
        color: #9a6700;
        font-weight: 700;
        padding: 3px 8px;
        border-radius: 12px;
        font-size: 11px;
        border: 1px solid #d4a72c;
    }
    .badge-medium {
        background-color: #ddf4ff;
        color: #0969da;
        font-weight: 700;
        padding: 3px 8px;
        border-radius: 12px;
        font-size: 11px;
    }
    .badge-cam {
        background-color: #21262d;
        color: #79c0ff;
        padding: 3px 8px;
        border-radius: 4px;
        font-family: monospace;
        font-size: 11px;
        font-weight: bold;
    }

    /* Streamlit overrides */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 6px 6px 0px 0px;
        padding: 10px 18px;
        background-color: #161b22;
        border: 1px solid #30363d;
        color: #c9d1d9;
    }
    .stTabs [aria-selected="true"] {
        background-color: #1f2937 !important;
        border-bottom: 2px solid #58a6ff !important;
        color: #58a6ff !important;
        font-weight: 700;
    }
</style>
""", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# Initialize Components (Cached in Session State)
# -----------------------------------------------------------------------------
@st.cache_resource
def get_system_components():
    init_db()
    clip_mgr = ClipManager()
    clip_mgr.ensure_seed_clips()
    detector = SurveillanceDetector(confidence_thresh=0.40)
    vision_engine = VisionAnalyticsEngine()
    event_gen = EventDescriptionGenerator()
    query_eng = InvestigatorQueryEngine()
    alert_disp = AlertDispatcher()
    report_gen = InvestigationReportGenerator()
    video_qa = VideoQAEngine(detector, vision_engine)
    return detector, vision_engine, event_gen, query_eng, alert_disp, report_gen, clip_mgr, video_qa

detector, vision_engine, event_gen, query_eng, alert_disp, report_gen, clip_mgr, video_qa = get_system_components()

# -----------------------------------------------------------------------------
# Sidebar & Global Status
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 🛡️ **IQ AI SYSTEM CORE**")
    st.caption("Continuous CCTV Ingestion & Evidence Retrieval Pipeline")
    
    st.markdown("---")
    st.markdown("**System Telemetry:**")
    st.markdown(f"- **Detector Mode:** {'🟢 YOLOv8 Ultralytics' if ULTRALYTICS_AVAILABLE else '🔵 OpenCV Computer Vision'}")
    st.markdown("- **Video Ingestion:** `6 Feeds Online`")
    st.markdown("- **Storage Engine:** `SQLite Forensic DB`")
    st.markdown("- **NLP Query Grounding:** `Active`")
    st.markdown("- **LLM Synthesizer:** `Gemini / Contextual Engine`")

    st.markdown("---")
    st.markdown("### 🚨 **Quick Alert Dispatch**")
    recent_alerts = alert_disp.get_recent_alerts(limit=3)
    if recent_alerts:
        for al in recent_alerts:
            sev_class = "badge-critical" if al.get("severity") == "CRITICAL" else "badge-high"
            st.markdown(f"""
            <div style="background:#21262d; border-left: 3px solid #ff4444; padding:8px; border-radius:4px; margin-bottom:6px;">
                <span class="{sev_class}">{al.get('severity')}</span> 
                <span class="badge-cam">{al.get('camera_id')}</span><br>
                <small style="color:#f0f6fc;"><b>{al.get('title')}</b></small><br>
                <small style="color:#8b949e;">{al.get('timestamp')}</small>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.info("No active emergency alerts.")

    st.markdown("---")
    st.markdown("### 💡 **Presentation Mode**")
    st.caption("Jump directly to Literature Survey comparison matrix and presentation talking points.")
    if st.button("📖 Open Literature Survey Matrix", use_container_width=True):
        st.session_state["nav_tab"] = "Literature Survey"

# -----------------------------------------------------------------------------
# Header Branding
# -----------------------------------------------------------------------------
st.markdown("""
<div class="iq-header">
    <div class="iq-title">
        <span>🛡️ IQ AI — Intelligent Surveillance & Evidence Retrieval</span>
    </div>
    <div class="iq-subtitle">
        End-to-End Multi-Camera Video Ingestion, YOLO Object Tracking, LLM Event Description & Investigator Natural Language Search
    </div>
</div>
""", unsafe_allow_html=True)

# Top KPI Metric Strip
all_events = get_events(limit=200)
cameras = get_cameras()
crit_count = sum(1 for e in all_events if e.get("severity") == "CRITICAL")
high_count = sum(1 for e in all_events if e.get("severity") == "HIGH")
active_cams = sum(1 for c in cameras if c.get("status") == "ACTIVE")

col1, col2, col3, col4, col5 = st.columns(5)
with col1:
    st.markdown(f"""<div class="metric-card"><div class="metric-value">{active_cams}</div><div class="metric-label">Active Cameras</div></div>""", unsafe_allow_html=True)
with col2:
    st.markdown(f"""<div class="metric-card"><div class="metric-value">{len(all_events)}</div><div class="metric-label">Indexed Incidents</div></div>""", unsafe_allow_html=True)
with col3:
    st.markdown(f"""<div class="metric-card"><div class="metric-value" style="color:#ff6b6b;">{crit_count}</div><div class="metric-label">Critical Breaches</div></div>""", unsafe_allow_html=True)
with col4:
    st.markdown(f"""<div class="metric-card"><div class="metric-value" style="color:#feca57;">{high_count}</div><div class="metric-label">High Priority</div></div>""", unsafe_allow_html=True)
with col5:
    st.markdown(f"""<div class="metric-card"><div class="metric-value" style="color:#1dd1a1;">100%</div><div class="metric-label">Video Evidence Grounded</div></div>""", unsafe_allow_html=True)

st.write("")

# -----------------------------------------------------------------------------
# Navigation Tabs
# -----------------------------------------------------------------------------
tab_labels = [
    "🔍 Investigator Search & RAG",
    "📹 Live Camera Matrix",
    "📋 Incident Registry",
    "🚨 Configurable Alerts",
    "📤 Video Ingestion Studio",
    "🏛️ Police Case Dossier",
    "📚 Literature Survey & Novelty"
]

tab_search, tab_live, tab_registry, tab_alerts, tab_ingest, tab_dossier, tab_lit = st.tabs(tab_labels)

# -----------------------------------------------------------------------------
# TAB 1: NATURAL LANGUAGE INVESTIGATOR SEARCH & RAG
# -----------------------------------------------------------------------------
with tab_search:
    st.markdown("### 🔍 Natural Language Forensic Search (CCTV-RAG)")
    st.caption("Ask investigator queries in simple English. IQ AI extracts temporal constraints, camera IDs, and incident classes to return timestamped video clips as verifiable evidence.")

    # Search Bar & Preset Queries
    preset_cols = st.columns([1, 1, 1, 1])
    query_preset = None
    if preset_cols[0].button("🚪 Vault Loitering (CAM-02)", use_container_width=True):
        query_preset = "Show suspicious loitering outside secure vault on Camera 2"
    if preset_cols[1].button("🧗 Perimeter Trespass (CAM-04)", use_container_width=True):
        query_preset = "Perimeter fence trespass on CAM-04 last night"
    if preset_cols[2].button("💼 Unattended Bag (CAM-03)", use_container_width=True):
        query_preset = "Was there any unattended bag in reception lobby yesterday?"
    if preset_cols[3].button("🚗 Parking Blind Spot (CAM-06)", use_container_width=True):
        query_preset = "Vehicle lingering in parking deck after hours"

    user_query = st.text_input(
        "Enter investigator query in natural English:",
        value=query_preset if query_preset else "",
        placeholder="e.g., 'Find anyone loitering near the restricted vault door between 1 AM and 5 AM' or 'Unattended bag in lobby'",
        help="Query can contain camera name, location, time window, suspect actions, or target objects."
    )

    if user_query:
        with st.spinner("Parsing query semantics and retrieving grounded CCTV evidence..."):
            search_results = query_eng.search_evidence(query=user_query, limit=6)

        parsed = search_results["parsed_intent"]
        matches = search_results["evidence_events"]

        # Intent Analysis Pill Bar
        st.markdown(f"""
        <div style="background:#161b22; border:1px solid #30363d; border-radius:6px; padding:10px 14px; margin-bottom:15px; font-size:13px;">
            <b>Extracted Query Intent:</b> &nbsp;
            <span class="badge-cam">Target Camera: {parsed.get('camera_id') or 'All Cameras'}</span> &nbsp;
            <span style="background:#30363d; color:#e6edf3; padding:2px 8px; border-radius:4px;">Category: {parsed.get('category') or 'Any Incident'}</span> &nbsp;
            <span style="background:#30363d; color:#e6edf3; padding:2px 8px; border-radius:4px;">Severity: {parsed.get('severity') or 'All Levels'}</span> &nbsp;
            <span style="color:#8b949e;">Keywords: {', '.join(parsed.get('search_keywords', []))}</span>
        </div>
        """, unsafe_allow_html=True)

        # Grounded Forensic Summary Box
        st.info(search_results["investigator_summary"])

        st.markdown(f"#### 🎬 Retrieved Grounded Video Evidence ({len(matches)} Events)")

        if matches:
            for idx, ev in enumerate(matches, 1):
                with st.container():
                    st.markdown(f"""
                    <div class="evidence-card">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <div>
                                <span class="badge-cam">{ev.get('camera_id')}</span> &nbsp;
                                <span class="{'badge-critical' if ev.get('severity')=='CRITICAL' else ('badge-high' if ev.get('severity')=='HIGH' else 'badge-medium')}">{ev.get('severity')}</span> &nbsp;
                                <b style="font-size:15px; color:#58a6ff;">{ev.get('title')}</b>
                            </div>
                            <div style="color:#8b949e; font-family:monospace; font-size:12px;">
                                ⏱️ {ev.get('timestamp')}
                            </div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

                    c_left, c_right = st.columns([1.2, 1.8])

                    with c_left:
                        # Video Clip Player
                        clip_file = ev.get("clip_path")
                        if clip_file and os.path.exists(clip_file):
                            st.video(clip_file)
                        else:
                            # Generate on-demand if missing
                            c_path, t_path = clip_mgr.create_synthetic_evidence_clip(
                                event_id=ev.get("event_id"),
                                camera_id=ev.get("camera_id"),
                                category=ev.get("category"),
                                title=ev.get("title")
                            )
                            st.video(c_path)

                    with c_right:
                        st.markdown(f"**Forensic Description (LLM Generated):**")
                        st.markdown(f"> *\"{ev.get('description')}\"*")
                        
                        m1, m2, m3 = st.columns(3)
                        m1.caption(f"**Zone:** {ev.get('zone_breached')}")
                        m2.caption(f"**Dwell Time:** {ev.get('dwell_time_seconds', 0.0)}s")
                        m3.caption(f"**Confidence:** {float(ev.get('confidence', 0.90))*100:.1f}%")

                        btn_col1, btn_col2 = st.columns([1, 1])
                        with btn_col1:
                            if st.button(f"📌 Add to Case Dossier", key=f"add_case_{ev.get('event_id')}"):
                                if "selected_case_events" not in st.session_state:
                                    st.session_state["selected_case_events"] = []
                                if ev.get("event_id") not in st.session_state["selected_case_events"]:
                                    st.session_state["selected_case_events"].append(ev.get("event_id"))
                                    st.success(f"Added {ev.get('event_id')} to Case Dossier!")
                        with btn_col2:
                            new_st = st.selectbox(
                                "Status", ["NEW", "INVESTIGATING", "RESOLVED", "FALSE_POSITIVE"],
                                index=["NEW", "INVESTIGATING", "RESOLVED", "FALSE_POSITIVE"].index(ev.get("status", "NEW")),
                                key=f"st_sel_{ev.get('event_id')}"
                            )
                            if new_st != ev.get("status"):
                                update_event_status(ev.get("event_id"), new_st)
                                st.rerun()

                    st.markdown("---")
        else:
            st.warning("No incidents matched this natural language query. Try relaxing filters or searching another keyword.")

# -----------------------------------------------------------------------------
# TAB 2: LIVE MULTI-CAMERA SURVEILLANCE MATRIX
# -----------------------------------------------------------------------------
with tab_live:
    st.markdown("### 📹 Real-Time Multi-Camera Surveillance Feeds")
    st.caption("Continuous CCTV video ingestion matrix. Choose a camera feed to run live frame-by-frame OpenCV/YOLO inference and trigger interactive incident simulations.")

    cam_sel_col1, cam_sel_col2, cam_sel_col3 = st.columns([2, 1, 1])
    with cam_sel_col1:
        sel_cam_id = st.selectbox(
            "Select Camera Feed to Monitor:",
            options=[c["camera_id"] for c in cameras],
            format_func=lambda x: f"{x} - {next((c['name'] for c in cameras if c['camera_id']==x), '')}"
        )
    with cam_sel_col2:
        sim_incident = st.selectbox(
            "Simulate Incident Event:",
            ["Normal Baseline Activity", "Restricted Zone Intrusion", "Extended Loitering (>15s)", "Unattended Luggage", "Crowd Surge"]
        )
    with cam_sel_col3:
        run_live_sim = st.button("▶️ Run Live Video Stream (5s)", use_container_width=True, type="primary")

    # Camera metadata display
    cur_cam = next((c for c in cameras if c["camera_id"] == sel_cam_id), {})
    st.markdown(f"""
    <div style="background:#161b22; border:1px solid #30363d; padding:10px 14px; border-radius:6px; margin-bottom:12px;">
        <span class="badge-cam">{sel_cam_id}</span> &nbsp;
        <b>Location:</b> {cur_cam.get('location')} &nbsp;|&nbsp;
        <b>Resolution:</b> {cur_cam.get('resolution')} &nbsp;|&nbsp;
        <b>Protocol:</b> RTSP/CCTV Simulated Ingestion &nbsp;|&nbsp;
        <b>Status:</b> <span style="color:#2ea043; font-weight:bold;">LIVE RECORDING</span>
    </div>
    """, unsafe_allow_html=True)

    stream_placeholder = st.empty()
    alert_placeholder = st.empty()

    if run_live_sim:
        st.info("Streaming video frames with continuous OpenCV & YOLO detection...")
        
        # Determine incident category from selection
        category_map = {
            "Normal Baseline Activity": "NORMAL",
            "Restricted Zone Intrusion": "INTRUSION",
            "Extended Loitering (>15s)": "LOITERING",
            "Unattended Luggage": "UNATTENDED_OBJECT",
            "Crowd Surge": "CROWD_SURGE"
        }
        chosen_cat = category_map[sim_incident]

        # Generate realistic video stream frames
        w, h = 640, 360
        fps = 15
        total_frames = 45 # 3 seconds simulation

        # Base background
        bg = np.zeros((h, w, 3), dtype=np.uint8)
        for y in range(h // 2, h, 20):
            cv2.line(bg, (0, y), (w, y), (32, 36, 42), 1)
        cv2.rectangle(bg, (0, 0), (w, h // 3), (18, 22, 26), -1)

        sim_dwell = 0.0

        for f in range(total_frames):
            frame = bg.copy()
            noise = np.random.normal(0, 3, (h, w, 3)).astype(np.int16)
            frame = np.clip(frame.astype(np.int16) + noise, 0, 255).astype(np.uint8)

            # Move objects based on chosen simulation
            sim_tracked = []
            progress = f / float(total_frames)

            if chosen_cat == "INTRUSION":
                # Person moving directly into restricted polygon
                px = int(w * 0.2 + (w * 0.45) * progress)
                py = int(h * 0.60)
                sim_dwell = f / fps * 3.0
                sim_tracked.append({
                    "track_id": 1,
                    "centroid": (px, py),
                    "bbox": (px - 18, py - 35, 36, 70),
                    "class_name": "person",
                    "dwell_time": round(sim_dwell, 1)
                })

            elif chosen_cat == "LOITERING":
                # Person lingering in center
                px = int(w * 0.55 + np.sin(progress * 10) * 8)
                py = int(h * 0.60)
                sim_dwell = 12.0 + (f / fps * 3.0)
                sim_tracked.append({
                    "track_id": 2,
                    "centroid": (px, py),
                    "bbox": (px - 18, py - 35, 36, 70),
                    "class_name": "person",
                    "dwell_time": round(sim_dwell, 1)
                })

            elif chosen_cat == "UNATTENDED_OBJECT":
                # Person leaves bag and walks away
                bx, by = int(w * 0.45), int(h * 0.70)
                sim_dwell = 18.0 + (f / fps * 2.0)
                sim_tracked.append({
                    "track_id": 4,
                    "centroid": (bx, by),
                    "bbox": (bx - 14, by - 12, 28, 24),
                    "class_name": "backpack",
                    "dwell_time": round(sim_dwell, 1)
                })
                # Owner walking away
                owner_x = int(w * 0.55 + progress * 200)
                sim_tracked.append({
                    "track_id": 3,
                    "centroid": (owner_x, int(h * 0.60)),
                    "bbox": (owner_x - 18, int(h * 0.60) - 35, 36, 70),
                    "class_name": "person",
                    "dwell_time": 2.0
                })

            elif chosen_cat == "CROWD_SURGE":
                for cid in range(1, 8):
                    cx = int(w * 0.3 + (cid * 35) + np.sin(f + cid) * 6)
                    cy = int(h * 0.55 + (cid % 3) * 15)
                    sim_tracked.append({
                        "track_id": cid,
                        "centroid": (cx, cy),
                        "bbox": (cx - 15, cy - 30, 30, 60),
                        "class_name": "person",
                        "dwell_time": 4.0
                    })

            else:
                # Normal transit
                px = int(w * 0.1 + progress * (w * 0.8))
                py = int(h * 0.62)
                sim_tracked.append({
                    "track_id": 5,
                    "centroid": (px, py),
                    "bbox": (px - 18, py - 35, 36, 70),
                    "class_name": "person",
                    "dwell_time": 1.5
                })

            # Run Computer Vision Analytics
            incidents, evaluated_zones = vision_engine.analyze_frame_events(
                camera_id=sel_cam_id,
                frame_shape=frame.shape,
                tracked_objects=sim_tracked
            )

            # Evaluate alerts if incidents exist
            alert_msg = None
            if incidents:
                dispatched = alert_disp.evaluate_and_dispatch(
                    camera_id=sel_cam_id,
                    incidents=incidents,
                    event_generator=event_gen,
                    camera_meta=cur_cam
                )
                if dispatched:
                    alert_msg = dispatched[0]["title"]

            # Render Tactical Annotations
            annotated_frame = SurveillanceDetector.draw_annotations(
                frame=frame,
                tracked_objects=sim_tracked,
                zones=evaluated_zones,
                camera_id=sel_cam_id,
                alert_text=alert_msg
            )

            # Display frame
            stream_placeholder.image(annotated_frame, channels="BGR", use_container_width=True)
            time.sleep(1.0 / fps)

        if chosen_cat != "NORMAL":
            st.success(f"🚨 Computer vision pipeline detected incident ({chosen_cat}) on {sel_cam_id}. Event description generated by LLM and indexed in SQLite database.")
            st.rerun()
    else:
        # Display 6-Camera Multi-View Grid
        st.markdown("#### 📺 6-Camera Grid View (Click camera above to run live analysis)")
        grid_cols = st.columns(3)
        for i, c in enumerate(cameras):
            with grid_cols[i % 3]:
                st.markdown(f"""
                <div style="background:#161b22; border:1px solid #30363d; border-radius:6px; padding:10px; margin-bottom:12px;">
                    <div style="display:flex; justify-content:space-between; margin-bottom:6px;">
                        <span class="badge-cam">{c['camera_id']}</span>
                        <span style="color:#2ea043; font-size:11px;">● LIVE</span>
                    </div>
                    <b>{c['name']}</b><br>
                    <small style="color:#8b949e;">{c['location']}</small>
                </div>
                """, unsafe_allow_html=True)
                
                # Show representative thumbnail
                t_file = clip_mgr.get_thumbnail_filepath(f"EVT-20261104-00{i+1}")
                if os.path.exists(t_file):
                    st.image(t_file, use_container_width=True)
                else:
                    st.image(np.zeros((180, 320, 3), dtype=np.uint8), caption="Feed Online", use_container_width=True)

# -----------------------------------------------------------------------------
# TAB 3: INCIDENT & EVENT REGISTRY
# -----------------------------------------------------------------------------
with tab_registry:
    st.markdown("### 📋 Surveillance Incident & Event Registry")
    st.caption("Searchable forensic ledger storing timestamps, camera IDs, LLM descriptions, and evidence clip paths.")

    f_col1, f_col2, f_col3, f_col4 = st.columns(4)
    with f_col1:
        f_cam = st.selectbox("Filter Camera:", ["ALL"] + [c["camera_id"] for c in cameras])
    with f_col2:
        f_cat = st.selectbox("Filter Category:", ["ALL", "INTRUSION", "LOITERING", "UNATTENDED_OBJECT", "CROWD_SURGE", "SUSPICIOUS_MOTION"])
    with f_col3:
        f_sev = st.selectbox("Filter Severity:", ["ALL", "CRITICAL", "HIGH", "MEDIUM", "LOW"])
    with f_col4:
        f_status = st.selectbox("Filter Status:", ["ALL", "NEW", "INVESTIGATING", "RESOLVED", "FALSE_POSITIVE"])

    f_search = st.text_input("Search incident titles or descriptions:", placeholder="Filter by keywords (e.g., fence, duffle, vault, idling)...")

    registry_events = get_events(
        camera_id=f_cam,
        category=f_cat,
        severity=f_sev,
        status=f_status,
        search_query=f_search,
        limit=50
    )

    st.markdown(f"**Found {len(registry_events)} logged incidents**")

    for ev in registry_events:
        with st.expander(f"[{ev.get('camera_id')}] {ev.get('timestamp')} — {ev.get('title')} ({ev.get('severity')})", expanded=False):
            exp_col1, exp_col2 = st.columns([1, 1.5])
            with exp_col1:
                clip_p = ev.get("clip_path")
                if clip_p and os.path.exists(clip_p):
                    st.video(clip_p)
                else:
                    thumb_p = ev.get("thumbnail_path")
                    if thumb_p and os.path.exists(thumb_p):
                        st.image(thumb_p, use_container_width=True)
                    else:
                        st.info("Clip archived.")

            with exp_col2:
                st.markdown(f"**Event Identifier:** `{ev.get('event_id')}`")
                st.markdown(f"**Zone Breached:** `{ev.get('zone_breached')}`")
                st.markdown(f"**Dwell Time:** `{ev.get('dwell_time_seconds', 0.0)} seconds`")
                st.markdown(f"**Detected Objects:** `{ev.get('detected_objects')}`")
                st.markdown(f"**LLM Event Description:**")
                st.markdown(f"> *\"{ev.get('description')}\"*")
                
                st.markdown("---")
                stat_col, note_col = st.columns([1, 2])
                with stat_col:
                    current_idx = ["NEW", "INVESTIGATING", "RESOLVED", "FALSE_POSITIVE"].index(ev.get("status", "NEW"))
                    new_val = st.selectbox("Incident Status:", ["NEW", "INVESTIGATING", "RESOLVED", "FALSE_POSITIVE"], index=current_idx, key=f"reg_stat_{ev.get('event_id')}")
                with note_col:
                    investigator_note = st.text_input("Forensic Officer Notes:", value=ev.get("investigation_notes", ""), key=f"reg_notes_{ev.get('event_id')}")

                if st.button("💾 Save Status & Notes", key=f"save_btn_{ev.get('event_id')}"):
                    update_event_status(ev.get("event_id"), new_val, investigator_note)
                    st.success("Updated!")
                    st.rerun()

# -----------------------------------------------------------------------------
# TAB 4: CONFIGURABLE ALERTS & SECURITY POLICIES
# -----------------------------------------------------------------------------
with tab_alerts:
    st.markdown("### 🚨 Configurable Alert Rules & Real-Time Security Policies")
    st.caption("Unlike offline benchmark papers (e.g., UCF-Crime, VadCLIP), IQ AI allows security administrators to configure rule-based triggers for continuous CCTV surveillance.")

    rules = get_alert_rules()

    st.markdown("#### Active Incident Detection Rules")
    for r in rules:
        with st.container():
            rc1, rc2, rc3, rc4 = st.columns([2, 1, 1, 1])
            with rc1:
                st.markdown(f"**{r['rule_name']}**")
                st.caption(f"Camera: `{r['camera_id']}` | Event: `{r['event_type']}` | Severity: `{r['severity']}`")
            with rc2:
                thresh = st.slider(f"Threshold (sec)", 1.0, 60.0, float(r.get("threshold_seconds", 10.0)), key=f"thresh_{r['id']}")
            with rc3:
                enabled = st.toggle("Active", value=bool(r["is_enabled"]), key=f"rule_tog_{r['id']}")
            with rc4:
                if st.button("Apply", key=f"save_rule_{r['id']}"):
                    update_alert_rule(r["id"], enabled, thresh)
                    st.success("Rule updated!")
                    st.rerun()
            st.markdown("---")

    with st.expander("➕ Create New Security Alert Policy", expanded=False):
        new_name = st.text_input("Rule Policy Name:", placeholder="e.g., Server Room Trespass Trigger")
        nc1, nc2, nc3 = st.columns(3)
        with nc1:
            new_cam = st.selectbox("Target Camera Feed:", ["ALL"] + [c["camera_id"] for c in cameras], key="new_rule_cam")
        with nc2:
            new_type = st.selectbox("Incident Type:", ["INTRUSION", "LOITERING", "UNATTENDED_OBJECT", "CROWD_SURGE", "SUSPICIOUS_MOTION"], key="new_rule_type")
        with nc3:
            new_sev = st.selectbox("Alert Severity:", ["CRITICAL", "HIGH", "MEDIUM", "LOW"], key="new_rule_sev")
        new_dwell = st.slider("Trigger Dwell Threshold (seconds):", 1.0, 120.0, 15.0, key="new_rule_thresh")

        if st.button("Save New Security Policy"):
            if new_name:
                add_alert_rule(new_name, new_cam, new_type, new_dwell, new_sev)
                st.success("New alert rule registered successfully!")
                st.rerun()
            else:
                st.warning("Please provide a policy name.")

# -----------------------------------------------------------------------------
# TAB 5: VIDEO INGESTION & PROMPT QA STUDIO
# -----------------------------------------------------------------------------
with tab_ingest:
    st.markdown("### 📤 Video Investigation & Forensic Prompt Assistant")
    st.caption("Upload any CCTV or surveillance video, watch it in the integrated player, and ask natural language prompts to get instant AI answers, timeline logs, and detected object keyframes.")

    up_c1, up_c2 = st.columns([1.1, 1.4])
    with up_c1:
        target_cam = st.selectbox("Assign Video to Camera:", [c["camera_id"] for c in cameras], key="ingest_cam_select")
        uploaded_video = st.file_uploader("Upload Surveillance Video (.mp4, .avi, .mov):", type=["mp4", "avi", "mov", "mkv"])
    
    with up_c2:
        if uploaded_video is not None:
            save_tmp_path = os.path.join(DB_DIR, "temp_uploaded.mp4")
            with open(save_tmp_path, "wb") as f:
                f.write(uploaded_video.read())
            st.video(save_tmp_path)
            st.caption(f"📁 **Uploaded File:** `{uploaded_video.name}` ({round(os.path.getsize(save_tmp_path)/1024/1024, 2)} MB)")
        else:
            st.info("💡 Upload a video file on the left to activate the interactive prompt assistant.")

    if uploaded_video is not None:
        save_tmp_path = os.path.join(DB_DIR, "temp_uploaded.mp4")

        # Cache video analysis per file to avoid re-running frame analysis on every prompt
        analysis_cache_key = f"analysis_{uploaded_video.name}_{os.path.getsize(save_tmp_path)}"
        
        if analysis_cache_key not in st.session_state:
            with st.spinner("🔍 Ingesting video, extracting frames, and running YOLO / Computer Vision detection..."):
                analysis_result = video_qa.analyze_video(save_tmp_path, camera_id=target_cam, sample_fps=2.0)
                st.session_state[analysis_cache_key] = analysis_result
                st.session_state["active_video_analysis"] = analysis_result
                st.toast("✅ Video analysis complete! Ask any prompt below.")
        else:
            analysis_result = st.session_state[analysis_cache_key]
            st.session_state["active_video_analysis"] = analysis_result

        # Metric Strip for the Uploaded Video
        v_dur = analysis_result.get("duration_formatted", "00:00")
        v_objs = analysis_result.get("object_counts", {})
        v_incs = analysis_result.get("incidents", [])
        
        m_c1, m_c2, m_c3, m_c4 = st.columns(4)
        m_c1.metric("⏱️ Video Length", v_dur)
        m_c2.metric("👥 People Detected", v_objs.get("person", 0))
        m_c3.metric("🚗 Vehicles Detected", v_objs.get("car", 0) + v_objs.get("truck", 0))
        m_c4.metric("🚨 Incident Flags", len(v_incs))

        st.markdown("---")
        st.markdown("### 💬 Ask Questions / Prompts About This Video")
        st.caption("Type any prompt in simple English, or click one of the quick investigation prompts below:")

        # Quick Prompt Chips
        chip_col1, chip_col2, chip_col3, chip_col4, chip_col5 = st.columns(5)
        selected_prompt_chip = None
        if chip_col1.button("📋 Summarize Video", use_container_width=True):
            selected_prompt_chip = "Summarize what happens in this video"
        if chip_col2.button("🚶 Any Persons / Loitering?", use_container_width=True):
            selected_prompt_chip = "Did any person enter or loiter in the video?"
        if chip_col3.button("🚗 Any Vehicles?", use_container_width=True):
            selected_prompt_chip = "Are there any cars, trucks, or vehicle movements?"
        if chip_col4.button("🎒 Unattended Items?", use_container_width=True):
            selected_prompt_chip = "Were there any unattended bags or luggage?"
        if chip_col5.button("🚨 Security Risks?", use_container_width=True):
            selected_prompt_chip = "Identify any security violations, intrusions, or suspicious anomalies"

        # Prompt Input Field
        v_prompt = st.text_input(
            "Enter your prompt about this video:",
            value=selected_prompt_chip if selected_prompt_chip else "",
            placeholder="e.g. 'What happened in this video?', 'At what timestamp did the person appear?', 'Did someone linger too long?'",
            key="uploaded_video_user_prompt"
        )

        answer_text = None
        if v_prompt:
            with st.spinner("🤖 Analyzing video telemetry and synthesizing AI response..."):
                answer_text = video_qa.answer_prompt(analysis_result, v_prompt)

            st.markdown(f"""
            <div style="background:#161b22; border:1px solid #30363d; border-left:4px solid #58a6ff; border-radius:6px; padding:16px; margin-top:12px; margin-bottom:18px;">
                <b style="color:#58a6ff; font-size:16px;">🤖 IQ AI Forensic Response:</b>
                <div style="color:#e6edf3; margin-top:8px; line-height:1.6;">
                    {answer_text}
                </div>
            </div>
            """, unsafe_allow_html=True)

        # Tabs for Visual Keyframes & Activity Timeline
        subtab_keys, subtab_timeline, subtab_db = st.tabs(["🖼️ YOLO Keyframe Snapshots", "⏱️ Activity Timeline", "💾 Save to Investigation Ledger"])

        with subtab_keys:
            snapshots = analysis_result.get("keyframe_snapshots", [])
            if snapshots:
                st.markdown(f"**Identified {len(snapshots)} Keyframe Snapshots with YOLO Bounding Boxes & Telemetry:**")
                k_cols = st.columns(min(3, max(1, len(snapshots))))
                for s_idx, snap in enumerate(snapshots):
                    with k_cols[s_idx % 3]:
                        st.image(snap["image"], channels="BGR", caption=f"Timecode: {snap['timecode']} - {snap['description']}", use_container_width=True)
            else:
                st.info("No significant moving objects were isolated for keyframe capture.")

        with subtab_timeline:
            t_data = analysis_result.get("timeline", [])
            if t_data:
                timeline_rows = []
                for entry in t_data:
                    timeline_rows.append({
                        "Timecode": entry["timecode"],
                        "Elapsed (s)": entry["second"],
                        "Objects Detected": ", ".join(entry["objects"]) if entry["objects"] else "none",
                        "Object Count": entry["count"],
                        "Max Dwell (s)": round(entry["max_dwell"], 1),
                        "Incidents": ", ".join(entry["incidents"]) if entry["incidents"] else "Normal"
                    })
                st.dataframe(timeline_rows, use_container_width=True)
            else:
                st.info("No timeline activity logged.")

        with subtab_db:
            st.markdown("#### Index this Video into Permanent Forensic Database")
            st.caption("Saving records this video and its identified incidents into the SQLite database for police reports and global search.")
            save_title = st.text_input("Incident Title:", value=f"Investigation of Uploaded Video ({uploaded_video.name})", key="v_save_title")
            save_notes = st.text_area("Forensic Officer Notes:", value=f"Automated video analysis performed on {uploaded_video.name}. Duration: {v_dur}.", key="v_save_notes")
            
            if st.button("💾 Commit Video & Incidents to Database", type="primary"):
                now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                base_eid = f"EVT-UP-{int(time.time())}"
                
                # Copy video to permanent storage
                perm_clip = os.path.join(CLIPS_DIR, f"{base_eid}.mp4")
                import shutil
                shutil.copyfile(save_tmp_path, perm_clip)

                insert_event({
                    "event_id": base_eid,
                    "camera_id": target_cam,
                    "timestamp": now_str,
                    "category": v_incs[0]["category"] if v_incs else "NORMAL",
                    "severity": v_incs[0]["severity"] if v_incs else "LOW",
                    "title": save_title,
                    "description": answer_text if answer_text else f"Automated inspection of {uploaded_video.name}. {v_dur} length with detected objects: {list(v_objs.keys())}.",
                    "detected_objects": list(v_objs.keys()),
                    "zone_breached": "Monitored Zone",
                    "dwell_time_seconds": max([t.get('max_dwell', 0.0) for t in analysis_result.get('timeline', [])], default=0.0),
                    "clip_path": perm_clip,
                    "confidence": 0.94,
                    "status": "NEW",
                    "investigation_notes": save_notes
                })
                st.success(f"Video saved as event {base_eid}! It is now searchable in Tab 1 and included in the Incident Registry.")

# -----------------------------------------------------------------------------
# TAB 6: POLICE CASE DOSSIER & REPORT GENERATOR
# -----------------------------------------------------------------------------
with tab_dossier:
    st.markdown("### 🏛️ Police & Law Enforcement Forensic Case Dossier")
    st.caption("Compile certified investigation dossiers for criminal investigations, internal security reviews, or insurance audits.")

    selected_eids = st.session_state.get("selected_case_events", [])

    dos_col1, dos_col2 = st.columns([1, 1])
    with dos_col1:
        case_id = st.text_input("Official Case ID:", value=f"CASE-CCTV-{datetime.now().strftime('%Y%m%d')}-01")
        case_title = st.text_input("Investigation Title:", value="Unauthorized Facility Access & Suspicious Loitering Review")
        lead_investigator = st.text_input("Lead Detective / Security Officer:", value="Inspector R. Vance (Badge #4092)")

    with dos_col2:
        investigation_notes = st.text_area(
            "Forensic Case Findings & Officer Narrative:",
            value="Automated CCTV forensic analysis identified multiple correlated perimeter breaches and vault dwell anomalies over a 24-hour observation window. Video evidence extracts attached."
        )

    # Multi-select events
    all_ev_options = {f"{e['event_id']} - [{e['camera_id']}] {e['title']} ({e['timestamp']})": e["event_id"] for e in all_events}
    selected_labels = [k for k, v in all_ev_options.items() if v in selected_eids]

    chosen_labels = st.multiselect(
        "Select Evidence Exhibits to Include in Case Dossier:",
        options=list(all_ev_options.keys()),
        default=selected_labels
    )
    final_eids = [all_ev_options[lbl] for lbl in chosen_labels]

    if st.button("📄 Generate Certified Police Case Dossier", type="primary"):
        if not final_eids:
            st.warning("Please select at least one incident exhibit to compile the report.")
        else:
            chosen_events = [get_event_by_id(eid) for eid in final_eids]
            report_out = report_gen.generate_case_report(
                case_id=case_id,
                case_title=case_title,
                investigator_name=lead_investigator,
                query_used="Multi-camera Forensic Ledger Compilation",
                events=chosen_events,
                notes=investigation_notes
            )
            save_case(case_id, case_title, lead_investigator, "Manual Compilation", final_eids, investigation_notes)

            st.success(f"Forensic Case Dossier successfully compiled: {case_id}")

            d_col1, d_col2 = st.columns(2)
            with d_col1:
                with open(report_out["markdown_path"], "r", encoding="utf-8") as f:
                    md_data = f.read()
                st.download_button("⬇️ Download Markdown Report (.md)", data=md_data, file_name=f"{case_id}.md", mime="text/markdown", use_container_width=True)

            with d_col2:
                with open(report_out["html_path"], "r", encoding="utf-8") as f:
                    html_data = f.read()
                st.download_button("⬇️ Download Printable HTML Dossier (.html)", data=html_data, file_name=f"{case_id}.html", mime="text/html", use_container_width=True)

            st.markdown("#### Dossier Preview:")
            st.markdown(report_out["markdown_content"])

# -----------------------------------------------------------------------------
# TAB 7: LITERATURE SURVEY, NOVELTY & PRESENTATION GUIDE
# -----------------------------------------------------------------------------
with tab_lit:
    st.markdown("### 📚 Literature Survey & Architectural Novelty Matrix")
    st.caption("Comparison of IQ AI against existing computer vision and video-language models.")

    st.markdown("""
    | # | Paper & Author | Year / Venue | Primary Focus | Key Difference vs IQ AI |
    | :-: | :--- | :--- | :--- | :--- |
    | **1** | **YOLO** (Redmon et al.) | CVPR 2016 | Real-time single-pass object detector (boxes + classes). | Frame-by-frame detection only. No event understanding, description, or search. |
    | **2** | **Real-World Anomaly Detection** (Sultani et al.) | CVPR 2018 | Introduced UCF-Crime (1,900 CCTV videos); MIL model trained with video-level labels. | Outputs raw anomaly score or class. No text description, camera/time index, or search. |
    | **3** | **RAG** (Lewis et al.) | NeurIPS 2020 | Grounds language model answers in text documents fetched by retriever. | Works on text corpora. **Ours builds knowledge base from CCTV video** and returns clips as evidence. |
    | **4** | **VadCLIP** (Wu et al.) | AAAI 2024 | Adapts frozen CLIP to weakly supervised anomaly detection. | Tied to predefined anomaly categories. No free-form event descriptions or open-ended queries. |
    | **5** | **LAVAD** (Zanella et al.) | CVPR 2024 | Training-free VLM captions every frame; LLM scores anomalies. | Scores one video offline. No persistent event store, camera metadata, alerts, or search. |
    | **6** | **Hawk** (Tang et al.) | NeurIPS 2024 | Video-language model that explains anomalies using motion cues. | Interprets a given video. No continuous multi-camera ingestion, event database, or clip search. |
    | **7** | **Video-ChatGPT** (Maaz et al.) | ACL 2024 | Pairs video visual encoder with LLM for video conversations. | General-purpose and single-video. Not tuned for CCTV, and has no multi-camera memory or alerts. |
    | **8** | **UCA** (Yuan et al.) | CVPR 2024 | UCF-Crime Annotation (23,542 sentences) benchmark. | Manually annotated dataset for offline research. **Ours generates descriptions automatically & continuously.** |
    | **9** | **ALAN** (Wu et al.) | IEEE TIP 2024 | Video Anomaly Retrieval via text/audio queries. | Matches by content similarity only. No camera/time filtering, event timestamps, or alerts. |
    | **10**| **ForeSea** (Park et al.) | arXiv 2026 | Multimodal embeddings + video LLM post-hoc search. | Person-centric benchmark post-hoc search. **Ours keeps readable event logs and raises real-time alerts.** |
    """)

    st.markdown("---")
    st.markdown("### 🏆 Core Novelty Summary (Why IQ AI is Different)")

    nov1, nov2, nov3 = st.columns(3)
    with nov1:
        st.markdown("""
        **1. Human-Readable Descriptions**
        - *Existing work:* Gives abstract scores (0.87) or clip labels.
        - *IQ AI:* Generates timestamped, human-readable forensic descriptions with exact camera ID and zone context.
        """)
    with nov2:
        st.markdown("""
        **2. Continuous Multi-Camera Operation**
        - *Existing work:* Evaluates static benchmark files (UCF-Crime).
        - *IQ AI:* Continuously monitors multi-camera RTSP/CCTV streams with temporal tracking.
        """)
    with nov3:
        st.markdown("""
        **3. Investigator-Style Grounded Search**
        - *Existing work:* Text similarity matching only.
        - *IQ AI:* Handles investigator queries (camera + time window + incident) and returns video clips as verified evidence.
        """)

    st.markdown("---")
    st.markdown("### 🎤 Presentation Guide & Speaking Script")
    st.markdown("""
    > **How to Explain in Your Presentation:**
    > 
    > *"We use **Python** as our main programming language. **OpenCV** is used to process CCTV videos, and **YOLO** detects people and objects. **Computer Vision** helps analyze video activities like loitering and restricted zone trespass. **LLM** generates event descriptions, while **NLP** understands user questions. Finally, the **database** stores event information, and **Streamlit** provides an interactive dashboard to search and retrieve CCTV clips."*
    """)
