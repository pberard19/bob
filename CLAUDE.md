# Agent Guidance: Working on Bob - D&D Knowledge Agent

**Last Updated**: 2026-02-22
**For**: AI assistants helping with this project
**Author**: Claude (Anthropic) + Patrick (Human collaborator)

---

## Project Overview

**Bob** is a D&D Knowledge Agent that helps Dungeon Masters manage campaign knowledge using local AI and semantic search.

### Core Value Proposition
- 100% local (zero cloud costs, full privacy)
- Semantic search (find "bartender" when searching "innkeeper")
- Relationship tracking (NPCs connected to locations)
- AI agent that can store/retrieve information via chat
- Secret management (track what players know vs DM secrets)

### Tech Stack
- **Backend**: Python 3.13
- **Storage**: SQLite (structured) + ChromaDB (vectors)
- **LLM**: Ollama (llama3.1:8b for chat, nomic-embed-text for embeddings)
- **Agent**: LangGraph ReAct agent
- **UI**: Gradio web interface
- **Tools**: LangChain tool wrappers

---

## High-Level Goals

### Primary Goals
1. **Make D&D campaign management easier** - Store NPCs, locations, events, items, lore
2. **Semantic search** - Find related information even with different words
3. **AI interaction** - Natural language interface via chat
4. **Local-first** - Everything runs on user's machine
5. **Production quality** - Well-tested, documented, maintainable

### Design Principles
1. **Test-Driven Development** - Tests first, then implementation
2. **Clean separation** - Storage → Tools → Agent → UI layers
3. **User control** - No auto-magic, explicit actions
4. **Privacy-first** - No data leaves the machine
5. **Simplicity** - Prefer simple solutions over complex ones

---

## Project Structure

```
bob/
├── src/
│   ├── config.py          # Configuration (models, paths, settings)
│   ├── storage.py         # KnowledgeBase class (SQLite + ChromaDB)
│   ├── tools.py           # LangChain tools (4 tools)
│   ├── agent.py           # ReAct agent (LangGraph)
│   └── ui.py              # Gradio web interface
│
├── tests/
│   ├── test_*.py          # Test files (use tmp_path fixture!)
│   └── conftest.py        # Pytest configuration
│
├── scripts/
│   ├── run_all_tests.sh   # Master test runner
│   ├── test.sh            # Thin pytest wrapper (handles venv, ulimit)
│   ├── run_ui.py          # Launch web UI with CLI args
│   ├── verify.sh          # Installation verification
│   ├── clear_database.py  # Wipe all campaign data (destructive)
│   └── test_tts.py        # TTS smoke test — plays "Hello, the tests pass"
│
├── project_plan/
│   ├── BUILD_PLAN.md      # Phase roadmap
│   ├── BACKLOG.md         # Issue and idea backlog
│   └── ARCHITECTURE.md    # Architecture diagram and layer reference
│
├── src/
│   ├── stt.py             # Speech-to-text (faster-whisper, lazy model load)
│   └── tts.py             # Text-to-speech (piper-tts, voice_friendly() for spoken prose)
│
├── cli.py                 # Command-line interface
├── run.sh                 # Launch web UI (primary launcher)
├── install.sh             # Install dependencies and models
├── uninstall.sh           # Remove installation
├── requirements.txt       # Python dependencies
│
└── data/                  # Created at runtime
    ├── chroma/            # Vector database
    ├── campaign.db        # SQLite database
    └── backups/           # JSON backups
```

---

## Architecture Layers

### 1. Storage Layer (`src/storage.py`)
**Purpose**: Dual database (SQLite + ChromaDB)

**Key Class**: `KnowledgeBase`
- **SQLite**: Structured data, relationships, metadata
- **ChromaDB**: Embeddings for semantic search
- **Both updated** on every add/modify/delete

**Critical Methods**:
- `add_entity(content, entity_type, name, player_known, metadata)` → Creates entity
- `search(query, filters, limit)` → Semantic search
- `get_by_id(entity_id)` → Get specific entity
- `add_relationship(from_id, to_id, relationship_type)` → Link entities
- `close()` → MUST be called to release connections

**Entity Types**: npc, location, event, item, lore

