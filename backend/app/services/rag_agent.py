"""
InfraScan RAG + Live Database Agent Service.

Combines:
  1. Website/Documentation RAG (BM25/TF-IDF chunk retrieval over platform docs & built-in knowledge)
  2. Live SQLAlchemy Database Retrieval (Assets, Inspections, Crack Findings, Work Orders, Reports, Models)
  3. Optional LLM synthesis (GEMINI_API_KEY / GROQ_API_KEY / OPENAI_API_KEY) with zero-config local fallback.
"""
from __future__ import annotations

import math
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.inspection import Inspection
from app.models.maintenance import MaintenanceWorkOrder
from app.models.model_version import ModelVersion
from app.models.report import InspectionReport

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for",
    "from", "get", "give", "how", "i", "in", "is", "it", "me", "my", "of", "on",
    "or", "show", "tell", "that", "the", "this", "to", "what", "when", "where",
    "which", "who", "why", "with", "all", "any", "about", "please",
}

# Built-in website knowledge so RAG works even inside minimal Docker containers
_BUILTIN_DOCS: List[Tuple[str, str]] = [
    (
        "Platform Overview",
        "InfraScan is an AI-powered civil infrastructure crack and damage assessment platform. "
        "It inspects concrete structures such as bridges, tunnels, dams, highway overpasses, and buildings, "
        "detects cracks using computer vision, measures crack geometry in pixels, scores structural severity, "
        "prioritizes maintenance work orders, and generates PDF/CSV engineering audit reports.",
    ),
    (
        "AI Crack Detection & Geometry Pipeline",
        "InfraScan uses YOLOv11-seg (yolo11n-seg.pt / fine-tuned best.pt) with an automatic low-memory "
        "OpenCV morphological Black-Hat segmentation fallback on 512MB cloud containers. "
        "Using medial-axis skeletonization (scikit-image) and Euclidean distance transforms (SciPy), "
        "it measures crack length (px), average width (px), 95th-percentile width, max width (px), "
        "area (px), crack density (%), orientation angle (deg), and crack type (Horizontal, Vertical, Diagonal). "
        "It outputs four visual tabs: Original Photo, Crack Bounding Boxes, Segmentation Mask, and Attention Heatmap (Grad-CAM style).",
    ),
    (
        "Image Quality & Preprocessing",
        "Before AI inference (/api/v1/inspections/preprocess), InfraScan checks minimum resolution (256x256), "
        "blur via Laplacian variance (threshold 50.0), and brightness/exposure (dark < 50, bright > 220), "
        "computes a 0-100 quality score, and applies CLAHE contrast enhancement on the LAB Lightness channel.",
    ),
    (
        "Severity Scoring & Maintenance Priority",
        "Severity ranges from 0 (None) to 4 (Critical): None, Minor, Moderate, Severe, Critical. "
        "It combines weighted factors: 95th-percentile crack width, crack density %, length density, branch points, and damage type. "
        "Rule overrides prevent critical factors from being averaged down, enforcing a Severe floor and requiring engineer review. "
        "Maintenance priority adjusts upward (+1) for High/Critical asset importance, safety-critical structures (bridge, dam, tunnel), "
        "and worsening historical progression trends.",
    ),
    (
        "Engineering Workflows & Reports",
        "Users can create inspections in the New Inspection Wizard, run AI analysis, review defects in Analysis Results, "
        "approve or flag assessments for reinspection, dispatch Maintenance Work Orders, compare historical crack progression, "
        "view live Damage Analytics charts, inspect Leaflet Infrastructure Maps, and download official ReportLab PDF or CSV audit reports.",
    ),
    (
        "Engineering Safety Disclaimer",
        "Automated computer-vision crack detections, severity scores, and pixel-based dimension approximations are decision-support aids only. "
        "All findings must be reviewed and signed off by a qualified civil or structural engineer before closing inspections or dispatching interventions.",
    ),
]

_CHUNK_CACHE: Optional[List[Dict[str, str]]] = None


def _tokenize(text: str) -> List[str]:
    return [t for t in re.findall(r"[a-z0-9_]+", text.lower()) if t not in _STOPWORDS and len(t) > 1]


