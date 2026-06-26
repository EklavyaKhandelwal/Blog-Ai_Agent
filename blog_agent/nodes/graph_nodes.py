"""
nodes/graph_nodes.py
All LangGraph node functions for the Blog Writer Agent.

Flow:
  START → router → (research?) → orchestrator → [workers] → reducer → END
"""
from __future__ import annotations

import os
import re
from datetime import date, timedelta
from pathlib import Path
from typing import List, Optional

from langchain_core.messages import SystemMessage, HumanMessage
from langchain_community.tools.tavily_search import TavilySearchResults
from langgraph.types import Send
# At the top of graph_nodes.py
from blog_agent.graph import emit_progress

from blog_agent.schemas import (
    State, Plan, Task, EvidenceItem, EvidencePack,
    RouterDecision, GlobalImagePlan, ImageSpec, SEOMeta,
)
from blog_agent.llm import get_llm
from blog_agent.utils.image_gen import generate_image, safe_filename


# ─────────────────────────────────────────────
# Shared LLM instance
# ─────────────────────────────────────────────
llm = get_llm(temperature=0.4)


# ═══════════════════════════════════════════════════════════════
# NODE 1 — ROUTER
# Decides: does this topic need live web research?
# ═══════════════════════════════════════════════════════════════
ROUTER_SYSTEM = """You are a routing module for a technical blog writing agent.

Decide whether web research is needed BEFORE planning.

Modes:
- closed_book (needs_research=false): timeless/evergreen concepts that don't change (e.g. "what is recursion", "explain SOLID principles").
- hybrid (needs_research=true): mostly evergreen but benefits from up-to-date examples/tools (e.g. "best Python libraries for NLP 2024").
- open_book (needs_research=true): volatile, weekly/news/"latest"/pricing/policy (e.g. "AI news this week", "latest LLM releases").

If needs_research=true:
- Output 3–8 high-signal, focused search queries.
- For open_book, include queries for last 7 days.
- For hybrid, focus on current tools/frameworks/benchmarks.
"""


def router_node(state: State) -> dict:
    decider = llm.with_structured_output(RouterDecision)
    decision = decider.invoke([
        SystemMessage(content=ROUTER_SYSTEM),
        HumanMessage(content=f"Topic: {state['topic']}\nAs-of date: {state['as_of']}"),
    ])

    recency_days = {"open_book": 7, "hybrid": 45, "closed_book": 3650}.get(decision.mode, 90)

    return {
        "needs_research": decision.needs_research,
        "mode": decision.mode,
        "queries": decision.queries,
        "recency_days": recency_days,
    }


def route_next(state: State) -> str:
    """Conditional edge: research or skip straight to orchestrator."""
    return "research" if state["needs_research"] else "orchestrator"


# ═══════════════════════════════════════════════════════════════
# NODE 2 — RESEARCH  (Tavily — optional)
# ═══════════════════════════════════════════════════════════════
def _tavily_search(query: str, max_results: int = 5) -> List[dict]:
    """Call Tavily. Returns [] if TAVILY_API_KEY not set (graceful degradation)."""
    if not os.getenv("TAVILY_API_KEY"):
        return []
    try:
        tool = TavilySearchResults(max_results=max_results)
        results = tool.invoke({"query": query}) or []
        return [
            {
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "snippet": r.get("content") or r.get("snippet", ""),
                "published_at": r.get("published_date") or r.get("published_at"),
                "source": r.get("source"),
            }
            for r in results
        ]
    except Exception:
        return []


def _iso_to_date(s: Optional[str]) -> Optional[date]:
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except Exception:
        return None


RESEARCH_SYSTEM = """You are a research synthesizer.

Given raw web search results, produce clean EvidenceItem objects.

Rules:
- Only include items with non-empty url.
- Prefer authoritative, relevant sources.
- Normalize published_at to ISO YYYY-MM-DD if reliably inferable; else null.
- Keep snippets concise (max 2 sentences).
- Deduplicate by URL.
"""