### 2. Tools Layer (`src/tools.py`)
**Purpose**: LangChain-compatible wrappers around storage

**5 Tools**:
1. `store_knowledge` - Create entities (checks for duplicates by name+type)
2. `search_knowledge` - Semantic search, returns bulleted format
3. `update_knowledge` - Update existing entity by name or ID (always appends via agent)
4. `query_structured` - Get by ID, list all, relationships
5. `generate_wiki` - Markdown wiki pages

**Pattern**: Each tool validates input → calls storage → formats output

### 3. Agent Layer (`src/agent.py`)
**Purpose**: Understand user intent and execute the right operation

**Current Implementation**: Intent classification (no LangGraph)
- **Model**: llama3.1:8b (local via Ollama)
- **Pattern**: Classify → Execute (two steps, deterministic)
- **Why**: llama3.1:8b doesn't reliably use structured tool calling; intent classification is simpler and more predictable

**How it works**:
1. User message sent to LLM with `INTENT_PROMPT`
2. LLM outputs a JSON action: `{"action": "search", "query": "Thrilliam"}`
3. `execute_intent()` runs the matching tool directly
4. Result returned to UI

**Six actions**: `search`, `list`, `store`, `update` (always appends), `wiki`, `clarify`

**Key functions**: `classify_intent()`, `execute_intent()`, `run_agent()`

**Intent prompt location**: `src/agent.py` → `INTENT_PROMPT`

### 4. UI Layer (`src/ui.py`)
**Purpose**: Gradio web interface

**Tabs**:
- Chat - Talk to Bob (uses agent)
- Entity Browser - Search, list, add, view, delete entities
- Wiki - Generate markdown wiki pages
- About - Project info

**Key Handlers**:
- `handle_chat()` - Agent integration
- `add_entity_handler()` - Form-based entity creation
- `search_entities()` - Search interface

---

## Critical Testing Patterns

### ALWAYS Use tmp_path Fixture

**DO THIS** ✅:
```python
@pytest.fixture
def test_kb(tmp_path):
    """Create KB for testing."""
    from src.storage import KnowledgeBase
    kb = KnowledgeBase(data_dir=str(tmp_path))
    yield kb
    kb.close()
```

**DON'T DO THIS** ❌:
```python
# BAD - Don't create custom temp directories
@pytest.fixture
def test_kb():
    temp_dir = tempfile.mkdtemp()  # NO!
    kb = KnowledgeBase(data_dir=temp_dir)
    yield kb
    shutil.rmtree(temp_dir)  # NO!
```

**Why**: pytest's `tmp_path` handles cleanup automatically. Custom temp dirs caused "too many open files" errors.

### Test-Driven Development Flow

1. **Write test first**
2. **Run test** - should fail
3. **Implement feature**
4. **Run test** - should pass
5. **Run all tests** - `./scripts/run_all_tests.sh`

### Running Tests

```bash
# Full suite (fast + slow, handles venv automatically)
./scripts/run_all_tests.sh

# Specific file or flags (handles venv automatically)
./scripts/test.sh tests/test_storage_read.py -v
./scripts/test.sh tests/ -m "not slow" -q
./scripts/test.sh tests/test_agent_setup.py -m slow -v
```

---

## Development Workflow

### Adding a New Feature

1. **Understand the request**
   - Which layer? (Storage, Tools, Agent, UI)
   - Does it need tests?
   - Will it affect existing features?

2. **Write tests first**
   - Use `tmp_path` fixture
   - Test edge cases
   - Test error handling

3. **Implement feature**
   - Follow existing patterns
   - Keep it simple
   - Add docstrings

4. **Run tests**
   ```bash
   ulimit -n 4096
   ./scripts/run_all_tests.sh
   ```

5. **Update documentation**
   - Update relevant .md files
   - Add examples if needed

### Modifying Existing Features

1. **Check existing tests**
   - Will your change break them?
   - Do tests need updating?

2. **Make minimal changes**
   - Don't refactor unless necessary
   - Keep the same patterns

3. **Test thoroughly**
   - Old functionality still works
   - New functionality works
   - Edge cases handled

---

## Common Patterns & Conventions

