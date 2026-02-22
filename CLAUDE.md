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
├── cli.py                 # Command-line interface
├── run_ui.py             # Launch web UI
├── run_all_tests.sh      # Master test runner
├── requirements.txt       # Python dependencies
│
├── data/                  # Created at runtime
│   ├── chroma/           # Vector database
│   ├── campaign.db       # SQLite database
│   └── backups/          # JSON backups
│
└── [Documentation files]
    ├── README.md
    ├── ARCHITECTURE.md
    ├── QUICK_REFERENCE.md
    └── [Various guides]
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

**4 Tools**:
1. `store_knowledge` - Create entities
2. `search_knowledge` - Semantic search
3. `query_structured` - Get by ID, list all, relationships
4. `generate_wiki` - Markdown wiki pages

**Pattern**: Each tool validates input → calls storage → formats output

### 3. Agent Layer (`src/agent.py`)
**Purpose**: AI that uses tools autonomously

**Current Implementation**: LangGraph `create_react_agent`
- **Model**: llama3.1:8b (local via Ollama)
- **Pattern**: ReAct (Reason + Act)
- **System Prompt**: Defines Bob's personality and behavior
- **Critical**: Uses `create_react_agent`, NOT manual tool binding

**Why this matters**: Earlier attempts with `bind_tools()` failed because Ollama doesn't format tool calls correctly. `create_react_agent` works.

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
5. **Run all tests** - `./run_all_tests.sh`

### Running Tests

```bash
# Set file descriptor limit first
ulimit -n 4096

# Run all tests (preferred)
./run_all_tests.sh

# Run specific test file
pytest tests/test_storage_read.py -v

# Run specific test
pytest tests/test_storage_read.py::test_get_by_id -v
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
   ./run_all_tests.sh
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

### Issue: Agent Hallucinating Tool Calls
**Symptom**: Agent says "I've stored..." but entity not in database
**Cause**: Wrong model or wrong agent pattern
**Solution**: Must use `create_react_agent` with `llama3.1:8b`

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

## Tool Calling Deep Dive

### Why create_react_agent?

We tried several approaches:
1. ❌ Manual keyword detection - fragile, limited
2. ❌ `bind_tools()` with Mistral - hallucinated calls
3. ❌ Custom StateGraph - complex, didn't work
4. ✅ `create_react_agent` with llama3.1 - WORKS!

### How It Works

```python
# src/agent.py
agent = create_react_agent(
    llm,                      # ChatOllama(llama3.1:8b)
    tools,                    # [store_knowledge, search_knowledge, ...]
    state_modifier=SYSTEM_PROMPT  # Bob's personality
)
```

**ReAct Loop**:
1. User: "Store this NPC: Thorin"
2. Agent thinks: "I should use store_knowledge"
3. Agent acts: Calls tool with extracted parameters
4. Tool executes: Actually stores in database
5. Agent observes: Gets confirmation from tool
6. Agent responds: "✅ Stored Thorin..."

### System Prompt Location

`src/agent.py`, line ~47: `SYSTEM_PROMPT = """..."""`

**Customize to**:
- Change Bob's personality
- Add rules to reduce hallucinations
- Enforce naming conventions
- Handle edge cases

**After editing**: Restart UI to pick up changes

---

## Model Information

### llama3.1:8b (Chat Model)
- **Purpose**: Conversational AI, tool calling
- **Size**: 4.7 GB
- **Why**: Best tool calling support in Ollama
- **Temperature**: 0 (deterministic for tool use)

### nomic-embed-text (Embedding Model)
- **Purpose**: Convert text → 768-dim vectors
- **Size**: 280 MB
- **Why**: Fast, accurate semantic search
- **Used for**: ChromaDB embeddings

### Why These Models?
- ✅ Run locally (privacy)
- ✅ Work with Ollama
- ✅ Proven tool calling (llama3.1)
- ✅ Good quality embeddings (nomic)
- ✅ Reasonable resource usage (~6-7GB RAM)

**Don't switch models without testing!** Other models may not support tool calling.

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
2. **Check ARCHITECTURE.md** for system design
3. **Check QUICK_REFERENCE.md** for common tasks
4. **Ask questions** if anything is unclear

### Before Making Changes

1. Understand which layer you're working in
2. Check if tests exist for that area
3. Understand the test patterns (tmp_path!)
4. Consider impact on other layers

### After Making Changes

1. Run all tests: `./run_all_tests.sh`
2. Test manually in UI if UI-related
3. Update documentation
4. Explain what changed and why

### Red Flags (Don't Do)

- ❌ Creating custom temp directories in tests
- ❌ Not closing KnowledgeBase instances
- ❌ Using `bind_tools()` instead of `create_react_agent`
- ❌ Switching models without testing
- ❌ Making changes without running tests
- ❌ Ignoring existing patterns

---

## Future Enhancement Ideas

### Logged Ideas (Not Implemented Yet)
1. **Relationship UI** - Tab to create entity relationships
2. **AI relationship detection** - Parse descriptions to suggest relationships
3. **Relationship graph visualization** - See entity connections visually
4. **Export to PDF wikis** - Generate campaign PDF
5. **Voice interface** - Talk to Bob
6. **Image generation** - AI-generated NPC portraits
7. **Multi-user** - Share campaign with other DMs
8. **Advanced search** - Boolean operators, filters

### Guidelines for New Features
- Does it align with "local-first" principle?
- Does it require new models/services?
- Can it be tested effectively?
- Will users actually use it?
- Is there a simpler solution?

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
3. Run diagnostic: `python diagnose_tools.py`
4. Check system prompt in `src/agent.py`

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
./run_all_tests.sh

# Launch UI
python run_ui.py

# CLI
python cli.py

# Clear database
python clear_database.py

# Diagnostics
python diagnose_tools.py
```

---

## Summary

**Remember**:
1. 🧪 **Test first** - Always write unit tests for new code and run `./run_all_tests.sh` to validate it works
2. 🏗️ **Follow layers** - Storage → Tools → Agent → UI
3. 🤖 **ReAct agent** - Use `create_react_agent`, not manual binding
4. 📚 **Read docs** - agent_history/ARCHITECTURE.md, agent_history/QUICK_REFERENCE.md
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
