"""
graph.py
Assembles the full LangGraph Blog Writer Agent.

Full flow:
  START
    → router
    → (conditional) research | skip
    → orchestrator
    → fanout → [worker × N] (parallel)
    → reducer subgraph:
        merge_content → decide_images → generate_and_place_images
    → seo
    → END
"""
from __future__ import annotations
from datetime import date
from langgraph.graph import StateGraph, START, END
from blog_agent.schemas import State

# Add at the top of graph.py
from typing import Callable, Optional

# Global callback for progress
_progress_callback: Optional[Callable] = None

def set_progress_callback(callback: Callable):
    """Set callback function to receive progress updates"""
    global _progress_callback
    _progress_callback = callback

def emit_progress(node_name: str, status: str, detail: str = ""):
    """Emit progress update"""
    if _progress_callback:
        _progress_callback(node_name, status, detail)

from blog_agent.nodes.graph_nodes import (
    router_node, route_next,
    research_node,
    orchestrator_node,
    fanout,
    worker_node,
    merge_content, decide_images, generate_and_place_images,
    seo_node,
)


# ─────────────────────────────────────────────
# Reducer Subgraph
# ─────────────────────────────────────────────
def build_reducer_subgraph():
    g = StateGraph(State)
    g.add_node("merge_content", merge_content)
    g.add_node("decide_images", decide_images)
    g.add_node("generate_and_place_images", generate_and_place_images)

    g.add_edge(START, "merge_content")
    g.add_edge("merge_content", "decide_images")
    g.add_edge("decide_images", "generate_and_place_images")
    g.add_edge("generate_and_place_images", END)
    return g.compile()


# ─────────────────────────────────────────────
# Main Graph
# ─────────────────────────────────────────────
def build_graph():
    reducer_subgraph = build_reducer_subgraph()

    g = StateGraph(State)

    g.add_node("router", router_node)
    g.add_node("research", research_node)
    g.add_node("orchestrator", orchestrator_node)
    g.add_node("worker", worker_node)
    g.add_node("reducer", reducer_subgraph)
    g.add_node("seo", seo_node)

    g.add_edge(START, "router")
    g.add_conditional_edges(
        "router",
        route_next,
        {"research": "research", "orchestrator": "orchestrator"},
    )
    g.add_edge("research", "orchestrator")
    g.add_conditional_edges("orchestrator", fanout, ["worker"])
    g.add_edge("worker", "reducer")
    g.add_edge("reducer", "seo")
    g.add_edge("seo", END)

    return g.compile()


# ─────────────────────────────────────────────
# Helper: run the agent
# ─────────────────────────────────────────────
def run_blog_agent(
    topic: str,
    tone: str = "casual",
    language: str = "english",
    blog_kind_hint: str = "explainer",
) -> dict:
    """
    Run the blog agent end-to-end.

    Args:
        topic:          Blog topic / prompt from user
        tone:           "formal" | "casual" | "storytelling"
        language:       "english" | "hindi" | "hinglish"
        blog_kind_hint: "explainer" | "tutorial" | "news_roundup" | "comparison" | "system_design"

    Returns:
        Final state dict with keys: final_md, seo, plan, sections, etc.
    """
    app = build_graph()

    initial_state: State = {
        "topic": topic,
        "tone": tone,
        "language": language,
        "blog_kind_hint": blog_kind_hint,

        # filled by nodes
        "mode": "",
        "needs_research": False,
        "queries": [],
        "evidence": [],
        "plan": None,
        "as_of": date.today().isoformat(),
        "recency_days": 90,
        "sections": [],
        "merged_md": "",
        "md_with_placeholders": "",
        "image_specs": [],
        "seo": None,
        "final_md": "",
    }

    final_state = app.invoke(initial_state)
    return final_state