def _load_knowledge_chunks() -> List[Dict[str, str]]:
    global _CHUNK_CACHE
    if _CHUNK_CACHE is not None:
        return _CHUNK_CACHE

    chunks: List[Dict[str, str]] = [
        {"source": f"Docs: {title}", "text": body} for title, body in _BUILTIN_DOCS
    ]

    # Also index workspace markdown docs if available on disk
    repo_root = Path(__file__).resolve().parent.parent.parent.parent
    doc_candidates = [
        repo_root / "README.md",
        repo_root / "docs" / "INFRASCAN_COMPLETE_PROJECT_SPEC_FOR_DOCS.md",
    ]
    for doc_path in doc_candidates:
        if doc_path.exists():
            try:
                content = doc_path.read_text(encoding="utf-8", errors="ignore")
                sections = re.split(r"\n##+\s+", content)
                for sec in sections:
                    sec = sec.strip()
                    if len(sec) < 60:
                        continue
                    lines = sec.splitlines()
                    heading = lines[0].lstrip("# ").strip()[:80]
                    body = " ".join(lines[1:]).strip()
                    if body:
                        chunks.append({
                            "source": f"{doc_path.name} > {heading}",
                            "text": body[:900],
                        })
            except OSError:
                pass

    _CHUNK_CACHE = chunks
    return chunks


def _retrieve_doc_chunks(query: str, top_k: int = 3) -> List[Dict[str, str]]:
    chunks = _load_knowledge_chunks()
    q_tokens = set(_tokenize(query))
    if not q_tokens:
        return chunks[:top_k]

    # Simple IDF-weighted overlap score
    df: Dict[str, int] = {}
    doc_tokens_list: List[List[str]] = []
    for ch in chunks:
        toks = _tokenize(ch["source"] + " " + ch["text"])
        doc_tokens_list.append(toks)
        for t in set(toks):
            df[t] = df.get(t, 0) + 1

    n_docs = len(chunks)
    scored: List[Tuple[float, Dict[str, str]]] = []
    for ch, toks in zip(chunks, doc_tokens_list):
        if not toks:
            continue
        tok_set = set(toks)
        overlap = q_tokens & tok_set
        if not overlap:
            continue
        score = sum(math.log((n_docs + 1) / (df.get(t, 1) + 0.5)) for t in overlap)
        # Boost direct phrase matches
        if any(w in ch["text"].lower() for w in q_tokens):
            score *= 1.0 + 0.1 * len(overlap)
        scored.append((score, ch))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:top_k]]


