"""
schemas.py
All Pydantic models + LangGraph State for the Blog Writer Agent.
"""
from __future__ import annotations

import operator
from typing import TypedDict, List, Optional, Literal, Annotated

from pydantic import BaseModel, Field


# ─────────────────────────────────────────────
# Task & Plan  (Orchestrator output)
# ─────────────────────────────────────────────
class Task(BaseModel):
    id: int
    title: str
    goal: str = Field(..., description="One sentence: what the reader should learn.")
    bullets: List[str] = Field(..., min_length=2, max_length=6)
    target_words: int = Field(..., description="Target words 120–550.")
    tags: List[str] = Field(default_factory=list)
    requires_research: bool = False
    requires_citations: bool = False
    requires_code: bool = False


class Plan(BaseModel):
    blog_title: str
    audience: str
    tone: str
    language: Literal["english", "hindi", "hinglish"] = "english"
    blog_kind: Literal[
        "explainer", "tutorial", "news_roundup", "comparison", "system_design"
    ] = "explainer"
    constraints: List[str] = Field(default_factory=list)
    tasks: List[Task]


# ─────────────────────────────────────────────
# Research
# ─────────────────────────────────────────────
class EvidenceItem(BaseModel):
    title: str
    url: str
    published_at: Optional[str] = None
    snippet: Optional[str] = None
    source: Optional[str] = None


class RouterDecision(BaseModel):
    needs_research: bool
    mode: Literal["closed_book", "hybrid", "open_book"]
    reason: str
    queries: List[str] = Field(default_factory=list)
    max_results_per_query: int = Field(5)


class EvidencePack(BaseModel):
    evidence: List[EvidenceItem] = Field(default_factory=list)


# ─────────────────────────────────────────────
# Image planning
# ─────────────────────────────────────────────
class ImageSpec(BaseModel):
    placeholder: str = Field(..., description="e.g. [[IMAGE_1]]")
    filename: str = Field(..., description="e.g. hero_diagram.png")
    alt: str
    caption: str
    prompt: str = Field(..., description="Short English prompt for Pollinations.ai")
    # size kept for compat but Pollinations uses width/height
    width: int = 1024
    height: int = 576


class GlobalImagePlan(BaseModel):
    md_with_placeholders: str
    images: List[ImageSpec] = Field(default_factory=list)


# ─────────────────────────────────────────────
# SEO
# ─────────────────────────────────────────────
class SEOMeta(BaseModel):
    slug: str
    meta_description: str = Field(..., max_length=160)
    focus_keyword: str
    secondary_keywords: List[str] = Field(default_factory=list)
    estimated_read_time_minutes: int = 5


# ─────────────────────────────────────────────
# LangGraph State
# ─────────────────────────────────────────────
class State(TypedDict):
    # ── user inputs ──────────────────────────
    topic: str
    tone: str                          # "formal" | "casual" | "storytelling"
    language: str                      # "english" | "hindi" | "hinglish"
    blog_kind_hint: str                # user's preferred kind (can be overridden)

    # ── routing / research ───────────────────
    mode: str
    needs_research: bool
    queries: List[str]
    evidence: List[EvidenceItem]
    plan: Optional[Plan]

    # ── recency ──────────────────────────────
    as_of: str
    recency_days: int

    # ── parallel workers ─────────────────────
    # Annotated with operator.add so each worker APPENDS its tuple
    sections: Annotated[List[tuple[int, str]], operator.add]

    # ── reducer / images ─────────────────────
    merged_md: str
    md_with_placeholders: str
    image_specs: List[dict]

    # ── seo ──────────────────────────────────
    seo: Optional[dict]

    # ── final ────────────────────────────────
    final_md: str
