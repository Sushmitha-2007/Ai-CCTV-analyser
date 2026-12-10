# 🛡️ IQ AI: Intelligent CCTV Surveillance & Forensic Evidence Retrieval

> **An integrated, police-oriented pipeline for continuous multi-camera CCTV video ingestion, YOLO object tracking, LLM incident description, and plain-English evidence retrieval.**

---

## 📌 Executive Summary

Traditional video surveillance archives hundreds of hours of unindexed CCTV footage. When an incident occurs, officers must manually scrub through hours of footage or rely on academic models that only produce abstract anomaly scores (e.g., 0.88) without human-readable explanations or temporal grounding.

**IQ AI** bridges this gap by creating an end-to-end pipeline:
1. **Continuous Video Ingestion:** Multi-camera CCTV video streams processed in real-time via OpenCV.
2. **Object & Suspect Tracking:** YOLO detects persons, bags, and vehicles while tracking movement across frames.
3. **Computer Vision Analytics:** Identifies restricted zone intrusions, loitering dwell times, crowd surges, and unattended luggage.
4. **LLM Event Synthesizer:** Generates timestamped, human-readable forensic descriptions with exact camera ID and zone context.
5. **CCTV-RAG Natural Language Search:** Police investigators query in plain English (e.g., *"Show suspicious loitering outside the vault between 1 AM and 5 AM"*) and receive timestamped video clips as verifiable evidence.
6. **Configurable Real-Time Alerts:** Dispatch audio-visual alerts when predefined safety thresholds are breached.
7. **Official Police Dossier Generator:** Exports certified case reports in Markdown and printable HTML.

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    subgraph Ingestion ["1. CCTV Video Ingestion & Processing"]
        CAM1["CAM-01 (Main Gate)"] --> CV["OpenCV Video Processing"]
        CAM2["CAM-02 (Secure Vault)"] --> CV
        CAM3["CAM-03 (Lobby Area)"] --> CV
        CAM4["CAM-04 (Perimeter Fence)"] --> CV
        UPL["Uploaded CCTV Video"] --> CV
    end

    subgraph Perception ["2. Computer Vision & Analytics"]
        CV --> YOLO["YOLO Object Detector (Person, Bags, Cars)"]
        YOLO --> TRACK["Centroid & Trajectory Tracker"]
        TRACK --> ANALYTICS["Vision Analytics Engine"]
        ANALYTICS -->|Point-in-Polygon| ZONE["Restricted Zone Intrusion"]
        ANALYTICS -->|Dwell Time > 15s| LOITER["Loitering Analysis"]
        ANALYTICS -->|Static Item + No Owner| BAG["Unattended Luggage"]
        ANALYTICS -->|Density Spike| CROWD["Crowd Surge Detection"]
    end

    subgraph Reasoning ["3. LLM Description & Alerts"]
        ANALYTICS --> ALERTS["Configurable Alerts Dispatcher"]
        ANALYTICS --> LLM["LLM Event Synthesizer (Gemini / Contextual Engine)"]
        LLM --> DB[("SQLite Forensic Database")]
        ALERTS --> DB
        CV --> CLIPS["Clip Manager (MP4 Evidence & Thumbnails)"]
        CLIPS --> DB
    end

    subgraph Interface ["4. Interactive Investigation Dashboard"]
        DB --> ST["Streamlit Investigation Dashboard"]
        DB --> API["FastAPI / Flask REST Server"]
        ST --> SEARCH["NLP Investigator Search (CCTV-RAG)"]
        ST --> MATRIX["Multi-Camera Live Matrix"]
        ST --> REGISTRY["Incident Registry & Filtering"]
        ST --> REPORT["Police Case Dossier Generator"]
    end
