# Bob - Architecture

## Layers

```
UI Layer       (src/ui.py, cli.py)
    ↓
Agent Layer    (src/agent.py)
    ↓
Tools Layer    (src/tools.py)
    ↓
Storage Layer  (src/storage.py)
    ↓
Config         (src/config.py)
```

Each layer depends only on the layer below it. Storage has no dependencies on any other src module. This separation is intentional — the table-side deployment in Phase C will likely replace the UI layer without touching anything below it.

## Data Flow

```
┌──────────────────────────────────────────────────────────┐
│                        USER                              │
└──────────┬───────────────────────────┬───────────────────┘
           │                           │
  ┌────────▼────────┐         ┌────────▼────────┐
  │   Web UI        │         │    CLI          │
  │   (Gradio)      │         │   (cli.py)      │
  └────────┬────────┘         └────────┬────────┘
           │                           │
           └──────────┬────────────────┘
                      ▼
           ┌──────────────────┐
           │   Agent Layer    │
           │  (src/agent.py)  │
           │  Intent classify │
           │  llama3.1:8b     │
           │  → execute direct│
           └────────┬─────────┘
                    ↓
           ┌──────────────────┐
           │   Tools Layer    │
           │  (src/tools.py)  │
           │  store_knowledge │
           │  search_knowledge│
           │  update_knowledge│
           │  query_structured│
           │  generate_wiki   │
           └────────┬─────────┘
                    ↓
           ┌──────────────────┐
           │  Storage Layer   │
           │ (src/storage.py) │
           │  KnowledgeBase   │
           └────────┬─────────┘
                    │
        ┌───────────┴───────────┐
        ▼                       ▼
  ┌──────────┐          ┌─────────────┐
  │ ChromaDB │          │   SQLite    │
  │ (vectors)│          │ (relations) │
  └──────────┘          └─────────────┘
  data/chroma/          data/campaign.db
```

## Models

| Model | Purpose | Size |
|---|---|---|
| `llama3.1:8b` | Intent classification — reads user message, outputs JSON action | 4.7 GB |
| `nomic-embed-text` | Embeddings for semantic search | 280 MB |

## Entity Types

`npc` · `location` · `event` · `item` · `lore`

Each entity has: `id`, `type`, `name`, `content`, `player_known`, `metadata` (JSON), `image_path`, `created_at`, `updated_at`

## Data Storage

| Store | Purpose |
|---|---|
| SQLite (`data/campaign.db`) | Structured data, relationships, fast exact queries |
| ChromaDB (`data/chroma/`) | 768-dim embeddings, semantic similarity search |

Both are updated on every write. IDs are shared across both stores.