def _trim_raw_results(raw: List[dict], max_items: int = 8, snippet_chars: int = 200) -> List[dict]:
    """
    Trim raw Tavily results to stay under Groq free tier TPM limit (12k tokens).
    - Keep max_items results
    - Truncate each snippet to snippet_chars characters
    """
    trimmed = []
    for r in raw[:max_items]:
        trimmed.append({
            "title": (r.get("title") or "")[:80],
            "url": r.get("url") or "",
            "snippet": (r.get("snippet") or "")[:snippet_chars],
            "published_at": r.get("published_at"),
            "source": r.get("source"),
        })
    return trimmed


def research_node(state: State) -> dict:
    queries = (state.get("queries") or [])[:5]
    raw: List[dict] = []
    for q in queries:
        raw.extend(_tavily_search(q, max_results=3))

    if not raw:
        return {"evidence": []}

    raw = _trim_raw_results(raw, max_items=8, snippet_chars=200)

    extractor = llm.with_structured_output(EvidencePack)
    pack = extractor.invoke([
        SystemMessage(content=RESEARCH_SYSTEM),
        HumanMessage(content=(
            f"As-of date: {state['as_of']}\n"
            f"Recency days: {state['recency_days']}\n\n"
            f"Raw results:\n{raw}"
        )),
    ])

    dedup = {e.url: e for e in pack.evidence if e.url}
    evidence = list(dedup.values())

    if state.get("mode") == "open_book":
        cutoff = date.fromisoformat(state["as_of"]) - timedelta(days=int(state["recency_days"]))
        evidence = [e for e in evidence if (d := _iso_to_date(e.published_at)) and d >= cutoff]

    return {"evidence": evidence}


# ═══════════════════════════════════════════════════════════════
# NODE 3 — ORCHESTRATOR
# ═══════════════════════════════════════════════════════════════
ORCH_SYSTEM = """You are a senior technical writer and developer advocate.

Create a detailed blog outline based on the given topic, tone, language, and evidence.

Requirements:
- 5–8 tasks (sections), each with: title, goal, 3–6 bullets, target_words (120–550).
- Match the requested tone: formal (authoritative, third-person), casual (conversational, second-person "you"), storytelling (narrative arc, anecdotes).
- Match the requested language:
  * english → standard English
  * hindi → pure Hindi (Devanagari acceptable in output text, but titles/keys stay ASCII)
  * hinglish → natural mix of Hindi + English (like how Indian tech people speak)
- blog_kind: explainer, tutorial, news_roundup, comparison, system_design.

For news_roundup: focus on events + implications, no tutorial content unless asked.
For tutorial: include at least one requires_code=true task.
"""


def orchestrator_node(state: State) -> dict:
    planner = llm.with_structured_output(Plan)
    mode = state.get("mode", "closed_book")
    evidence = state.get("evidence", [])
    tone = state.get("tone", "casual")
    language = state.get("language", "english")
    blog_kind_hint = state.get("blog_kind_hint", "explainer")

    evidence_trimmed = []
    for e in evidence[:5]:
        d = e.model_dump() if hasattr(e, "model_dump") else dict(e)
        d["snippet"] = (d.get("snippet") or "")[:120]
        evidence_trimmed.append({"title": d.get("title",""), "url": d.get("url",""), "snippet": d["snippet"]})

    plan = planner.invoke([
        SystemMessage(content=ORCH_SYSTEM),
        HumanMessage(content=(
            f"Topic: {state['topic']}\n"
            f"Tone: {tone}\n"
            f"Language: {language}\n"
            f"Blog kind: {blog_kind_hint}\n"
            f"Mode: {mode}\n"
            f"Evidence:\n{evidence_trimmed}"
        )),
    ])

    if mode == "open_book":
        plan.blog_kind = "news_roundup"

    plan.tone = tone
    plan.language = language

    return {"plan": plan}


# ═══════════════════════════════════════════════════════════════
# FANOUT
# ═══════════════════════════════════════════════════════════════
def fanout(state: State):
    assert state["plan"] is not None
    return [
        Send("worker", {
            "task": task.model_dump(),
            "topic": state["topic"],
            "tone": state.get("tone", "casual"),
            "language": state.get("language", "english"),
            "mode": state["mode"],
            "as_of": state["as_of"],
            "recency_days": state["recency_days"],
            "plan": state["plan"].model_dump(),
            "evidence": [e.model_dump() for e in state.get("evidence", [])],
        })
        for task in state["plan"].tasks
    ]


