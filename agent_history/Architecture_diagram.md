
## Complete Architecture Diagram
```
┌─────────────────────────────────────────────────────────────┐
│                         USER                                │
└─────────────┬───────────────────────────┬───────────────────┘
              │                           │
              │                           │
     ┌────────▼────────┐         ┌───────▼──────┐
     │   Web UI        │         │    CLI       │
     │   (Gradio)      │         │   (cli.py)   │
     │   run_ui.py     │         │              │
     └────────┬────────┘         └───────┬──────┘
              │                          │
              │ Both use                 │
              └──────────┬───────────────┘
                         │
                         ▼
              ┌──────────────────┐
              │   Agent Layer    │
              │  (src/agent.py)  │
              │                  │
              │  ChatOllama      │
              │  ↓               │
              │  Ollama API      │
              │  ↓               │
              │  qwen2.5:14b     │
              └────────┬─────────┘
                       │
                       │ calls
                       ▼
              ┌──────────────────┐
              │   Tools Layer    │
              │  (src/tools.py)  │
              │                  │
              │  @tool functions │
              │  ↓               │
              │  Validation      │
              │  ↓               │
              │  Format I/O      │
              └────────┬─────────┘
                       │
                       │ calls
                       ▼
              ┌──────────────────┐
              │  Storage Layer   │
              │ (src/storage.py) │
              │                  │
              │ KnowledgeBase    │
              │     class        │
              └────────┬─────────┘
                       │
          ┌────────────┼────────────┐
          │                         │
          ▼                         ▼
    ┌──────────┐            ┌─────────────┐
    │ ChromaDB │            │   SQLite    │
    │ (Vector) │            │ (Relations) │
    └──────────┘            └─────────────┘
          │                         │
          ▼                         ▼
    data/chroma/            data/campaign.db
    • Embeddings            • entities table
    • Documents             • relationships table
    • Metadata              • Full data
```
