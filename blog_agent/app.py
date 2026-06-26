"""
app.py  ← run with:  streamlit run app.py

Streamlit UI for the Blog Writer Agent.
Features:
  - Topic input
  - Tone selector (formal / casual / storytelling)
  - Language selector (English / Hindi / Hinglish)
  - Blog kind hint selector
  - Live progress via st.status with detailed steps
  - Multiple tabs: Plan, Evidence, Preview, Images, Logs
  - Download as .md / .pdf / .docx
  - SEO metadata panel
  - Past blogs loader
  - Blog History
  - Real-time progress tracking
"""
from __future__ import annotations

import sys
import os
import json
import re
from pathlib import Path
from datetime import datetime, date
from typing import Any, Dict, Optional, List, Iterator, Tuple

from dotenv import load_dotenv
load_dotenv()  # Load .env file before anything else

import streamlit as st
import pandas as pd

# ── make sure blog_agent package is importable ─────────────────
sys.path.insert(0, str(Path(__file__).parent))
os.makedirs("output", exist_ok=True)
os.makedirs("output/images", exist_ok=True)
os.makedirs("images", exist_ok=True)  # For image downloads

# ── page config ────────────────────────────────────────────────
st.set_page_config(
    page_title="✍️ AI Blog Writer",
    page_icon="✍️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── custom CSS ─────────────────────────────────────────────────
st.markdown("""
<style>
    .main { padding-top: 1rem; }
    .stTextArea textarea { font-size: 16px; }
    .blog-preview {
        background: #fafafa;
        border-radius: 12px;
        padding: 2rem;
        border: 1px solid #e0e0e0;
        line-height: 1.8;
    }
    .seo-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        border-radius: 10px;
        padding: 1.2rem;
        color: white;
    }
    .metric-pill {
        display: inline-block;
        background: rgba(255,255,255,0.2);
        border-radius: 20px;
        padding: 4px 12px;
        margin: 4px;
        font-size: 13px;
    }
    .step-complete {
        color: #00cc66;
    }
    .step-in-progress {
        color: #ffaa00;
    }
    .log-entry {
        font-family: monospace;
        font-size: 13px;
        padding: 2px 0;
        border-bottom: 1px solid #f0f0f0;
    }
    .log-time {
        color: #888;
        margin-right: 10px;
    }
    .log-info { color: #2196F3; }
    .log-success { color: #4CAF50; }
    .log-warning { color: #FF9800; }
    .log-error { color: #f44336; }
</style>
""", unsafe_allow_html=True)

# ── Helper functions ──────────────────────────────────────────
def safe_slug(title: str) -> str:
    s = title.strip().lower()
    s = re.sub(r"[^a-z0-9 _-]+", "", s)
    s = re.sub(r"\s+", "_", s).strip("_")
    return s or "blog"

def extract_title_from_md(md: str, fallback: str) -> str:
    """Extract first # heading from markdown"""
    for line in md.splitlines():
        if line.startswith("# "):
            t = line[2:].strip()
            return t or fallback
    return fallback

def list_past_blogs() -> List[Path]:
    """List all markdown files in current directory"""
    cwd = Path(".")
    files = [p for p in cwd.glob("*.md") if p.is_file()]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return files

def read_md_file(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace")

# ── Blog History Management ──────────────────────────────────
BLOG_HISTORY_FILE = Path("blog_history.json")

def load_blog_history() -> List[Dict]:
    """Load blog history from JSON file"""
    if BLOG_HISTORY_FILE.exists():
        try:
            with open(BLOG_HISTORY_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return []
    return []

def save_blog_to_history(blog_data: Dict):
    """Save a blog to history"""
    history = load_blog_history()
    
    # Add timestamp
    blog_data["timestamp"] = datetime.now().isoformat()
    
    # Add to history (newest first)
    history.insert(0, blog_data)
    
    # Keep only last 50
    history = history[:50]
    
    with open(BLOG_HISTORY_FILE, 'w', encoding='utf-8') as f:
        json.dump(history, f, indent=2, ensure_ascii=False)

def get_blog_history() -> List[Dict]:
    """Get blog history"""
    return load_blog_history()

# ── SIDEBAR — Controls ────────────────────────────────────────
with st.sidebar:
    st.image("https://img.icons8.com/fluency/96/blog.png", width=60)
    st.title("Blog Writer Agent")
    st.caption("Powered by Groq LLaMA + LangGraph")
    st.divider()

    st.subheader("🎛️ Settings")

    tone = st.selectbox(
        "✍️ Writing Tone",
        options=["casual", "formal", "storytelling"],
        index=0,
        help=(
            "**Casual** – Conversational, friendly, uses 'you'\n\n"
            "**Formal** – Authoritative, third-person, no contractions\n\n"
            "**Storytelling** – Narrative arc with examples and analogies"
        ),
    )

    language = st.selectbox(
        "🌐 Language",
        options=["english", "hindi", "hinglish"],
        index=0,
        help=(
            "**English** – Standard English\n\n"
            "**Hindi** – Full Hindi content\n\n"
            "**Hinglish** – Natural Hindi+English mix (Indian tech style)"
        ),
    )

    blog_kind = st.selectbox(
        "📄 Blog Kind",
        options=["explainer", "tutorial", "comparison", "system_design", "news_roundup"],
        index=0,
        help="Hint to the agent — it may override if your topic suggests otherwise.",
    )

    st.divider()
    st.caption("🖼️ Images: Pollinations.ai — FREE, no API key needed")
    st.caption("📚 [LangGraph Docs](https://langchain-ai.github.io/langgraph/)")
    
    # ── Blog History Section ──────────────────────────────────
    st.divider()
    st.subheader("📚 Blog History")
    
    history = get_blog_history()
    if not history:
        st.caption("No blogs generated yet.")
    else:
        # Show last 5 blogs
        for i, blog in enumerate(history[:5]):
            title = blog.get("title", "Untitled Blog")[:40]
            date_str = blog.get("timestamp", "")[:16].replace("T", " ")
            if st.button(f"📄 {title}...", key=f"history_{i}"):
                # Load blog from history
                st.session_state["blog_md"] = blog.get("content", "")
                st.session_state["seo_data"] = blog.get("seo", {})
                st.rerun()
        
        if len(history) > 5:
            st.caption(f"... and {len(history) - 5} more")

# ═══════════════════════════════════════════════════════════════
# MAIN AREA
# ═══════════════════════════════════════════════════════════════
st.title("✍️ AI Blog Writer Agent")
st.caption("Generates full blog posts with images, SEO metadata, and exports — powered by Groq (free).")

# Topic input
topic = st.text_area(
    "📝 What should the blog be about?",
    placeholder=(
        "Examples:\n"
        "• How LangGraph works for building AI agents\n"
        "• Flutter vs React Native in 2025 — which one to pick?\n"
        "• Is कोई मतलब नहीं सीखना RAG? (Hinglish)\n"
        "• Latest AI news this week\n"
        "• Build a REST API with FastAPI and PostgreSQL (tutorial)"
    ),
    height=120,
)

col_gen, col_clear = st.columns([1, 5])
with col_gen:
    generate_btn = st.button("🚀 Generate Blog", type="primary", use_container_width=True)
with col_clear:
    if st.button("🗑️ Clear Results", use_container_width=False):
        for key in ["result", "blog_md", "seo_data", "last_out", "loaded_blog", "logs", "progress_logs"]:
            st.session_state.pop(key, None)
        st.rerun()

# ── Tabs for displaying results ──────────────────────────────
tab_plan, tab_evidence, tab_preview, tab_images, tab_logs, tab_seo, tab_history = st.tabs(
    ["🧩 Plan", "🔎 Evidence", "📝 Preview", "🖼️ Images", "🧾 Logs", "🔎 SEO", "📚 History"]
)

# Storage for logs
if "logs" not in st.session_state:
    st.session_state["logs"] = []
if "progress_logs" not in st.session_state:
    st.session_state["progress_logs"] = []

# ═══════════════════════════════════════════════════════════════
# GENERATION
# ═══════════════════════════════════════════════════════════════
if generate_btn:
    if not topic.strip():
        st.warning("Please enter a topic first!")
        st.stop()

    if not os.getenv("GROQ_API_KEY"):
        st.error("⚠️ GROQ_API_KEY not found in environment. Please set it in your .env file.")
        st.stop()

    # Clear previous logs
    st.session_state["logs"] = []
    st.session_state["progress_logs"] = []
    logs = st.session_state["logs"]
    progress_logs = st.session_state["progress_logs"]

    # Run the agent with live status updates
    with st.status("🤖 Agent is thinking...", expanded=True) as status:
        try:
            from blog_agent.graph import run_blog_agent
            
            # ✅ Step 1: Initialization
            status.write("🔍 **Step 1: Initializing...**")
            progress_logs.append({"time": datetime.now().strftime("%H:%M:%S"), "step": "Initialization", "status": "⏳ In Progress"})
            logs.append("🚀 Starting blog generation")
            
            # ✅ Step 2: Research & Planning
            status.write("🔎 **Step 2: Researching & Planning...**")
            progress_logs.append({"time": datetime.now().strftime("%H:%M:%S"), "step": "Research & Planning", "status": "⏳ In Progress"})
            logs.append("🔍 Researching topic...")
            
            # Run the agent
            result = run_blog_agent(
                topic=topic.strip(),
                tone=tone,
                language=language,
                blog_kind_hint=blog_kind,
            )
            
            # ✅ Step 3: Writing Sections
            if result.get("plan") is not None:
                status.write("✍️ **Step 3: Writing Sections...**")
                progress_logs.append({"time": datetime.now().strftime("%H:%M:%S"), "step": "Writing Sections", "status": "✅ Complete"})
                logs.append(f"✅ Plan created with {len(result['plan'].tasks) if hasattr(result['plan'], 'tasks') else '?'} sections")
            
            # ✅ Step 4: Generating Images
            if result.get("image_specs"):
                status.write("🖼️ **Step 4: Generating Images...**")
                progress_logs.append({"time": datetime.now().strftime("%H:%M:%S"), "step": "Generating Images", "status": "✅ Complete"})
                logs.append(f"🖼️ Generated {len(result['image_specs'])} images")
            
            # ✅ Step 5: SEO Optimization
            if result.get("seo"):
                status.write("🔎 **Step 5: SEO Optimization...**")
                progress_logs.append({"time": datetime.now().strftime("%H:%M:%S"), "step": "SEO Optimization", "status": "✅ Complete"})
                logs.append("🔎 SEO metadata extracted")
            
            # ✅ Step 6: Final Assembly
            if result.get("final_md"):
                status.write("📝 **Step 6: Final Assembly...**")
                progress_logs.append({"time": datetime.now().strftime("%H:%M:%S"), "step": "Final Assembly", "status": "✅ Complete"})
                logs.append("📝 Blog assembled successfully")
            
            # ✅ Complete
            status.write("✅ **Blog generation complete!**")
            progress_logs.append({"time": datetime.now().strftime("%H:%M:%S"), "step": "Complete", "status": "🎉 Done!"})
            status.update(label="✅ Blog generated successfully!", state="complete", expanded=False)

            # Cache in session state
            st.session_state["result"] = result
            st.session_state["blog_md"] = result.get("final_md", "")
            st.session_state["seo_data"] = result.get("seo", {})
            st.session_state["last_out"] = result
            
            # Extract plan for plan tab
            st.session_state["plan_data"] = result.get("plan")
            st.session_state["evidence_data"] = result.get("evidence", [])
            st.session_state["image_specs"] = result.get("image_specs", [])
            
            # ✅ Save to blog history
            blog_title = "Untitled Blog"
            if result.get("plan"):
                if hasattr(result["plan"], "blog_title"):
                    blog_title = result["plan"].blog_title
                elif isinstance(result["plan"], dict):
                    blog_title = result["plan"].get("blog_title", "Untitled Blog")
            
            save_blog_to_history({
                "title": blog_title,
                "topic": topic.strip(),
                "tone": tone,
                "language": language,
                "content": result.get("final_md", ""),
                "seo": result.get("seo", {}),
                "word_count": len(result.get("final_md", "").split())
            })
            
            logs.append("✅ Generation complete")
            logs.append(f"📊 Word count: {len(result.get('final_md', '').split())}")

        except Exception as e:
            status.update(label="❌ Error", state="error")
            st.error(f"Something went wrong: {e}")
            st.exception(e)
            progress_logs.append({"time": datetime.now().strftime("%H:%M:%S"), "step": "Error", "status": f"❌ {str(e)}"})
            logs.append(f"❌ Error: {str(e)}")
            st.stop()


# ═══════════════════════════════════════════════════════════════
# RESULTS DISPLAY - TABS
# ═══════════════════════════════════════════════════════════════

# ── PLAN TAB ─────────────────────────────────────────────────
with tab_plan:
    st.subheader("📋 Blog Plan")
    plan_data = st.session_state.get("plan_data")
    
    if plan_data:
        # Display plan details
        if hasattr(plan_data, "model_dump"):
            plan_dict = plan_data.model_dump()
        elif isinstance(plan_data, dict):
            plan_dict = plan_data
        else:
            plan_dict = json.loads(json.dumps(plan_data, default=str))
        
        st.write(f"**Title:** {plan_dict.get('blog_title', 'N/A')}")
        
        col1, col2, col3 = st.columns(3)
        col1.metric("🎯 Audience", plan_dict.get('audience', 'N/A'))
        col2.metric("🎭 Tone", plan_dict.get('tone', 'N/A'))
        col3.metric("📄 Blog Kind", plan_dict.get('blog_kind', 'N/A'))
        
        tasks = plan_dict.get('tasks', [])
        if tasks:
            st.write("**📝 Task Breakdown:**")
            df = pd.DataFrame([
                {
                    "Section": t.get('title', f"Task {t.get('id')}"),
                    "Word Count": t.get('target_words', 'N/A'),
                    "Research": "✅" if t.get('requires_research') else "❌",
                    "Citations": "✅" if t.get('requires_citations') else "❌",
                    "Code": "✅" if t.get('requires_code') else "❌",
                    "Tags": ", ".join(t.get('tags', []))
                }
                for t in tasks
            ])
            st.dataframe(df, use_container_width=True, hide_index=True)
            
            with st.expander("📄 Full Plan Details"):
                st.json(plan_dict)
    else:
        st.info("ℹ️ No plan available. Generate a blog first or load a past blog.")

# ── EVIDENCE TAB ──────────────────────────────────────────────
with tab_evidence:
    st.subheader("🔎 Evidence & Research")
    evidence_data = st.session_state.get("evidence_data", [])
    
    if evidence_data:
        rows = []
        for e in evidence_data:
            if hasattr(e, "model_dump"):
                e = e.model_dump()
            rows.append({
                "Title": e.get('title', 'N/A'),
                "Published": e.get('published_at', 'N/A'),
                "Source": e.get('source', 'N/A'),
                "URL": e.get('url', 'N/A')
            })
        df = pd.DataFrame(rows)
        st.dataframe(df, use_container_width=True, hide_index=True)
        
        with st.expander("📄 Detailed Evidence"):
            st.json(evidence_data)
    else:
        st.info("ℹ️ No evidence found. This might be a closed-book generation or no research was needed.")

# ── PREVIEW TAB ──────────────────────────────────────────────
with tab_preview:
    st.subheader("📖 Blog Preview")
    blog_md = st.session_state.get("blog_md", "")
    
    if blog_md:
        # ✅ Custom renderer for images in markdown
        import re
        from pathlib import Path
        
        # Function to render markdown with local images
        def render_markdown_with_images(md_text: str):
            # Find all image markdown patterns: ![alt](path)
            img_pattern = r'!\[([^\]]*)\]\(([^)]+)\)'
            
            # Split the text into parts
            parts = re.split(img_pattern, md_text)
            
            # Process parts: text, alt, path, text, alt, path, ...
            i = 0
            while i < len(parts):
                if i + 2 < len(parts) and parts[i+1] and parts[i+2]:
                    # This is an image: parts[i] is text before, parts[i+1] is alt, parts[i+2] is path
                    text_before = parts[i]
                    alt_text = parts[i+1]
                    img_path = parts[i+2]
                    
                    # Render text before
                    if text_before.strip():
                        st.markdown(text_before)
                    
                    # Check if image exists
                    img_file = Path(img_path)
                    if img_file.exists():
                        st.image(str(img_file), caption=alt_text if alt_text else None, width='stretch')
                    else:
                        # Try to find in output/images
                        alt_img = Path("output/images") / Path(img_path).name
                        if alt_img.exists():
                            st.image(str(alt_img), caption=alt_text if alt_text else None, width='stretch')
                        else:
                            st.warning(f"🖼️ Image not found: {img_path}")
                    
                    i += 3
                else:
                    # Remaining text
                    if parts[i].strip():
                        st.markdown(parts[i])
                    i += 1
        
        # Check if markdown has images
        if re.search(r'!\[([^\]]*)\]\(([^)]+)\)', blog_md):
            render_markdown_with_images(blog_md)
        else:
            # No images, render as normal markdown
            st.markdown(blog_md)
        
        # ✅ Also show generated images separately if they exist
        images_dir = Path("output/images")
        if images_dir.exists():
            image_files = list(images_dir.glob("*.png")) + list(images_dir.glob("*.jpg")) + list(images_dir.glob("*.jpeg"))
            if image_files:
                st.divider()
                st.subheader("🖼️ Generated Images")
                
                # Show up to 3 images in a row
                cols = st.columns(min(3, len(image_files)))
                for idx, img_path in enumerate(image_files[:3]):
                    with cols[idx % 3]:
                        # Get filename without extension for caption
                        caption = img_path.stem.replace("-", " ").replace("_", " ").title()
                        st.image(str(img_path), caption=caption, width='stretch')
        
        # Download options
        st.divider()
        col1, col2, col3 = st.columns(3)
        
        # Get title for filename
        seo_data = st.session_state.get("seo_data", {})
        if seo_data:
            if hasattr(seo_data, 'model_dump'):
                seo_dict = seo_data.model_dump()
                slug = seo_dict.get("slug", "blog")
            elif isinstance(seo_data, dict):
                slug = seo_data.get("slug", "blog")
            else:
                slug = "blog"
        else:
            slug = "blog"
        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        base_name = f"{slug}_{timestamp}"
        
        # ✅ Markdown Download - Always Available
        with col1:
            st.download_button(
                label="📄 Download Markdown",
                data=blog_md.encode("utf-8"),
                file_name=f"{base_name}.md",
                mime="text/markdown",
                width='stretch',
            )
        
        # ✅ PDF Export - With better error handling
        with col2:
            try:
                from blog_agent.utils.export import export_pdf
                result = st.session_state.get("result", {})
                plan = result.get("plan")
                
                # Get title properly
                if plan:
                    if hasattr(plan, 'blog_title'):
                        plan_title = plan.blog_title
                    elif isinstance(plan, dict):
                        plan_title = plan.get("blog_title", "Blog Post")
                    else:
                        plan_title = "Blog Post"
                else:
                    plan_title = "Blog Post"
                
                pdf_path = Path(f"output/{base_name}.pdf")
                export_pdf(blog_md, pdf_path, title=plan_title)
                
                with open(pdf_path, "rb") as f:
                    st.download_button(
                        label="📕 Download PDF",
                        data=f.read(),
                        file_name=f"{base_name}.pdf",
                        mime="application/pdf",
                        width='stretch',
                    )
            except ImportError as e:
                st.error(f"❌ Package not installed: {e}")
                st.code("pip install fpdf2", language="bash")
            except Exception as e:
                st.error(f"❌ PDF Export failed: {str(e)}")
                st.code("pip install fpdf2 pillow", language="bash")
        
        # ✅ DOCX Export - With better error handling
        with col3:
            try:
                from blog_agent.utils.export import export_docx
                result = st.session_state.get("result", {})
                plan = result.get("plan")
                
                # Get title properly
                if plan:
                    if hasattr(plan, 'blog_title'):
                        plan_title = plan.blog_title
                    elif isinstance(plan, dict):
                        plan_title = plan.get("blog_title", "Blog Post")
                    else:
                        plan_title = "Blog Post"
                else:
                    plan_title = "Blog Post"
                
                docx_path = Path(f"output/{base_name}.docx")
                export_docx(blog_md, docx_path, title=plan_title)
                
                with open(docx_path, "rb") as f:
                    st.download_button(
                        label="📘 Download DOCX",
                        data=f.read(),
                        file_name=f"{base_name}.docx",
                        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        width='stretch',
                    )
            except ImportError as e:
                st.error(f"❌ Package not installed: {e}")
                st.code("pip install python-docx", language="bash")
            except Exception as e:
                st.error(f"❌ DOCX Export failed: {str(e)}")
                st.code("pip install python-docx", language="bash")
    else:
        st.info("ℹ️ No blog content available. Generate a blog or load a past blog.")

# ── IMAGES TAB ────────────────────────────────────────────────
with tab_images:
    st.subheader("🖼️ Generated Images")
    image_specs = st.session_state.get("image_specs", [])
    images_dir = Path("output/images")
    
    if image_specs:
        st.write("**Image Plan:**")
        st.json(image_specs)
    
    if images_dir.exists() and any(images_dir.iterdir()):
        image_files = [p for p in images_dir.iterdir() if p.is_file()]
        if image_files:
            cols = st.columns(2)
            for idx, img_path in enumerate(image_files):
                with cols[idx % 2]:
                    st.image(str(img_path), caption=img_path.name, use_container_width=True)
            
            # Download all images as zip
            import zipfile
            from io import BytesIO
            zip_buffer = BytesIO()
            with zipfile.ZipFile(zip_buffer, 'w') as zip_file:
                for img_path in image_files:
                    zip_file.write(img_path, img_path.name)
            
            st.download_button(
                label="📦 Download All Images (ZIP)",
                data=zip_buffer.getvalue(),
                file_name="blog_images.zip",
                mime="application/zip",
                use_container_width=True,
            )
        else:
            st.info("ℹ️ No images found in the output/images directory.")
    else:
        st.info("ℹ️ No images generated for this blog.")

# ── LOGS TAB ──────────────────────────────────────────────────
with tab_logs:
    st.subheader("🧾 Process Logs")
    
    # Display progress logs with nice formatting
    progress_logs = st.session_state.get("progress_logs", [])
    logs = st.session_state.get("logs", [])
    
    if progress_logs or logs:
        # Show progress steps
        if progress_logs:
            st.write("**📊 Progress Steps:**")
            for log in progress_logs:
                col1, col2, col3 = st.columns([2, 3, 2])
                with col1:
                    st.caption(f"🕐 {log.get('time', '')}")
                with col2:
                    st.write(f"**{log.get('step', '')}**")
                with col3:
                    status = log.get('status', '')
                    if '✅' in status or 'Complete' in status or 'Done' in status:
                        st.success(status)
                    elif '❌' in status or 'Error' in status:
                        st.error(status)
                    elif '⏳' in status or 'In Progress' in status:
                        st.warning(status)
                    else:
                        st.info(status)
            st.divider()
        
        # Show detailed logs
        if logs:
            st.write("**📝 Detailed Logs:**")
            log_text = "\n".join(logs)
            st.text_area("Event Log", value=log_text, height=300, disabled=True)
        
        # Option to clear logs
        if st.button("🗑️ Clear Logs"):
            st.session_state["logs"] = []
            st.session_state["progress_logs"] = []
            st.rerun()
    else:
        st.info("ℹ️ No logs available. Generate a blog to see the process steps.")

# ── SEO TAB ──────────────────────────────────────────────────
with tab_seo:
    st.subheader("🔎 SEO Metadata")
    seo_data = st.session_state.get("seo_data", {})
    blog_md = st.session_state.get("blog_md", "")
    
    if seo_data:
        # Convert to dict if it's a Pydantic model
        if hasattr(seo_data, 'model_dump'):
            seo_dict = seo_data.model_dump()
        else:
            seo_dict = seo_data
            
        # Calculate word count
        word_count = len(blog_md.split()) if blog_md else 0
        
        st.markdown(f"""
<div class="seo-card">
<h3>📈 SEO Optimization</h3>
<p><b>Focus Keyword:</b> {seo_dict.get('focus_keyword', '—')}</p>
<p><b>Slug:</b> /{seo_dict.get('slug', '—')}</p>
<p><b>Meta Description:</b> {seo_dict.get('meta_description', '—')}</p>
<p><b>Read Time:</b> ~{seo_dict.get('estimated_read_time_minutes', max(1, word_count // 200))} min</p>
<p><b>Word Count:</b> {word_count:,}</p>
<p><b>Secondary Keywords:</b><br>
{''.join(f'<span class="metric-pill">{k}</span>' for k in seo_dict.get('secondary_keywords', []))}
</p>
</div>
""", unsafe_allow_html=True)
    else:
        st.info("ℹ️ SEO data not available. Generate a blog first.")

# ── HISTORY TAB ──────────────────────────────────────────────
with tab_history:
    st.subheader("📚 Blog History")
    
    history = get_blog_history()
    if not history:
        st.info("ℹ️ No blogs generated yet. Generate your first blog!")
    else:
        st.write(f"**Total Blogs:** {len(history)}")
        
        for i, blog in enumerate(history):
            with st.expander(f"📄 {blog.get('title', 'Untitled Blog')} - {blog.get('timestamp', '')[:16].replace('T', ' ')}"):
                col1, col2, col3, col4 = st.columns(4)
                col1.metric("📝 Words", blog.get('word_count', 0))
                col2.metric("🗣️ Tone", blog.get('tone', 'N/A'))
                col3.metric("🌐 Language", blog.get('language', 'N/A'))
                col4.metric("📅 Created", blog.get('timestamp', '')[:10])
                
                if st.button(f"📂 Load Blog {i+1}", key=f"load_{i}"):
                    st.session_state["blog_md"] = blog.get("content", "")
                    st.session_state["seo_data"] = blog.get("seo", {})
                    st.rerun()
                
                if st.button(f"🗑️ Delete {i+1}", key=f"delete_{i}"):
                    history.pop(i)
                    with open(BLOG_HISTORY_FILE, 'w', encoding='utf-8') as f:
                        json.dump(history, f, indent=2, ensure_ascii=False)
                    st.rerun()

# ── Stats in sidebar (if blog is generated) ──────────────────
if st.session_state.get("blog_md"):
    blog_md = st.session_state["blog_md"]
    word_count = len(blog_md.split())
    result = st.session_state.get("result", {})
    plan = result.get("plan")
    
    with st.sidebar:
        st.divider()
        st.subheader("📊 Stats")
        col1, col2 = st.columns(2)
        col1.metric("📝 Words", f"{word_count:,}")
        
        # ✅ FIX: Handle both Pydantic and dict
        if plan:
            if hasattr(plan, 'tasks'):  # Pydantic model
                sections_count = len(plan.tasks)
            elif isinstance(plan, dict):  # Dictionary
                sections_count = len(plan.get("tasks", []))
            else:
                sections_count = "?"
        else:
            sections_count = "?"
        col2.metric("📋 Sections", sections_count)
        
        if result.get("mode"):
            st.caption(f"🌐 Mode: {result.get('mode', '?').replace('_', ' ').title()}")
        st.caption(f"🗣️ Tone: {tone.title()}")
        
        # Show progress from last generation
        progress_logs = st.session_state.get("progress_logs", [])
        if progress_logs:
            st.divider()
            st.subheader("⏳ Last Run")
            for log in progress_logs[-3:]:
                st.caption(f"{log.get('time', '')} - {log.get('step', '')} {log.get('status', '')}")