# ═══════════════════════════════════════════════════════════════
# NODE 4 — WORKER
# ═══════════════════════════════════════════════════════════════
WORKER_SYSTEM = """You are a senior technical writer.

Write ONE section of a blog post in Markdown format.

Core rules:
- Cover ALL provided bullets in order.
- Aim for target_words ± 15%.
- Start with "## <Section Title>" exactly.
- Do NOT add a blog title (that's H1, handled separately).

Tone guidance:
- formal: authoritative, third-person, no contractions.
- casual: conversational, "you/your", contractions OK, relatable analogies.
- storytelling: narrative arc, real-world scenario, hook the reader.

Language guidance:
- english: standard English only.
- hindi: write the section body in Hindi. Keep headings in English for SEO.
- hinglish: mix Hindi and English naturally (like: "Yeh concept bahut important hai because...").

Grounding (if mode == open_book):
- ONLY mention specific events/models/companies if they appear in provided Evidence.
- For each evidence-backed claim, add a Markdown link: ([Source](URL)).
- If not in evidence, write: "Not confirmed in provided sources."

Code:
- If requires_code=true, include at least one minimal, runnable code snippet.

Scope:
- If blog_kind == "news_roundup", stay focused on events + impact. No how-to tutorials.
"""


def worker_node(payload: dict) -> dict:
    task = Task(**payload["task"])
    plan = Plan(**payload["plan"])
    evidence = [EvidenceItem(**e) for e in payload.get("evidence", [])]

    bullets_text = "\n- " + "\n- ".join(task.bullets)
    evidence_text = "\n".join(
        f"- {e.title} | {e.url}"
        for e in evidence[:5]
    )

    section_md = llm.invoke([
        SystemMessage(content=WORKER_SYSTEM),
        HumanMessage(content=(
            f"Blog title: {plan.blog_title}\n"
            f"Tone: {payload.get('tone', 'casual')}\n"
            f"Language: {payload.get('language', 'english')}\n"
            f"Blog kind: {plan.blog_kind}\n"
            f"Topic: {payload['topic']}\n"
            f"Section title: {task.title}\n"
            f"Goal: {task.goal}\n"
            f"Target words: {task.target_words}\n"
            f"requires_research: {task.requires_research}\n"
            f"requires_citations: {task.requires_citations}\n"
            f"requires_code: {task.requires_code}\n"
            f"Bullets:{bullets_text}\n\n"
            f"Evidence (ONLY cite these URLs):\n{evidence_text}\n"
        )),
    ]).content.strip()

    return {"sections": [(task.id, section_md)]}


# ═══════════════════════════════════════════════════════════════
# REDUCER SUBGRAPH
# ═══════════════════════════════════════════════════════════════

def merge_content(state: State) -> dict:
    plan = state["plan"]
    if plan is None:
        raise ValueError("merge_content called without a plan.")

    ordered = [md for _, md in sorted(state["sections"], key=lambda x: x[0])]
    body = "\n\n".join(ordered).strip()
    merged_md = f"# {plan.blog_title}\n\n{body}\n"
    return {"merged_md": merged_md}


# ✅ Updated - No mention of Pollinations or Gemini, just "AI image generation"
DECIDE_IMAGES_SYSTEM = """You are an expert technical blog editor.

Decide where images/diagrams would materially help the reader.

Rules:
- Maximum 3 images total.
- Only add images that clarify complex ideas (architecture diagrams, flow charts, comparison visuals).
- Do NOT add decorative images.
- Insert placeholders: [[IMAGE_1]], [[IMAGE_2]], [[IMAGE_3]] in the exact location where the image should appear.
- For each image, write a SHORT English image prompt for AI image generation.
- If no images needed: return md_with_placeholders = original markdown, images = [].

IMPORTANT: You MUST insert the placeholders in the markdown. For example:
"Here is the architecture diagram: [[IMAGE_1]]"

Return a GlobalImagePlan.
"""


