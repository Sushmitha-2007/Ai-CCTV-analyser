"""
IQ_AI - End-to-End Integration Test Suite
Verifies FastAPI REST APIs, Auth/JWT, Dashboard KPIs, Natural Language Search,
Alert lifecycle, Camera probing (honest offline handling), Video analysis, Case reports,
and MongoDB Atlas connection error handling.
"""

import os
import sys
import cv2
import numpy as np
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from backend.api import app
from backend.database import mongo_manager

client = TestClient(app)


def test_health_and_db_status():
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ONLINE"
    assert "database" in data
    assert "mongodb" in data["database"]


def test_auth_login_profile_flow():
    # Login with seeded commander account
    res = client.post("/api/auth/login", json={
        "email": "commander@iq-ai.sec",
        "password": "Security@2026"
    })
    assert res.status_code == 200
    body = res.json()
    assert "token" in body
    assert "password_hash" not in body["user"]

    token = body["token"]
    me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["user"]["email"] == "commander@iq-ai.sec"

    # Update profile
    upd_res = client.patch(
        "/api/auth/profile",
        headers={"Authorization": f"Bearer {token}"},
        json={"department": "Metro Tactical Command"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["user"]["department"] == "Metro Tactical Command"


def test_dashboard_summary():
    res = client.get("/api/dashboard/summary")
    assert res.status_code == 200
    data = res.json()
    kpis = data["kpis"]
    assert kpis["total_cameras"] >= 6
    assert kpis["total_incidents"] >= 8
    assert isinstance(data["recent_events"], list)
    assert isinstance(data["detection_trends"], list)
    assert isinstance(data["camera_activity"], list)


def test_natural_language_search_queries():
    queries = [
        "Find suspicious activities from Camera 02",
        "Show vehicles detected near the parking area",
        "Find a person entering the main gate between 10 PM and 11 PM",
        "Unattended bag in reception lobby",
    ]
    for q in queries:
        res = client.post("/api/search", json={"query": q})
        assert res.status_code == 200
        data = res.json()
        assert data["query"] == q
        assert "parsed_intent" in data
        assert "investigator_summary" in data

    # Verify search history recorded
    hist_res = client.get("/api/search/history")
    assert hist_res.status_code == 200
    assert len(hist_res.json()["history"]) >= 4


def test_camera_probe_honest_unavailable():
    # Probe unconfigured camera should report reachable=False (no fake simulation!)
    res = client.post("/api/cameras/CAM-01/probe")
    assert res.status_code == 200
    data = res.json()
    assert data["probe"]["reachable"] is False

    # Snapshot on offline camera should return 503
    snap_res = client.get("/api/cameras/CAM-01/snapshot")
    assert snap_res.status_code == 503


def test_alert_lifecycle_and_rules():
    res = client.get("/api/alerts")
    assert res.status_code == 200
    alerts = res.json()["alerts"]
    assert len(alerts) >= 1

    target = alerts[0]
    aid = target["alert_id"]
    ack_res = client.patch(f"/api/alerts/{aid}/status", json={"status": "ACKNOWLEDGED", "actor": "Tester"})
    assert ack_res.status_code == 200
    assert ack_res.json()["alert"]["status"] == "ACKNOWLEDGED"

    rules_res = client.get("/api/rules")
    assert rules_res.status_code == 200
    assert len(rules_res.json()["rules"]) >= 5


def test_real_video_upload_analyze_and_qa(tmp_path):
    # Create a real short test MP4 file with moving box
    vid_path = tmp_path / "test_cctv.mp4"
    vw = cv2.VideoWriter(str(vid_path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (320, 240))
    for i in range(20):
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        cv2.rectangle(frame, (20 + i * 8, 60), (60 + i * 8, 190), (200, 200, 200), -1)
        vw.write(frame)
    vw.release()

    with open(vid_path, "rb") as f:
        res = client.post(
            "/api/videos/analyze",
            data={"camera_id": "CAM-01"},
            files={"file": ("test_cctv.mp4", f, "video/mp4")},
        )
    assert res.status_code == 200
    data = res.json()
    assert "video_id" in data
    vid_id = data["video_id"]

    # Ask prompt about analyzed video
    qa_res = client.post("/api/videos/ask", json={"video_id": vid_id, "prompt": "Summarize what happened in this video"})
    assert qa_res.status_code == 200
    assert len(qa_res.json()["answer"]) > 10


def test_case_report_generation():
    evs = client.get("/api/events?limit=2").json()["events"]
    res = client.post("/api/case/report", json={
        "case_id": "CASE-VERIFY-01",
        "title": "Automated Verification Case",
        "investigator": "QA Officer",
        "event_ids": [e["event_id"] for e in evs],
    })
    assert res.status_code == 200
    assert res.json()["case_id"] == "CASE-VERIFY-01"

    dl_html = client.get("/api/case/report/CASE-VERIFY-01/download?format=html")
    assert dl_html.status_code == 200


def test_mongo_error_handling():
    # Verify invalid URI diagnostic without leaving active manager broken
    from backend.mongo_db import MongoAtlasManager

    temp_mgr = MongoAtlasManager()
    ok, err = temp_mgr.connect(
        custom_uri="mongodb+srv://invalid:invalid@nonexistent.example.mongodb.net/?retryWrites=true"
    )
    assert ok is False
    assert err is not None
    assert temp_mgr.last_diagnostic.get("category") in {
        "DNS_OR_URI_CONFIGURATION_ERROR",
        "NETWORK_OR_IP_ALLOWLIST_ERROR",
        "TLS_CERTIFICATE_ERROR",
        "AUTHENTICATION_ERROR",
        "UNKNOWN_CONNECTION_ERROR",
    }
    assert temp_mgr.last_diagnostic.get("remediation")


def test_db_health_endpoint():
    res = client.get("/api/health/db")
    assert res.status_code == 200
    data = res.json()
    assert data["healthy"] is True
    assert data["active_engine"] == "mongodb_atlas"
    assert data["mongodb"]["connected"] is True
    assert isinstance(data["ping_ms"], (int, float))
    assert "uploaded_files" in data["mongodb"]["collections"]
    assert "detection_results" in data["mongodb"]["collections"]


def test_upload_image_video_and_user_isolation(tmp_path):
    # Unauthenticated upload must be rejected
    unauth = client.post(
        "/api/uploads/image",
        files={"file": ("x.jpg", b"not-used", "image/jpeg")},
    )
    assert unauth.status_code == 401

    # Login User 1 (seeded commander)
    login1 = client.post(
        "/api/auth/login",
        json={"email": "commander@iq-ai.sec", "password": "Security@2026"},
    )
    assert login1.status_code == 200
    token1 = login1.json()["token"]
    headers1 = {"Authorization": f"Bearer {token1}"}

    # Register User 2 for strict isolation verification
    import uuid

    u2_suffix = uuid.uuid4().hex[:6]
    u2_email = f"analyst_{u2_suffix}@eyeq-ai.sec"
    reg2 = client.post(
        "/api/auth/register",
        json={
            "username": f"analyst_{u2_suffix}",
            "full_name": "Isolation Analyst",
            "email": u2_email,
            "password": "Password123!",
        },
    )
    assert reg2.status_code == 200
    token2 = reg2.json()["token"]
    headers2 = {"Authorization": f"Bearer {token2}"}

    # Create a real synthetic JPEG image (640x480 with clear person-like silhouette)
    img_path = tmp_path / "gate_scene.jpg"
    img = np.full((480, 640, 3), 30, dtype=np.uint8)
    cv2.rectangle(img, (260, 120), (340, 380), (220, 220, 230), -1)
    cv2.circle(img, (300, 95), 25, (210, 190, 180), -1)
    cv2.imwrite(str(img_path), img)

    with open(img_path, "rb") as f:
        up_img = client.post(
            "/api/uploads/image",
            headers=headers1,
            data={"camera_id": "CAM-01"},
            files={"file": ("gate_scene.jpg", f, "image/jpeg")},
        )
    assert up_img.status_code == 200
    img_data = up_img.json()
    img_upload_id = img_data["upload"]["upload_id"]
    assert img_data["upload"]["status"] == "COMPLETED"
    assert img_data["upload"]["annotated_path"]
    assert img_data["results"]["ai_description"]
    assert isinstance(img_data["results"]["detections"], list)

    # Fetch annotated image via /api/media/
    ann_file = os.path.basename(img_data["upload"]["annotated_path"])
    media_res = client.get(f"/api/media/{ann_file}")
    assert media_res.status_code == 200
    assert len(media_res.content) > 500

    # Create a real synthetic MP4 video and analyze synchronously
    vid_path = tmp_path / "corridor_clip.mp4"
    vw = cv2.VideoWriter(str(vid_path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (320, 240))
    for i in range(18):
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        cv2.rectangle(frame, (20 + i * 8, 50), (70 + i * 8, 190), (230, 230, 230), -1)
        vw.write(frame)
    vw.release()

    with open(vid_path, "rb") as f:
        up_vid = client.post(
            "/api/uploads/video?sync=true",
            headers=headers1,
            data={"camera_id": "CAM-02"},
            files={"file": ("corridor_clip.mp4", f, "video/mp4")},
        )
    assert up_vid.status_code == 200
    vid_data = up_vid.json()
    vid_upload_id = vid_data["upload"]["upload_id"]
    assert vid_data["upload"]["status"] == "COMPLETED"
    assert vid_data["upload"]["processed_video_path"]
    assert isinstance(vid_data["results"]["timeline"], list)

    # Owner can fetch status & results & list uploads
    list1 = client.get("/api/uploads", headers=headers1)
    assert list1.status_code == 200
    ids1 = [u["upload_id"] for u in list1.json()["uploads"]]
    assert img_upload_id in ids1
    assert vid_upload_id in ids1

    res1 = client.get(f"/api/uploads/{vid_upload_id}/results", headers=headers1)
    assert res1.status_code == 200
    assert res1.json()["upload"]["upload_id"] == vid_upload_id

    # User 2 CANNOT see User 1's uploads or access status/results/QA/delete
    list2 = client.get("/api/uploads", headers=headers2)
    assert list2.status_code == 200
    ids2 = [u["upload_id"] for u in list2.json()["uploads"]]
    assert img_upload_id not in ids2
    assert vid_upload_id not in ids2

    assert client.get(f"/api/uploads/{img_upload_id}/status", headers=headers2).status_code == 403
    assert client.get(f"/api/uploads/{vid_upload_id}/results", headers=headers2).status_code == 403
    assert client.delete(f"/api/uploads/{img_upload_id}", headers=headers2).status_code == 403
    assert (
        client.post(
            "/api/videos/ask",
            headers=headers2,
            json={"video_id": vid_upload_id, "prompt": "What happened?"},
        ).status_code
        == 403
    )

    # User 1 CAN ask Video-QA & delete their own uploads
    qa_owner = client.post(
        "/api/videos/ask",
        headers=headers1,
        json={"video_id": vid_upload_id, "prompt": "Summarize detected activity"},
    )
    assert qa_owner.status_code == 200
    assert qa_owner.json()["answer"]

    del_img = client.delete(f"/api/uploads/{img_upload_id}", headers=headers1)
    assert del_img.status_code == 200
    assert client.get(f"/api/uploads/{img_upload_id}/results", headers=headers1).status_code == 404

    del_vid = client.delete(f"/api/uploads/{vid_upload_id}", headers=headers1)
    assert del_vid.status_code == 200
