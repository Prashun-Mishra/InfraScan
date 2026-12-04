# InfraScan — Complete System & Feature Reference (for 16-Page Project Documentation)

> Use this Markdown file as the source-of-truth specification to generate a comprehensive multi-section / 16-page academic or enterprise project report (Abstract, Problem Statement, Objectives, Literature/System Architecture, Module-by-Module Design, AI & Computer Vision Pipeline, Database Schema, API Specification, Frontend UI/UX, Cloud Deployment, Testing & Limitations, Future Scope, and Conclusion).

---

## 1. Project Identity & Executive Summary

- **Project Name:** InfraScan
- **Tagline:** AI-Powered Crack & Damage Assessment for Civil Infrastructure
- **License:** MIT License
- **Core Purpose:** An end-to-end full-stack civil engineering inspection platform that automates surface crack detection from field/drone photographs, extracts quantitative geometric measurements, computes risk-aware structural severity and maintenance priority, produces Explainable AI (XAI) heatmaps and segmentation masks, and manages engineer sign-offs, work orders, analytics, and official PDF/CSV audit reports.
- **Safety / Engineering Disclaimer:** All computer-vision crack detections, severity classifications, and pixel-based dimension estimates are decision-support aids only. Final structural safety judgments and maintenance interventions must be reviewed and signed off by a qualified structural/civil engineer.

---

## 2. Problem Statement & Objectives

### 2.1 Problem Statement
Traditional civil infrastructure inspection (bridges, tunnels, dams, highway overpasses, buildings) relies heavily on manual visual surveys, subjective crack estimation, disconnected spreadsheets, and delayed paper reporting. This leads to inconsistent severity ratings, slow hazard escalation, poor historical progression tracking, and high inspection labor costs.

### 2.2 Project Objectives
1. Automate concrete/structural crack segmentation from uploaded inspection photos using deep learning (YOLOv11-seg) with a lightweight computer-vision fallback for resource-constrained cloud environments.
2. Perform automated image quality validation (blur, exposure, resolution) and contrast enhancement (CLAHE) prior to inference.
3. Extract quantitative crack geometry (length, average width, 95th-percentile width, max width, area, density percentage, orientation angle, branch points).
4. Provide Explainable AI (XAI) visualizations (bounding-box overlays, binary segmentation masks, and Grad-CAM-style attention heatmaps).
5. Combine defect geometry with infrastructure criticality (`Asset` importance & structural type) to generate severity ratings, maintenance priorities, and recommended actions.
6. Persist all inspections, defects, assets, work orders, reports, notifications, preferences, and uploaded media in a relational database (PostgreSQL in production, SQLite locally).
7. Deliver a modern role-based web dashboard with geospatial asset mapping, historical progression comparison, analytics, and downloadable PDF/CSV audit reports.

---

## 3. System Architecture (4-Tier Modular Design)

1. **Presentation Layer (`frontend/`):** Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS, Recharts, Leaflet Maps, Lucide Icons. Includes a built-in server-side reverse proxy (`/api/proxy/[...path]`) to eliminate browser CORS issues in production.
2. **Application / API Layer (`backend/`):** Python 3.11+, FastAPI, Uvicorn, SQLAlchemy 2.0 ORM, Pydantic v2, JWT authentication (`python-jose`, `passlib[bcrypt]`), and `ReportLab` PDF generation.
3. **AI & Computer Vision Layer (`ai-model/infrascan_ai/`):** Ultralytics YOLOv11-seg (`yolo11n-seg.pt` / fine-tuned `best.pt`), PyTorch (CPU), OpenCV (`opencv-python-headless`), NumPy, `scikit-image` (medial-axis skeletonization), and `SciPy` (Euclidean distance transforms).
4. **Persistence Layer (`PostgreSQL` / `SQLite`):** Relational database storing all structured records plus a `media_files` binary table so uploaded photos, annotated overlays, masks, heatmaps, and generated PDF reports persist across ephemeral container restarts.

---