def decide_images(state: State) -> dict:
    """Decide where images go and what prompts to use."""
    planner = llm.with_structured_output(GlobalImagePlan)
    plan = state["plan"]
    assert plan is not None

    image_plan = planner.invoke([
        SystemMessage(content=DECIDE_IMAGES_SYSTEM),
        HumanMessage(content=(
            f"Blog kind: {plan.blog_kind}\n"
            f"Topic: {state['topic']}\n\n"
            f"Markdown:\n{state['merged_md']}"
        )),
    ])

    return {
        "md_with_placeholders": image_plan.md_with_placeholders,
        "image_specs": [img.model_dump() for img in image_plan.images],
    }


def generate_and_place_images(state: State) -> dict:
    """
    Generate images using Pollinations.ai (FREE, no API key needed).
    Replace [[IMAGE_N]] placeholders with actual markdown image tags.
    """
    plan = state["plan"]
    assert plan is not None

    md = state.get("md_with_placeholders") or state["merged_md"]
    image_specs = state.get("image_specs") or []
    images_dir = Path("output/images")

    print(f"🔍 Processing {len(image_specs)} images...")
    print(f"📝 Markdown length: {len(md)} chars")

    for idx, spec in enumerate(image_specs):
        placeholder = spec.get("placeholder", f"[[IMAGE_{idx+1}]]")
        filename = spec.get("filename") or safe_filename(spec.get("alt", f"image_{idx+1}"))
        out_path = images_dir / filename

        print(f"🖼️ Image {idx+1}: {placeholder} → {filename}")

        # Generate image if it doesn't exist
        if not out_path.exists():
            print(f"🖼️ Generating image {idx+1}: {spec.get('prompt', '')[:50]}...")
            success = generate_image(
                prompt=spec["prompt"],
                save_path=out_path,
                width=spec.get("width", 1024),
                height=spec.get("height", 576),
            )
            
            if not success:
                fallback = f"\n> ⚠️ **Image generation failed**: {spec.get('caption', spec.get('alt', f'Image {idx+1}'))}\n"
                md = md.replace(placeholder, fallback)
                print(f"❌ Image {idx+1} failed, using fallback")
                continue

        if out_path.exists():
            # ✅ CRITICAL FIX: Use relative path correctly
            relative_path = f"output/images/{filename}"
            alt_text = spec.get('alt', 'figure')
            caption = spec.get('caption', '')
            
            # Create markdown image with caption
            if caption:
                img_md = f"![{alt_text}]({relative_path})\n\n*{caption}*\n"
            else:
                img_md = f"![{alt_text}]({relative_path})\n"
            
            print(f"✅ Replacing {placeholder} with: {img_md[:50]}...")
            md = md.replace(placeholder, img_md)
        else:
            print(f"⚠️ Image not found: {out_path}")
            fallback = f"\n> 🖼️ **{spec.get('caption', spec.get('alt', f'Image {idx+1}'))}**\n"
            md = md.replace(placeholder, fallback)

    print(f"📝 Final markdown length: {len(md)} chars")
    return {"final_md": md}


# ═══════════════════════════════════════════════════════════════
# SEO Node
# ═══════════════════════════════════════════════════════════════
SEO_SYSTEM = """You are an SEO specialist.

Given a finished blog post, extract SEO metadata.

Output SEOMeta with:
- slug: URL-friendly version of title (lowercase, hyphens, max 60 chars)
- meta_description: compelling summary under 160 characters
- focus_keyword: primary keyword phrase
- secondary_keywords: 3–5 related keyword phrases
- estimated_read_time_minutes: based on word count (~200 wpm)
"""


def seo_node(state: State) -> dict:
    """Generate SEO metadata from the final blog post."""
    extractor = llm.with_structured_output(SEOMeta)
    seo = extractor.invoke([
        SystemMessage(content=SEO_SYSTEM),
        HumanMessage(content=f"Blog post:\n{state.get('final_md', state.get('merged_md', ''))[:3000]}"),
    ])
    return {"seo": seo.model_dump()}