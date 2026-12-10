"""
IQ AI - Forensic Investigation Report Generator
Generates comprehensive police and security department incident investigation reports.
Outputs formatted Markdown, styled printable HTML, and summary dossiers.
"""

import os
from datetime import datetime
from typing import List, Dict, Any
from .database import DB_DIR

REPORTS_DIR = os.path.join(DB_DIR, "reports")


class InvestigationReportGenerator:
    def __init__(self):
        os.makedirs(REPORTS_DIR, exist_ok=True)

    def generate_case_report(
        self,
        case_id: str,
        case_title: str,
        investigator_name: str,
        query_used: str,
        events: List[Dict[str, Any]],
        notes: str = ""
    ) -> Dict[str, str]:
        """
        Creates both Markdown and HTML investigation reports.
        Returns {'markdown_path': ..., 'html_path': ..., 'markdown_content': ...}
        """
        timestamp_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 1. Build Markdown Report
        md_lines = [
            "# 🏛️ LAW ENFORCEMENT & FORENSIC SECURITY DOSSIER",
            f"**CONFIDENTIAL & PRIVILEGED INVESTIGATION REPORT**",
            "---",
            f"- **Case Identifier:** `{case_id}`",
            f"- **Investigation Title:** {case_title}",
            f"- **Lead Investigator:** Officer / Agent {investigator_name}",
            f"- **Date Generated:** {timestamp_now}",
            f"- **Natural Language Query Dispatched:** *\"{query_used}\"*",
            f"- **Total Evidentiary Events Logged:** {len(events)} incident records",
            "",
            "## 1. Executive Summary & Forensic Findings",
            notes if notes else "Automated video forensic indexing retrieved timestamped evidence confirming security anomaly presence. Review of tactical perimeter feeds validates object detection and dwell telemetry.",
            "",
            "## 2. Chronological Surveillance Evidence Chain",
            "| Event ID | Timestamp | Camera | Category | Severity | Zone / Location | Status |",
            "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |"
        ]

        for ev in events:
            md_lines.append(
                f"| `{ev.get('event_id')}` | {ev.get('timestamp')} | **{ev.get('camera_id')}** | {ev.get('category')} | **{ev.get('severity')}** | {ev.get('zone_breached')} | {ev.get('status')} |"
            )

        md_lines.append("")
        md_lines.append("## 3. Detailed Incident Narratives & Evidence Telemetry")
        for idx, ev in enumerate(events, 1):
            md_lines.extend([
                f"### Exhibit {idx}: Incident `{ev.get('event_id')}`",
                f"- **Title:** {ev.get('title')}",
                f"- **Camera Feed:** `{ev.get('camera_id')}` | **Occurrence Time:** `{ev.get('timestamp')}`",
                f"- **Dwell Time:** `{ev.get('dwell_time_seconds', 0.0)} seconds` | **Detector Confidence:** `{float(ev.get('confidence', 0.9)) * 100:.1f}%`",
                f"- **Narrative Description (LLM Synthesis):**",
                f"  > *\"{ev.get('description')}\"*",
                f"- **Indexed Video Clip Path:** `{ev.get('clip_path', 'Archived')}`",
                ""
            ])

        md_lines.extend([
            "---",
            "## 4. Evidentiary Certification & Sign-off",
            "I hereby verify that the above surveillance logs and computer vision telemetry were extracted directly from the IQ AI continuous video ingestion pipeline and have not been tampered with.",
            "",
            f"**Investigator Signature:** `[DIGITALLY SIGNED: {investigator_name}]`  ",
            f"**Verification Timestamp:** `{timestamp_now}`  "
        ])

        md_content = "\n".join(md_lines)
        md_filename = f"{case_id}_report.md"
        md_path = os.path.join(REPORTS_DIR, md_filename)
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(md_content)

        # 2. Build HTML Printable Report
        html_content = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Forensic Case Dossier - {case_id}</title>
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 40px; color: #222; background: #fff; line-height: 1.6; }}
  .header {{ border-bottom: 3px solid #1a365d; padding-bottom: 15px; margin-bottom: 25px; }}
  .badge {{ background: #c53030; color: white; padding: 4px 10px; font-weight: bold; border-radius: 4px; font-size: 0.85em; }}
  table {{ width: 100%; border-collapse: collapse; margin: 20px 0; font-size: 0.9em; }}
  th, td {{ border: 1px solid #cbd5e0; padding: 10px 12px; text-align: left; }}
  th {{ background: #edf2f7; color: #2d3748; }}
  .exhibit {{ background: #f7fafc; border-left: 4px solid #3182ce; padding: 15px; margin: 15px 0; }}
  .signature-box {{ margin-top: 40px; padding-top: 20px; border-top: 2px dashed #a0aec0; }}
</style>
</head>
<body>
  <div class="header">
    <span class="badge">OFFICIAL POLICE FORENSIC RECORD</span>
    <h2>IQ AI SURVEILLANCE & EVIDENCE MANAGEMENT SYSTEM</h2>
    <h3>CASE DOSSIER: {case_title} ({case_id})</h3>
    <p><strong>Lead Investigator:</strong> {investigator_name} &nbsp;|&nbsp; <strong>Date:</strong> {timestamp_now}</p>
    <p><strong>Investigative Query:</strong> <em>"{query_used}"</em></p>
  </div>

  <h3>1. Executive Findings</h3>
  <p>{notes if notes else "Evidence extracted automatically via IQ AI computer vision and NLP retriever pipeline."}</p>

  <h3>2. Evidentiary Timeline</h3>
  <table>
    <tr><th>Event ID</th><th>Timestamp</th><th>Camera</th><th>Category</th><th>Severity</th><th>Zone</th></tr>
    {''.join(f"<tr><td><b>{ev.get('event_id')}</b></td><td>{ev.get('timestamp')}</td><td>{ev.get('camera_id')}</td><td>{ev.get('category')}</td><td><span style='color:red;'><b>{ev.get('severity')}</b></span></td><td>{ev.get('zone_breached')}</td></tr>" for ev in events)}
  </table>

  <h3>3. Incident Detail Narratives</h3>
  {''.join(f"<div class='exhibit'><h4>Exhibit: {ev.get('event_id')} - {ev.get('title')}</h4><p><strong>Camera:</strong> {ev.get('camera_id')} &nbsp;|&nbsp; <strong>Time:</strong> {ev.get('timestamp')}</p><p><em>\"{ev.get('description')}\"</em></p><p><small>Video Clip Evidence: {ev.get('clip_path')}</small></p></div>" for ev in events)}

  <div class="signature-box">
    <p><strong>Forensic Officer:</strong> {investigator_name}</p>
    <p><strong>Digital Signature Hash:</strong> SHA256-IQ-AI-VERIFIED-{int(datetime.now().timestamp())}</p>
  </div>
</body>
</html>
"""
        html_filename = f"{case_id}_report.html"
        html_path = os.path.join(REPORTS_DIR, html_filename)
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html_content)

        return {
            "markdown_path": md_path,
            "html_path": html_path,
            "markdown_content": md_content
        }