## 4. Detailed Feature Breakdown by Module

### 4.1 Authentication, Role-Based Access & User Preferences
- **JWT Authentication:** Email/password login (`POST /api/v1/auth/login`) issuing HS256 JWT tokens with 24-hour expiration.
- **Seeded Engineering Roles (`backend/app/db/init_db.py`):**
  - **Civil Engineer** (`elena.rostova@infrastructure.gov` — Bridge Engineering & Safety)
  - **Infrastructure Manager** (`jordan.smith@infrastructure.gov` — Civil Infrastructure Division)
  - **Infrastructure Inspector** (`marcus.vance@infrascan.io` — Field Operations Unit)
  - **Maintenance Engineer** (`sarah.lin@publicworks.org` — Structures Maintenance Dept)
  - **Administrator** (`david.kalu@infrastructure.gov` — IT & Infrastructure Operations)
- **User Management (`UsersView`):** View personnel directory, roles, departments, and status.
- **User Preferences (`preferences.py`, `preferences.service.ts`):** Per-user UI/workspace preferences persisted in `user_preferences` via `GET /api/v1/preferences/me` and `PUT /api/v1/preferences/me`.
- **Notifications (`notifications.py`, `notifications.service.ts`):** Persistent per-user notification feed (`notifications` table) with mark-as-read and mark-all-read endpoints.

### 4.2 Infrastructure Asset Registry & Geospatial Mapping
- **Asset Catalog (`AssetsView` & `/api/v1/assets`):** Tracks Bridges, Tunnels, Dams, Overpasses, and Buildings with fields: `id`, `name`, `type`, `address`, `latitude`, `longitude`, `construction_year`, `material_type`, `responsible_department`, `inspection_frequency_months`, `importance` (`Critical National Infrastructure`, `High`, `Medium`, `Low`), `condition_status` (`Good`, `Fair`, `Poor`, `Critical`), `last_inspection_date`, `next_scheduled_inspection`, `open_findings_count`, `maintenance_history_count`, and engineering `notes`.
- **Interactive Geospatial Map (`InfrastructureMapView`):** Leaflet-powered interactive map plotting infrastructure assets by latitude/longitude, color-coded by condition/severity, with quick navigation to asset inspection history.

### 4.3 Image Quality Assessment & Preprocessing (`preprocessing.py`)
Before AI inference runs (`POST /api/v1/inspections/preprocess`):
- **Resolution Check:** Flags images below `256 x 256` minimum resolution; resizes oversized images above `1920px` width (`INTER_AREA`) while preserving aspect ratio.
- **Blur Detection:** Computes Laplacian variance (`cv2.Laplacian(gray, cv2.CV_64F).var()`). Threshold `50.0` separates `Pass` vs `Warning`.
- **Exposure / Brightness Check:** Evaluates mean grayscale intensity; flags under-exposed images (`< 50.0`, `Low-Light Warning`) and over-exposed images (`> 220.0`).
- **Composite Quality Score (`0–100`):** Weighted score combining blur sharpness (up to 50 pts), brightness optimality near 128 (up to 30 pts), and resolution up to 1080p (up to 20 pts).
- **CLAHE Enhancement:** Converts BGR to LAB color space and applies Contrast Limited Adaptive Histogram Equalization (`clipLimit=2.0, tileGridSize=(8,8)`) on the Lightness (`L`) channel to sharpen hairline cracks under uneven field lighting.

### 4.4 AI Computer Vision & Crack Geometry Pipeline (`ai_pipeline.py` & `infrascan_ai/`)
Executed via `POST /api/v1/inspections/{inspection_id}/analyze`:
1. **Dual-Mode Crack Segmentation:**
   - **Primary Mode (High-Memory / Local / GPU):** Loads fine-tuned YOLOv11 segmentation weights (`best.pt` or `yolo11n-seg.pt`), runs inference at `conf=0.04` (with adaptive retry at `conf=0.02` if 0 cracks found), and converts instance polygons (`masks.xy`) into an original-resolution binary crack mask.
   - **Low-Memory Cloud Mode (Render 512MB RAM / Constrained Containers):** Automatically detected via `_is_low_memory_env()` (`RENDER=true` or cgroup memory `< 1.2 GB`). Caps image dimensions to `<= 1280px` and runs an OpenCV Gaussian-smoothed morphological Black-Hat filter (`21x21` kernel) with adaptive thresholding (`35` fallback `22`) and connected-component area filtering (`>= 80 px`) — achieving fast crack segmentation without exceeding 512 MB RAM.