def _query_database(db: Session, query: str) -> Dict[str, Any]:
    q_low = query.lower()
    q_tokens = set(_tokenize(query))

    assets = db.query(Asset).all()
    inspections = db.query(Inspection).order_by(Inspection.created_at.desc()).all()
    work_orders = db.query(MaintenanceWorkOrder).order_by(MaintenanceWorkOrder.created_at.desc()).all()
    reports = db.query(InspectionReport).order_by(InspectionReport.generated_at.desc()).all()
    models = db.query(ModelVersion).all()

    total_findings = sum(i.findings_count or 0 for i in inspections)
    critical_or_poor_assets = [
        a for a in assets if (a.condition_status or "").lower() in ("critical", "poor")
    ]
    open_wos = [w for w in work_orders if (w.status or "").lower() != "completed"]
    pending_reviews = [i for i in inspections if (i.engineer_review_status or "").lower() == "pending"]

    db_stats = {
        "totalAssets": len(assets),
        "criticalOrPoorAssets": len(critical_or_poor_assets),
        "totalInspections": len(inspections),
        "totalFindings": total_findings,
        "pendingReviews": len(pending_reviews),
        "openWorkOrders": len(open_wos),
        "totalReports": len(reports),
        "activeModels": len(models),
    }

    sources: List[str] = []
    snippets: List[str] = []

    wants_assets = any(w in q_low for w in ("asset", "bridge", "tunnel", "dam", "overpass", "building", "critical", "poor", "condition", "location", "map"))
    wants_inspections = any(w in q_low for w in ("inspect", "crack", "finding", "defect", "severity", "width", "length", "density", "angle", "recent", "latest", "survey", "review", "analytics", "summary", "stats", "count"))
    wants_wo = any(w in q_low for w in ("work order", "maintenance", "repair", "team", "priority", "due", "wo-", "open"))
    wants_reports = any(w in q_low for w in ("report", "pdf", "audit", "rpt-"))
    wants_models = any(w in q_low for w in ("model", "yolo", "accuracy", "map", "f1", "precision", "recall", "version"))

    # Match specific IDs or asset names mentioned in the query
    matched_assets = [
        a for a in assets
        if a.id.lower() in q_low or any(t in (a.name or "").lower() for t in q_tokens if len(t) > 3)
    ]
    matched_inspections = [
        i for i in inspections
        if i.id.lower() in q_low
        or any(t in f"{i.title} {i.asset_name} {i.inspector_name}".lower() for t in q_tokens if len(t) > 3)
    ]

    if matched_assets or wants_assets:
        sources.append("DB: assets")
        target_assets = matched_assets or (critical_or_poor_assets if ("critical" in q_low or "poor" in q_low) else assets[:6])
        lines = []
        for a in target_assets[:6]:
            lines.append(
                f"- **{a.name}** (`{a.id}`, {a.type}): condition **{a.condition_status}**, "
                f"importance={a.importance}, open_findings={a.open_findings_count}, "
                f"last_inspected={a.last_inspection_date}"
            )
        if lines:
            snippets.append("**Infrastructure Assets:**\n" + "\n".join(lines))

    if matched_inspections or wants_inspections or (not wants_assets and not wants_wo and not wants_reports and not wants_models):
        sources.append("DB: inspections")
        target_insps = matched_inspections or inspections[:5]
        lines = []
        for insp in target_insps[:5]:
            crack_details = ""
            if insp.images:
                first_findings = insp.images[0].get("findings", [])
                if first_findings:
                    f0 = first_findings[0]
                    m = f0.get("measurements", {})
                    crack_details = (
                        f" | top crack: {f0.get('crackType', 'Crack')} ({f0.get('severity')}), "
                        f"len={m.get('crackLengthPx')}px, maxW={m.get('maxWidthPx')}px"
                    )
            lines.append(
                f"- **{insp.id}** ({insp.asset_name}): *{insp.title}* — status **{insp.status}**, "
                f"severity **{insp.overall_severity}**, priority={insp.priority}, "
                f"findings={insp.findings_count}, review={insp.engineer_review_status}{crack_details}"
            )
        if lines:
            snippets.append("**Recent / Matching Inspections:**\n" + "\n".join(lines))

    if wants_wo:
        sources.append("DB: maintenance_work_orders")
        target_wos = open_wos if "open" in q_low else work_orders
        lines = [
            f"- **{w.id}** ({w.asset_name}): {w.title} — priority **{w.priority}**, status **{w.status}**, team={w.assigned_team}, due={w.due_date}"
            for w in target_wos[:5]
        ]
        if lines:
            snippets.append("**Maintenance Work Orders:**\n" + "\n".join(lines))

    if wants_reports:
        sources.append("DB: inspection_reports")
        lines = [
            f"- **{r.id}** (Inspection `{r.inspection_id}`, {r.asset_name}): severity **{r.severity}**, by {r.generated_by}"
            for r in reports[:5]
        ]
        if lines:
            snippets.append("**Inspection Reports:**\n" + "\n".join(lines))

    if wants_models:
        sources.append("DB: model_versions")
        lines = [
            f"- **{m.name} {m.version}** ({m.status}): mAP@0.5={m.map_score}, F1={m.f1_score}, precision={m.precision}, recall={m.recall}"
            for m in models[:4]
        ]
        if lines:
            snippets.append("**AI Model Registry:**\n" + "\n".join(lines))

    return {
        "stats": db_stats,
        "snippets": snippets,
        "sources": sources,
    }


_CACHED_GEMINI_MODEL: Optional[str] = None


def _discover_gemini_models(gemini_key: str) -> List[str]:
    """Query Google AI Studio ListModels to find models supporting generateContent."""
    try:
        resp = requests.get(
            f"https://generativelanguage.googleapis.com/v1beta/models?key={gemini_key}",
            timeout=10,
        )
        if not resp.ok:
            print(f"[RAG] ListModels HTTP {resp.status_code}: {resp.text.replace(chr(10), ' ')[:250]}")
            return []
        models = resp.json().get("models", [])
        usable = [
            m["name"].replace("models/", "")
            for m in models
            if "generateContent" in m.get("supportedGenerationMethods", [])
        ]
        # Prefer flash models first for speed
        flash_first = sorted(usable, key=lambda n: (0 if "flash" in n else 1, n))
        print(f"[RAG] Discovered Gemini models: {flash_first[:6]}")
        return flash_first[:6]
    except Exception as e:
        print(f"[RAG] ListModels failed: {e}")
        return []