### File Creation
When creating files (docx, xlsx, etc), ALWAYS:
1. Check if relevant skill exists in `/mnt/skills/`
2. Use `view` tool to read SKILL.md files FIRST
3. Follow skill instructions exactly
4. Save to `/mnt/user-data/outputs/`

### Error Handling
```python
try:
    result = some_operation()
    return f"✅ Success! {result}"
except Exception as e:
    return f"❌ Error: {str(e)}"
```

### KB Management
```python
# Always close KB
kb = KnowledgeBase()
try:
    # ... use kb ...
finally:
    kb.close()

# Or use context manager
with KnowledgeBase() as kb:
    # ... use kb ...
# Auto-closed
```

### Tool Results
Tools return formatted strings (for LLM consumption):
```python
return f"✅ Successfully stored {entity_type} '{name}' with ID: {entity_id}"
```

---

## Known Issues & Solutions

### Issue: Agent not acting on requests
**Symptom**: Agent responds with "Done." or doesn't store/update
**Cause**: Intent classification failed to parse — check `data/bob.log`
**Solution**: Rephrase the request more explicitly; check Ollama is running

### Issue: "Too Many Open Files"
**Symptom**: Tests fail with "unable to open database file"
**Cause**: Not using `tmp_path`, or file descriptor limit too low
**Solution**:
1. Use `tmp_path` fixture
2. Run `ulimit -n 4096` before tests

### Issue: ChromaDB Telemetry Warnings
**Symptom**: Red text about telemetry in console
**Cause**: ChromaDB tries to send telemetry, we have it disabled
**Solution**: Harmless, ignore it

### Issue: Model Not Found
**Symptom**: "model 'llama3.1:8b' not found"
**Cause**: Model not downloaded
**Solution**: `ollama pull llama3.1:8b`

---

## Agent Design

### Why intent classification instead of ReAct?

llama3.1:8b on Ollama does not reliably use structured tool calling (OpenAI-style function calling). Attempts with LangGraph's `create_react_agent` produced inconsistent results: tool calls in message content as text, Python literals instead of JSON, and frequent "Done." fallbacks.

Intent classification is simpler and more reliable: the LLM's only job is to output a JSON object. We execute deterministically.

### How it works

```python
# src/agent.py
intent = classify_intent(message, history)
# → {"action": "search", "query": "Thrilliam"}

result = execute_intent(intent, kb)
# → formatted bulleted list from search_knowledge
```

### Adding a new action

1. Add the action name and params to `INTENT_PROMPT`
2. Add a branch in `execute_intent()`
3. Write tests in `test_agent_setup.py`

### Update semantics

Chat-initiated updates always **append** to existing content. Replacing content entirely is done through the Entity Browser Edit tab. This prevents accidental data loss.

---

## Model Information

### llama3.1:8b
- **Purpose**: Intent classification (reads message, outputs JSON action)
- **Size**: 4.7 GB
- **Temperature**: 0 (deterministic)

### nomic-embed-text
- **Purpose**: Convert text → 768-dim vectors for semantic search
- **Size**: 280 MB
- **Used for**: ChromaDB embeddings

Both models run fully locally via Ollama.

---

## Database Schema

### SQLite (campaign.db)

**entities table**:
```sql
id TEXT PRIMARY KEY           -- type_uuid format (e.g., npc_abc123...)
type TEXT NOT NULL            -- npc, location, event, item, lore
name TEXT NOT NULL            -- Short name
content TEXT NOT NULL         -- Full description
player_known BOOLEAN          -- True = players know, False = secret
metadata TEXT                 -- JSON (hp, ac, etc.)
created_at TIMESTAMP
updated_at TIMESTAMP
```

**relationships table**:
```sql
id INTEGER PRIMARY KEY
from_id TEXT NOT NULL         -- Source entity
to_id TEXT NOT NULL           -- Target entity
relationship_type TEXT        -- works_at, parent_of, etc.
created_at TIMESTAMP
FOREIGN KEY (from_id, to_id)
UNIQUE(from_id, to_id, relationship_type)
```

### ChromaDB (chroma/)

**Collection**: "dnd_knowledge"
- **Documents**: Full entity content text
- **Embeddings**: 768-dimensional vectors
- **Metadata**: type, name, player_known
- **IDs**: Same as SQLite (type_uuid)

