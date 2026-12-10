# 🎤 IQ AI: Presentation & Defense Guide

## 1. Project Overview & Elevator Pitch

> *"IQ AI is an end-to-end intelligent CCTV surveillance and evidence retrieval system for police, forensic investigators, and security operations centers. Unlike traditional CCTV systems that record petabytes of unindexed video or research papers that only output raw anomaly scores, IQ AI continuously monitors multi-camera feeds, tracks objects with YOLO and OpenCV, generates human-readable timestamped incident logs with LLMs, and empowers investigators to search security footage in plain English with video clips returned as verifiable evidence."*

---

## 2. Technologies Used and Their Applications

| Technology | How it is used in IQ AI |
| :--- | :--- |
| **Python** | Main programming language used to build the core pipeline, detector, and data engines. |
| **OpenCV** | Ingests and processes CCTV video frames, draws tactical HUDs, and verifies restricted zone polygons. |
| **YOLO** | Real-time object and person detector identifying suspects, vehicles, backpacks, and luggage. |
| **Computer Vision** | Tracks motion, computes dwell time (loitering), detects zone trespassing, and isolates abandoned luggage. |
| **LLM (Large Language Model)** | Generates human-readable, timestamped, forensic descriptions of detected incidents. |
| **NLP (Natural Language Processing)** | Understands investigator questions in simple English (extracts camera ID, time window, actions). |
| **FastAPI / Flask** | Provides high-performance REST API endpoints for events, cameras, alerts, and video clip streaming. |
| **SQLite** | High-speed relational database storing camera metadata, incident logs, alert rules, and case dossiers. |
| **Streamlit** | Powers the interactive, cybernetic investigation dashboard for officers and security analysts. |

---

## 3. How to Explain in Your Presentation (Verbatim Speaking Script)

> *"We use **Python** as our main programming language.  
> **OpenCV** is used to process CCTV videos, and **YOLO** detects people and objects.  
> **Computer Vision** helps analyze video activities such as loitering and unauthorized perimeter intrusions.  
> **LLM** generates event descriptions, while **NLP** understands user questions in simple English.  
> Finally, the **database** stores event information, and **Streamlit** provides an interactive dashboard to search and retrieve CCTV clips."*

---

## 4. Literature Survey Comparison Matrix (10 Seminal Papers)

| # | Paper & Authors | Year / Venue | What It Did | Key Difference vs IQ AI |
| :-: | :--- | :--- | :--- | :--- |
| **1** | **YOLO** (Redmon et al.) | CVPR 2016 | Real-time, single-pass object detector (boxes + classes). | Frame-by-frame detection only. No event understanding, description, or search. |
| **2** | **UCF-Crime Anomaly Detection** (Sultani et al.) | CVPR 2018 | Introduced 1,900 untrimmed CCTV videos; multiple-instance-learning with video-level labels. | Outputs raw anomaly score or class. No text description, camera/time index, or search. |
| **3** | **RAG** (Lewis et al.) | NeurIPS 2020 | Grounds a language model's answers in documents fetched by a retriever. | Works strictly on text corpora. **IQ AI builds its own knowledge base from video** (timestamped event logs) and returns clips as evidence. |
| **4** | **VadCLIP** (Wu et al.) | AAAI 2024 | Adapts frozen CLIP to weakly supervised anomaly detection using coarse and text branches. | Tied to predefined anomaly categories. No free-form event descriptions or open-ended queries. |
| **5** | **LAVAD** (Zanella et al.) | CVPR 2024 | VLM captions every frame; LLM scores anomalies from text. | Scores one video offline. No persistent event store, camera metadata, alerts, or search. |
| **6** | **Hawk** (Tang et al.) | NeurIPS 2024 | Interactive video-language model that explains anomalies using motion cues. | Interprets a given video. No continuous multi-camera ingestion, event database, or clip search. |
| **7** | **Video-ChatGPT** (Maaz et al.) | ACL 2024 | Pairs video visual encoder with LLM for video conversations. | General-purpose and single-video. Not tuned for CCTV, and has no multi-camera memory or alerts. |
| **8** | **UCA** (Yuan et al.) | CVPR 2024 | Added timed sentence descriptions (23,542 sentences) to 1,854 UCF-Crime videos. | Manually annotated dataset for offline research. **IQ AI generates descriptions automatically and continuously.** |
| **9** | **ALAN** (Wu et al.) | IEEE TIP 2024 | Defined retrieval of anomalous videos via text or audio queries. | Matches by content similarity only. No camera/time filtering, event timestamps, or alerts. |
| **10**| **ForeSea** (Park et al.) | arXiv 2026 | Person-centric tracking, multimodal embeddings, post-hoc video LLM search. | Embedding-only post-hoc search. **IQ AI maintains readable event logs and raises real-time alerts.** |

---

## 5. Summary Slide: Key Differences & Novelty

- **Output:** Existing work gives raw scores, labels, or clip-level answers. **IQ AI gives timestamped, human-readable event descriptions with camera ID.**
- **Operation:** Mostly offline on benchmark videos (UCF-Crime, XD-Violence). **IQ AI analyzes continuous multi-camera feeds.**
- **Search:** Content-similarity retrieval only. **IQ AI handles investigator-style queries (place + time window) and returns timestamp, description, and clip.**
- **Alerts:** Not addressed in these papers. **IQ AI provides configurable real-time alerts for predefined incidents.**
- **Integration:** Separate research components (detection, captioning, retrieval). **IQ AI is one end-to-end pipeline engineered for police and security use.**

> ⚠️ **Presentation Tip:** Avoid claiming *"first ever"*. Patent filings already describe natural-language search over security video with alarms defined in plain language. **Pitch the novelty as the integrated, police-oriented pipeline instead.**

---

## 6. Likely Questions & How to Answer

**Q1: How does the system handle false positives from shadows or lighting changes?**  
*Answer:* We combine background subtraction with deep learning detectors (YOLO / HOG) and track centroids across consecutive frames. Temporal smoothing and dwell-time thresholds ensure brief shadows or transient lighting do not trigger alarms.

**Q2: What is the benefit of generating text descriptions when video clips are already saved?**  
*Answer:* Text descriptions are compact, searchable, and human-interpretable. They allow natural language search, automated police reports, and immediate alert digests without forcing officers to watch hours of raw footage.

**Q3: How does the investigator search engine work?**  
*Answer:* Our NLP query engine uses hybrid retrieval: it extracts structured filters (camera ID, location, time window, severity) and combines them with semantic keyword matching over the indexed event descriptions. It then grounds the response in the retrieved video clip evidence.