def _call_llm_if_configured(
    query: str,
    db_context: str,
    doc_context: str,
    history: Optional[List[Dict[str, str]]] = None,
) -> Optional[str]:
    system_prompt = (
        "You are InfraScan AI Assistant, an expert civil infrastructure inspection assistant. "
        "Answer the user's question accurately using ONLY the Live Database Context and Platform Documentation below. "
        "Cite specific IDs, counts, and measurements when available. Be concise and use clean Markdown."
    )
    user_prompt = (
        f"### Live Database Context\n{db_context}\n\n"
        f"### InfraScan Website & Documentation Context\n{doc_context}\n\n"
        f"### User Question\n{query}"
    )

    global _CACHED_GEMINI_MODEL
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key:
        candidates = []
        if _CACHED_GEMINI_MODEL:
            candidates.append(_CACHED_GEMINI_MODEL)
        candidates.extend(["gemini-2.5-flash", "gemini-2.0-flash", "gemini-flash-latest", "gemini-1.5-flash-latest"])
        tried = set()

        def _try_gemini(model_name: str) -> Optional[str]:
            global _CACHED_GEMINI_MODEL
            if model_name in tried:
                return None
            tried.add(model_name)
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={gemini_key}"
                resp = requests.post(
                    url,
                    json={
                        "contents": [{"role": "user", "parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
                        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 600},
                    },
                    timeout=20,
                )
                if resp.ok:
                    data = resp.json()
                    text = data["candidates"][0]["content"]["parts"][0]["text"]
                    if text:
                        _CACHED_GEMINI_MODEL = model_name
                        return text.strip()
                else:
                    msg = resp.text.replace("\n", " ")[:250]
                    print(f"[RAG] Gemini ({model_name}) HTTP {resp.status_code}: {msg}")
            except Exception as e:
                print(f"[RAG] Gemini ({model_name}) fallback notice: {e}")
            return None

        for m in candidates:
            ans = _try_gemini(m)
            if ans:
                return ans

        # Auto-discover exact model IDs supported by this API key
        for m in _discover_gemini_models(gemini_key):
            ans = _try_gemini(m)
            if ans:
                return ans

    openai_key = os.getenv("OPENAI_API_KEY", "").strip() or os.getenv("GROQ_API_KEY", "").strip()
    if openai_key:
        is_groq = bool(os.getenv("GROQ_API_KEY", "").strip()) and not os.getenv("OPENAI_API_KEY", "").strip()
        base_url = "https://api.groq.com/openai/v1/chat/completions" if is_groq else "https://api.openai.com/v1/chat/completions"
        model_name = "llama-3.1-8b-instant" if is_groq else "gpt-4o-mini"
        messages = [{"role": "system", "content": system_prompt}]
        for h in (history or [])[-4:]:
            if h.get("role") in ("user", "assistant") and h.get("content"):
                messages.append({"role": h["role"], "content": h["content"]})
        messages.append({"role": "user", "content": user_prompt})
        try:
            resp = requests.post(
                base_url,
                headers={"Authorization": f"Bearer {openai_key}", "Content-Type": "application/json"},
                json={"model": model_name, "messages": messages, "temperature": 0.2, "max_tokens": 600},
                timeout=20,
            )
            if resp.ok:
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
        except Exception as e:
            print(f"[RAG] OpenAI/Groq fallback notice: {e}")

    return None


def answer_rag_query(
    db: Session,
    query: str,
    history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """Execute hybrid Documentation RAG + Live DB Agent query."""
    doc_chunks = _retrieve_doc_chunks(query, top_k=3)
    db_data = _query_database(db, query)
    stats = db_data["stats"]

    stats_summary = (
        f"Live Database Summary: {stats['totalAssets']} assets "
        f"({stats['criticalOrPoorAssets']} Critical/Poor), "
        f"{stats['totalInspections']} inspections ({stats['totalFindings']} total defects, "
        f"{stats['pendingReviews']} pending engineer review), "
        f"{stats['openWorkOrders']} open work orders, {stats['totalReports']} reports."
    )
    db_context = stats_summary + "\n\n" + "\n\n".join(db_data["snippets"])
    doc_context = "\n\n".join(f"[{c['source']}]\n{c['text']}" for c in doc_chunks)

    llm_answer = _call_llm_if_configured(query, db_context, doc_context, history)
    if llm_answer:
        return {
            "answer": llm_answer,
            "sources": db_data["sources"] + [c["source"] for c in doc_chunks],
            "dbStats": stats,
            "mode": "llm-rag",
        }

    # Zero-config grounded local RAG synthesis
    parts: List[str] = [stats_summary]
    if db_data["snippets"]:
        parts.extend(db_data["snippets"])
    if doc_chunks:
        doc_lines = "\n".join(f"- **{c['source']}:** {c['text'][:280]}{'...' if len(c['text']) > 280 else ''}" for c in doc_chunks[:2])
        parts.append(f"**From InfraScan Documentation:**\n{doc_lines}")

    return {
        "answer": "\n\n".join(parts),
        "sources": db_data["sources"] + [c["source"] for c in doc_chunks[:2]],
        "dbStats": stats,
        "mode": "local-rag",
    }