2. **Quantitative Crack Geometry (`geometry.py`):**
   - Extracts connected crack components, computes bounding boxes `(x, y, w, h)` converted to percentage coordinates `[x%, y%, w%, h%]` for responsive frontend rendering.
   - Performs medial-axis skeletonization and Euclidean distance transform (`skimage` / `scipy`) to measure:
     - `crackLengthPx` (total skeleton arc length)
     - `avgWidthPx`, `width_p95_px` (95th percentile width to avoid noise spikes), and `maxWidthPx`
     - `areaPx` and `densityPercent` (% of surface area affected)
     - `orientationAngleDeg` and classification (`Horizontal`, `Vertical`, `Diagonal`)
     - `branch_points` (crack network branching complexity)
   - Supports optional physical millimeter calibration (`Scale(mm_per_pixel)`); when uncalibrated, explicitly attaches `uncertaintyNotes` stating pixel-space measurements.
3. **Explainable AI (XAI) Visual Artifacts:**
   - **Original Photo** (`/uploads/raw/...`)
   - **Crack Bounding Boxes & Annotated Overlay** (`/uploads/inspections/annotated_...`) — mask tint, yellow skeleton centerline, bounding boxes, and crack ID/width labels.
   - **Binary Segmentation Mask** (`/uploads/inspections/mask_...png`)
   - **Attention Activation Heatmap** (`/uploads/inspections/heatmap_...`) — multi-scale Gaussian spread (`65x65` and `21x21`) mapped to `COLORMAP_JET` and alpha-blended (`55%`) onto the concrete photo.

### 4.5 Risk-Aware Severity & Maintenance Prioritization (`severity.py` & `priority.py`)
- **Weighted Severity Scoring (`0–4`: `None`, `Minor`, `Moderate`, `Severe`, `Critical`):**
  - Combines weighted factors: crack width (95th percentile), crack density %, length density, branching points, and damage type (`spalling`, `corrosion`, etc.).
  - **Rule Overrides:** Prevents a single critical factor (e.g., max width score `4` or wide cracks + high density `>= 3`) from being averaged down, enforcing a minimum severity floor of `Severe` (`level >= 3`) and flagging `needs_engineer_review = True`.
- **Maintenance Prioritization (`0–4`):**
  - Adjusts priority upward (+1 each) based on **Asset Importance** (`High` / `Critical`), **Safety-Critical Structure Type** (`bridge`, `dam`, `tunnel`), **Worsening Progression Trend**, or **Engineer Risk Bump**.
  - Outputs `priority_level`, `alert_level`, `follow_up_days`, `recommended_actions`, and human-readable `rationale`.

### 4.6 Interactive Analysis & Engineer Sign-Off (`AnalysisView`)
- **4-Tab Visual Inspector:** Switch between `Original Photo`, `Crack Bounding Boxes` (with interactive zoom & opacity slider), `Segmentation Mask`, and `Attention Heatmap`.
- **Defect List & Measurements Panel:** Displays each detected defect, severity badge, confidence score, orientation, length (`px`), average width (`px`), max width (`px`), and calibration disclaimer.
- **Civil Engineer Sign-Off Workflow (`POST /api/v1/inspections/{id}/review`):** Allows authorized engineers to `Approve Assessment` or `Flag for Re-inspection`, record engineering commentary/rationale, and update inspection status (`Completed` vs `Pending Engineer Review`) in the database.
- **One-Click Work Order Dispatch:** Escalate directly from an inspection finding to a Maintenance Work Order.