```

---

## 🛠️ Technologies Used and Their Applications

| Technology | How It Is Used in IQ AI |
| :--- | :--- |
| **Python** | Main programming language used to develop all algorithms, backend servers, and dashboards. |
| **OpenCV** | Decodes CCTV frames, extracts temporal clips, draws tactical HUD overlays, and evaluates polygon zones. |
| **YOLO** | Single-pass deep learning model detecting people, vehicles, bags, and potential threats. |
| **Computer Vision** | Analyzes video activities: dwell time calculation, stationary object isolation, and optical flow tracking. |
| **LLM (Large Language Model)** | Generates structured, timestamped, human-readable forensic descriptions for every detected event. |
| **NLP (Natural Language Processing)** | Parses investigator questions in natural English (identifying target camera, time window, and incident class). |
| **FastAPI / Flask** | Serves high-throughput REST API endpoints for events, cameras, alerts, and video evidence streaming. |
| **SQLite** | Local persistent forensic database indexing cameras, events, rules, and investigation case dossiers. |
| **Streamlit** | Powers the interactive, cybernetic investigation dashboard for officers and security analysts. |

---

## 📊 Literature Survey & Key Differences

| # | Paper & Authors | Year / Venue | What It Did | Key Difference vs IQ AI |
| :-: | :--- | :--- | :--- | :--- |
| **1** | **YOLO** (Redmon et al.) | CVPR 2016 | Real-time object detector (boxes + classes). | Frame-by-frame detection only. No event understanding, description, or search. |
| **2** | **UCF-Crime Anomaly Detection** (Sultani et al.) | CVPR 2018 | 1,900 untrimmed CCTV videos; multiple-instance learning. | Outputs raw anomaly score or class. No text description, camera/time index, or search. |
| **3** | **RAG** (Lewis et al.) | NeurIPS 2020 | Grounds language model answers in text documents. | Works on text corpora. **IQ AI builds knowledge base from CCTV video** and returns clips as evidence. |
| **4** | **VadCLIP** (Wu et al.) | AAAI 2024 | Weakly supervised anomaly detection via frozen CLIP. | Tied to predefined categories. No free-form event descriptions or open-ended queries. |
| **5** | **LAVAD** (Zanella et al.) | CVPR 2024 | VLM captions frames; LLM scores anomalies offline. | Scores one video offline. No persistent event store, camera metadata, alerts, or search. |
| **6** | **Hawk** (Tang et al.) | NeurIPS 2024 | Interactive video-language model explaining anomalies with motion cues. | Interprets a given video. No continuous multi-camera ingestion, event database, or clip search. |
| **7** | **Video-ChatGPT** (Maaz et al.) | ACL 2024 | Visual encoder + LLM for general video conversation. | General-purpose and single-video. Not tuned for CCTV, and has no multi-camera memory or alerts. |
| **8** | **UCA** (Yuan et al.) | CVPR 2024 | 23,542 sentence annotations on UCF-Crime videos. | Manually annotated benchmark for offline research. **IQ AI generates descriptions automatically & continuously.** |
| **9** | **ALAN** (Wu et al.) | IEEE TIP 2024 | Video Anomaly Retrieval via text/audio queries. | Matches by content similarity only. No camera/time filtering, event timestamps, or alerts. |
| **10**| **ForeSea** (Park et al.) | arXiv 2026 | Multimodal embeddings + video LLM post-hoc search. | Person-centric benchmark post-hoc search. **IQ AI maintains readable event logs and raises real-time alerts.** |

---

## 🚀 Quick Start Guide

### 1. Launch Interactive Streamlit Dashboard
From the project root:
```bash
run_iq_ai.bat
```
Or manually:
```bash
cd IQ_ai
python -m streamlit run app.py
```
Open your browser at `http://localhost:8501`.

### 2. Launch FastAPI REST Backend (Optional)
```bash
python -m IQ_ai.backend.api
```
The REST API will be available at `http://localhost:8000/docs` with interactive Swagger UI.

---

## 🎤 How to Explain in Your Presentation

> *"We use **Python** as our main programming language. **OpenCV** is used to process CCTV videos, and **YOLO** detects people and objects. **Computer Vision** helps analyze video activities like loitering and restricted zone trespass. **LLM** generates event descriptions, while **NLP** understands user questions. Finally, the **database** stores event information, and **Streamlit** provides an interactive dashboard to search and retrieve CCTV clips."*
"# Ai-CCTV-analyser" 