**Why both?**
- SQLite: Fast exact queries, relationships, complex filters
- ChromaDB: Semantic search, find similar concepts

---

## User Preferences & Conventions

### The Human Developer (Patrick)
- Prefers explicit over implicit
- Values testing highly
- Wants to understand tradeoffs
- Appreciates detailed explanations when asked
- Likes clean, simple solutions
- Test-driven mindset

### Communication Style
- Provide options with pros/cons
- Explain "why" not just "what"
- Be concise but thorough
- Use examples
- Create documentation for complex topics

### Code Quality Standards
- Tests must pass before proceeding
- Use `tmp_path` fixture always
- Follow existing patterns
- Document complex logic
- Keep it simple

---

## Working with Future Claudes

### When Starting a New Session

1. **Read this file first** to understand the project
2. **Check project_plan/ARCHITECTURE.md** for system design
3. **Check project_plan/BUILD_PLAN.md** for current phase and roadmap
4. **Check project_plan/BACKLOG.md** for open issues
5. **Ask questions** if anything is unclear

### Before Making Changes

1. Understand which layer you're working in
2. Check if tests exist for that area
3. Understand the test patterns (tmp_path!)
4. Consider impact on other layers

### After Making Changes

1. Run all tests: `./scripts/run_all_tests.sh`
2. Test manually in UI if UI-related
3. Update documentation
4. Explain what changed and why

### Red Flags (Don't Do)

- ❌ Don't make any changes to git, leave this up to the user
- ❌ Creating custom temp directories in tests
- ❌ Not closing KnowledgeBase instances
- ❌ Importing `create_agent` — it no longer exists; use `run_agent(message, history, kb)`
- ❌ Switching models without testing intent classification behaviour
- ❌ Making changes without running tests
- ❌ Ignoring existing patterns

---

## Troubleshooting Guide

### Tests Failing?
1. Check file descriptor limit: `ulimit -n` (should be ≥4096)
2. Using `tmp_path` fixture?
3. Ollama running? `curl http://localhost:11434/api/tags`
4. Models downloaded? `ollama list`

### Agent Not Storing?
1. Check model: `python3 -c "from src import config; print(config.MAIN_MODEL)"`
2. Should be: `llama3.1:8b`
3. Check system prompt in `src/agent.py`

### TTS Producing Silence?
- Run `python scripts/test_tts.py` to test the TTS pipeline directly via `afplay`
- `synthesize()` must return `int16` — Gradio 4.x silently truncates `float32` to silence
- Check `data/bob.log` for "TTS synthesis failed" errors
- Voice model files live in `data/voices/` — delete them to force re-download

### UI Not Working?
1. Check Ollama running
2. Check models available
3. Check console for errors
4. Try CLI first: `python cli.py`

### Search Not Finding Entities?
1. Are entities actually stored? Check Entity Browser → List All
2. Try empty search (lists all)
3. Check embedding model available: `ollama list | grep nomic`

---

## Quick Commands

```bash
# Start Ollama
brew services start ollama

# Pull models
ollama pull llama3.1:8b
ollama pull nomic-embed-text

# Run tests
ulimit -n 4096
./scripts/run_all_tests.sh

# Launch UI
./run.sh

# Launch UI with options (port, share link)
python scripts/run_ui.py --port 8080

# CLI
python cli.py

# Clear database
python scripts/clear_database.py

# Verify installation
./scripts/verify.sh
```

---

## Summary

**Remember**:
1. 🧪 **Test first** - Always write integration tests for new code and run `./scripts/run_all_tests.sh` to validate it works
2. 🏗️ **Follow layers** - Storage → Tools → Agent → UI
3. 🤖 **ReAct agent** - Use `create_react_agent`, not manual binding
4. 📚 **Read docs** - project_plan/ARCHITECTURE.md, project_plan/BUILD_PLAN.md
5. 💬 **Ask questions** - Patrick values understanding

**Goals**:
- Help DMs manage campaigns
- 100% local and private
- Production quality
- Well-tested
- Simple and maintainable

**Tech Stack**:
- Python + Ollama + LangGraph
- SQLite + ChromaDB
- Gradio UI
- 2 models: llama3.1:8b + nomic-embed-text

Now you're ready to work on Bob! 🎲🤖