### 4.7 Historical Progression Comparison (`ComparisonView` & `progression.py`)
- Compares baseline vs. current inspection imagery and metrics over time to evaluate crack length growth (`length_change_pct`), new crack emergence (`new_cracks`), and overall trend (`worsening`, `stable`, `improved`).

### 4.8 Maintenance Work Orders (`MaintenanceView` & `/api/v1/work-orders`)
- Create, filter (by status, priority, asset), update, and delete remediation work orders (`Open`, `In Progress`, `Completed`).
- Tracks assigned team, assigned engineer, due date, repair recommendations, completion notes, and follow-up inspection requirements.
- Supports one-click **CSV Register Export** (`GET /api/v1/work-orders/export/csv`).

### 4.9 Automated Audit Reports (`ReportsView` & `/api/v1/reports`)
- Auto-compiles an `InspectionReport` whenever an inspection is analyzed (or manually via `POST /api/v1/reports/generate`).
- Generates formatted official PDF audit documents via **ReportLab** (`generate_pdf_report`) containing asset metadata, severity breakdown (Critical/Severe/Moderate/Minor), AI model version, and engineering recommendations.
- Supports **PDF Download** (`GET /api/v1/reports/{id}/download`, with automatic regeneration and DB media fallback) and **CSV Export** (`GET /api/v1/reports/export/csv`).

### 4.10 Live Damage Analytics & Model Governance (`AnalyticsView` & `ModelsView`)
- **Damage Analytics (`AnalyticsView`):** Dynamically computes live KPIs, severity distributions, asset health breakdowns, and defect trends directly from `/api/v1/inspections` and `/api/v1/assets` (`cache: 'no-store'`), rendered with Recharts.
- **AI Model Governance (`ModelsView` & `/api/v1/models`):** Tracks deployed CV model versions (`YOLOv11-CrackSeg v2.4.1`, etc.), training datasets, mAP/F1/precision/recall benchmarks, inference latency, and active deployment status.

---

## 5. Database Schema (`backend/app/models/`)

1. **`users`** — Engineering personnel, hashed passwords, roles, departments, avatars, status.
2. **`assets`** — Civil infrastructure assets, GPS coordinates, construction year, material, importance, condition status, open findings count.
3. **`inspections`** — Inspection surveys, inspector metadata, GPS coordinates, JSON array of analyzed `images` & `findings`, overall severity, priority, preprocessing stage, engineer review status/comments/reviewer/timestamp.
4. **`maintenance_work_orders`** — Remediation tasks linked to `asset_id`, `inspection_id`, and `finding_id`, with priority, status, team, due date, and repair notes.
5. **`inspection_reports`** — Compiled audit reports linked to `inspection_id` and `asset_id`, JSON `findings_summary`, recommendations, model version, and `download_url`.
6. **`model_versions`** — AI model registry, evaluation metrics, status, and release metadata.
7. **`notifications`** — Per-user alert records (`user_id`, `title`, `message`, `type`, `is_read`, `timestamp`).
8. **`user_preferences`** — Per-user JSON configuration (`user_id`, `preferences`).
9. **`media_files`** — Binary storage (`path` PK, `content_type`, `data` LargeBinary, `created_at`) persisting uploaded photos, overlays, masks, heatmaps, and PDF reports inside PostgreSQL.

---

## 6. REST API Endpoints Summary (`/api/v1`)

