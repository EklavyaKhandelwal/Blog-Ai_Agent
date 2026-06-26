---
title: Blog AI Agent
emoji: ✍️
colorFrom: indigo
colorTo: purple
sdk: streamlit
sdk_version: 1.35.0
app_file: blog_agent/app.py
pinned: false
---

# ✍️ Autonomous Multi-Agent Blog Orchestrator

An advanced stateful multi-agent system built with **LangGraph**, **LangChain**, and **Streamlit** that automates the process of researching, planning, writing, and compiling comprehensive technical blogs complete with AI-generated diagrams and SEO optimization.

---

## 🏛️ Architecture Overview

The system orchestrates collaboration between multiple specialized agents in a stateful graph topology:

```mermaid
graph TD
    Start([START]) --> Router{Router Node}
    
    Router -- Needs Research (Volatile) --> Research[Research Node: Tavily API]
    Router -- No Research (Evergreen) --> Orchestrator[Orchestrator Node: Outliner]
    
    Research --> Orchestrator
    
    Orchestrator --> FanOut[Parallel Fan-Out]
    
    subgraph Parallel Workers
        FanOut --> Worker1[Worker Agent 1]
        FanOut --> Worker2[Worker Agent 2]
        FanOut --> WorkerN[Worker Agent N]
    end
    
    Worker1 --> Reducer[Reducer Subgraph]
    Worker2 --> Reducer
    WorkerN --> Reducer
    
    subgraph Reducer Subgraph
        Reducer --> Merge[Merge Content]
        Merge --> DecideImg[Decide Images]
        DecideImg --> GenImg[Generate Images: Pollinations.ai]
    end
    
    GenImg --> SEO[SEO Node: Extract Keywords & Slug]
    SEO --> End([END - Export to PDF/Word/MD])
```

1. **Router Agent**: Analyzes the topic and classifies it as evergreen (`closed_book`), hybrid, or volatile (`open_book`), generating targeted search queries if live research is needed.
2. **Research Agent**: Connects to the **Tavily Search API** to fetch authority sources, filtering results based on specified recency constraints.
3. **Orchestrator Agent**: Outlines the blog structure into discrete tasks with targeted word counts, tone configurations, and code requirements.
4. **Parallel Writer Workers**: Concurrently write individual blog sections using LangGraph's dynamic `Send` routing API to implement a parallel fan-out/fan-in design pattern.
5. **Reducer Subgraph**: Merges all completed sections, analyzes content to decide on optimal image placements, generates custom visuals via **Pollinations.ai**, and replaces markdown placeholders.
6. **SEO Specialist**: Extracts keywords, calculates reading time, and writes optimized search engine descriptions.

---

## 🛠️ Features

* **Multi-Agent Orchestration**: Stateful agent logic using LangGraph to handle complex, non-linear pipelines.
* **Parallel Content Writing**: Generates long-form content quickly by writing multiple sections in parallel.
* **Dynamic Image Placement**: Automatically designs and generates custom graphic elements (architecture diagrams, flow charts) using AI image generation.
* **Interactive Controls**: Select writing tone (casual, formal, storytelling), language (English, Hindi, Hinglish), and layout structure.
* **Compilation & Export**: Download completed blogs as formatted Markdown, Word Documents (`.docx`), or PDF files with embedded images.
* **History Management**: Automatically saves generated articles to a local registry for instant reloading.

---

## 🚀 Setup & Local Execution

1. **Clone the repository:**
   ```bash
   git clone https://github.com/EklavyaKhandelwal/Blog-Ai_Agent.git
   cd Blog-Ai_Agent
   ```

2. **Install dependencies:**
   ```bash
   pip install -r blog_agent/requirements.txt
   ```

3. **Configure environment variables:**
   Create a `.env` file in the `blog_agent` folder:
   ```env
   GROQ_API_KEY=your_groq_api_key
   TAVILY_API_KEY=your_tavily_api_key
   ```

4. **Run the application:**
   ```bash
   streamlit run blog_agent/app.py
   ```