| Domain | Endpoints |
|---|---|
| **System** | `GET /`, `GET /health`, `GET /ready`, `GET /uploads/{file_path}` |
| **Auth** | `POST /api/v1/auth/login`, `GET /api/v1/auth/users` |
| **Assets** | `GET /api/v1/assets`, `POST /api/v1/assets`, `GET /api/v1/assets/{id}`, `PATCH /api/v1/assets/{id}` |
| **Inspections** | `GET /api/v1/inspections`, `POST /api/v1/inspections`, `GET /api/v1/inspections/{id}`, `DELETE /api/v1/inspections/{id}`, `POST /api/v1/inspections/preprocess`, `POST /api/v1/inspections/{id}/analyze`, `POST /api/v1/inspections/{id}/review` |
| **Work Orders** | `GET /api/v1/work-orders`, `POST /api/v1/work-orders`, `GET /api/v1/work-orders/{id}`, `PATCH /api/v1/work-orders/{id}`, `DELETE /api/v1/work-orders/{id}`, `GET /api/v1/work-orders/export/csv` |
| **Reports** | `GET /api/v1/reports`, `GET /api/v1/reports/{id}`, `POST /api/v1/reports/generate`, `GET /api/v1/reports/{id}/download`, `GET /api/v1/reports/export/csv` |
| **Models** | `GET /api/v1/models` |
| **Notifications** | `GET /api/v1/notifications`, `POST /api/v1/notifications/{id}/read`, `POST /api/v1/notifications/read-all` |
| **Preferences** | `GET /api/v1/preferences/me`, `PUT /api/v1/preferences/me` |

---

## 7. Cloud Deployment & Production Engineering Solutions (`render.yaml` & `Dockerfile`)

- **Containerized AI Backend (`Dockerfile`):** `python:3.11-slim` with `libgl1`, `libglib2.0-0`, `libgomp1`, CPU-only PyTorch (`download.pytorch.org/whl/cpu`), `opencv-python-headless`, `ultralytics`, `scikit-image`, `scipy`, running as non-root `user` (UID 1000) on port `10000` with `/health` check.
- **CORS Elimination via Next.js Server Proxy (`frontend/app/api/proxy/[...path]/route.ts`):** All production browser API and media requests go same-origin through `/api/proxy/*`, forwarding headers and binary `multipart/form-data` payloads server-to-server while stripping mismatched upstream `Content-Length` / `Content-Encoding` headers.
- **Memory Optimization for 512 MB Free Tier:** Automatic low-memory environment detection skips loading PyTorch/YOLO on 512 MB instances to avoid OS OOM (`502`) kills and executes the fast OpenCV + `skimage` + `infrascan_ai` segmentation & geometry pipeline instead.
- **Zero-Loss Cloud Persistence:** Managed Render PostgreSQL (`infrascan-db`) paired with `media_files` binary persistence ensures all inspections, analytics, reports, and images survive container restarts and redeployments.

---

## 8. Suggested 16-Page Document Outline for ChatGPT

1. **Page 1:** Title Page, Abstract & Executive Summary
2. **Page 2:** Introduction, Motivation & Problem Statement
3. **Page 3:** Project Objectives, Scope & Engineering Safety Protocol
4. **Page 4:** Literature Survey / Existing vs. Proposed System Comparison
5. **Page 5:** System Architecture & Technology Stack Justification
6. **Page 6:** Frontend Architecture & UI/UX Modules (Next.js 16, React 19, Tailwind, Leaflet, Recharts)
7. **Page 7:** Backend Architecture & REST API Design (FastAPI, Pydantic, JWT Security, Proxy)
8. **Page 8:** AI & Computer Vision Pipeline — Preprocessing, CLAHE & YOLOv11-seg
9. **Page 9:** Crack Geometry Extraction, Skeletonization & Explainable AI (XAI Heatmaps)
10. **Page 10:** Structural Severity Scoring & Maintenance Prioritization Algorithms
11. **Page 11:** Database Design & ER Schema (9 Relational Tables + DB Media Storage)
12. **Page 12:** End-to-End Workflows (New Inspection Wizard, Engineer Review, Work Orders, PDF Reports)
13. **Page 13:** Cloud Deployment Architecture (Docker, Render Blueprint, CORS Proxy, 512 MB RAM Optimization)
14. **Page 14:** Testing, Verification & Performance Evaluation
15. **Page 15:** Limitations, Challenges Solved & Security/Compliance Considerations
16. **Page 16:** Future Enhancements & Conclusion
