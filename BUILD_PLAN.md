# Bob - Test-Driven Build Plan

## Philosophy

We'll build Bob incrementally using Test-Driven Development (TDD):
1. Write tests that define expected behavior
2. Implement minimal code to pass tests
3. Verify integration between components
4. Iterate to next component

Each phase builds on the previous, with clear integration points and verification steps.

---

## Build Order Rationale

**Bottom-Up Approach:**
```
Storage Layer (foundation)
    ↓
Tools Layer (business logic)
    ↓
Agent Layer (orchestration)
    ↓
UI Layer (presentation)
```

**Why this order:**
- Storage has no dependencies, easiest to test in isolation
- Tools depend only on storage, can be tested with real DB
- Agent depends on tools, can be tested with mocked LLM
- UI depends on agent, tested end-to-end last

---

## Phase 1: Storage Layer

**Goal:** Create reliable, testable data persistence layer

**Components:**
- `src/config.py` - Configuration management
- `src/storage.py` - ChromaDB + SQLite wrapper

**Why Start Here:**
- Foundation for everything else
- No external dependencies (LLM not needed)
- Easiest to test in isolation
- Can verify data persistence immediately

### Phase 1.1: Configuration

**File:** `src/config.py`

**Purpose:** Centralize all settings, make testing easier

**Implementation:**
```python
# Settings for:
# - Model selection
# - Storage paths
# - API endpoints
# - UI configuration
```

**Tests:** `tests/test_config.py`

**What to Test:**
- [ ] Config loads default values
- [ ] Config respects environment variables
- [ ] Paths resolve correctly
- [ ] Invalid config raises appropriate errors

**Success Criteria:**
```bash
pytest tests/test_config.py -v
# All tests pass
```

**Integration Points:** None (leaf node)

---

### Phase 1.2: Database Initialization

**File:** `src/storage.py` (Part 1)

**Purpose:** Initialize ChromaDB and SQLite schemas

**Implementation:**
```python
class KnowledgeBase:
    def __init__(self, data_dir):
        # Initialize ChromaDB
        # Initialize SQLite
        # Create schemas
```

**Tests:** `tests/test_storage.py`

**What to Test:**
- [ ] ChromaDB client initializes
- [ ] SQLite connection establishes
- [ ] Tables are created correctly
- [ ] Multiple instances use same data
- [ ] Can reinitialize without errors
- [ ] Data directory is created if missing

**Success Criteria:**
```bash
pytest tests/test_storage.py::test_initialization -v
# ChromaDB files exist in data/chroma/
# SQLite file exists: data/campaign.db
# No errors, warnings only acceptable
```

**Integration Points:** Depends on `config.py`

---

### Phase 1.3: Entity Storage (Write)

**File:** `src/storage.py` (Part 2)

**Purpose:** Store entities with embeddings and metadata

**Implementation:**
```python
class KnowledgeBase:
    def add_entity(self, content, entity_type, metadata, player_known):
        # Generate embedding
        # Store in ChromaDB
        # Store in SQLite
        # Return entity_id
```

**Tests:** `tests/test_storage.py`

**What to Test:**
- [ ] Entity stored in ChromaDB with embedding
- [ ] Entity stored in SQLite with metadata
- [ ] Returns valid entity_id
- [ ] Handles duplicate IDs gracefully
- [ ] Validates entity_type enum
- [ ] Handles missing optional fields
- [ ] Stores player_known flag correctly
- [ ] Unicode content handled properly
- [ ] Large content (>10k chars) handled

**Success Criteria:**
```bash
pytest tests/test_storage.py::test_add_entity -v
# Can add NPC, Location, Event, Item, Lore
# Entity appears in both databases
# ID is retrievable
```

**Verification:**
```python
# Manual test in Python REPL
kb = KnowledgeBase("./data")
entity_id = kb.add_entity(
    content="Grendel Ironfoot, gruff bartender",
    entity_type="npc",
    metadata={"location": "tavern"},
    player_known=True
)
print(entity_id)  # Should return valid ID
```

**Integration Points:** Depends on Phase 1.2

---

### Phase 1.4: Entity Retrieval (Read)

**File:** `src/storage.py` (Part 3)

**Purpose:** Search and retrieve entities

**Implementation:**
```python
class KnowledgeBase:
    def search(self, query, filters, limit):
        # Generate query embedding
        # Search ChromaDB
        # Join with SQLite for metadata
        # Return results
    
    def get_by_id(self, entity_id):
        # Fetch from SQLite
        # Return entity dict
```

**Tests:** `tests/test_storage.py`

**What to Test:**
- [ ] Semantic search returns relevant results
- [ ] Filter by entity_type works
- [ ] Filter by player_known works
- [ ] Combined filters work (type AND player_known)
- [ ] Results ranked by relevance
- [ ] Limit parameter respected
- [ ] Empty query handled
- [ ] No results returns empty list
- [ ] get_by_id returns correct entity
- [ ] get_by_id with invalid ID returns None

**Success Criteria:**
```bash
pytest tests/test_storage.py::test_search -v
# Semantic search finds related entities
# Filters work correctly
# Results include all metadata
```

**Verification:**
```python
# Add test entities
kb.add_entity("Grendel runs the tavern", "npc", {}, True)
kb.add_entity("Tavern has 20 rooms", "location", {}, True)
kb.add_entity("Secret cult meeting", "event", {}, False)

# Search test
results = kb.search("bartender", filters={}, limit=5)
assert len(results) > 0
assert "Grendel" in results[0]['content']

# Filter test
public_only = kb.search("", filters={"player_known": True}, limit=10)
assert all(r['player_known'] == True for r in public_only)
```

**Integration Points:** Depends on Phase 1.3

---

### Phase 1.5: Relationships

**File:** `src/storage.py` (Part 4)

**Purpose:** Store and query entity relationships

**Implementation:**
```python
class KnowledgeBase:
    def add_relationship(self, from_id, to_id, relationship_type):
        # Store in SQLite relationships table
        
    def get_relationships(self, entity_id, direction):
        # Query relationships
        # Return related entities
```

**Tests:** `tests/test_storage.py`

**What to Test:**
- [ ] Can link two entities
- [ ] Relationship types validated
- [ ] Can query outbound relationships (entity -> others)
- [ ] Can query inbound relationships (others -> entity)
- [ ] Can query bidirectional
- [ ] Cyclic relationships handled
- [ ] Self-relationships handled
- [ ] Invalid entity IDs rejected

**Success Criteria:**
```bash
pytest tests/test_storage.py::test_relationships -v
# Relationships stored and retrieved
# Graph traversal works
```

**Verification:**
```python
# Create related entities
grendel_id = kb.add_entity("Grendel the bartender", "npc", {}, True)
son_id = kb.add_entity("Thomir, missing son", "npc", {}, True)
tavern_id = kb.add_entity("The Rusty Nail tavern", "location", {}, True)

# Add relationships
kb.add_relationship(grendel_id, son_id, "parent_of")
kb.add_relationship(grendel_id, tavern_id, "works_at")

# Query
children = kb.get_relationships(grendel_id, "outbound")
assert son_id in [r['to_id'] for r in children]
```

**Integration Points:** Depends on Phase 1.4

---

### Phase 1.6: Backup & Export

**File:** `src/storage.py` (Part 5)

**Purpose:** Export/import knowledge base

**Implementation:**
```python
class KnowledgeBase:
    def export_to_json(self):
        # Dump all entities + relationships to JSON
        
    def import_from_json(self, json_data):
        # Load entities and relationships
        # Handle conflicts
```

**Tests:** `tests/test_storage.py`

**What to Test:**
- [ ] Export creates valid JSON
- [ ] Export includes all entities
- [ ] Export includes all relationships
- [ ] Import recreates database
- [ ] Import handles existing data (merge vs overwrite)
- [ ] Round-trip preserves data (export -> import -> export matches)

**Success Criteria:**
```bash
pytest tests/test_storage.py::test_backup -v
# Can export to JSON
# Can import from JSON
# No data loss
```

**Integration Points:** Depends on Phase 1.5

---

### Phase 1 Complete: Storage Layer Integration Test

**File:** `tests/test_storage_integration.py`

**What to Test:**
- [ ] Create 50+ entities of mixed types
- [ ] Create 20+ relationships
- [ ] Perform 10 varied searches
- [ ] Export everything
- [ ] Wipe database
- [ ] Import from backup
- [ ] Verify all data restored correctly
- [ ] Performance acceptable (<100ms per search)

**Success Criteria:**
```bash
pytest tests/test_storage_integration.py -v
# End-to-end workflow works
# No data corruption
# Reasonable performance
```

---

## Phase 2: Tools Layer

**Goal:** Create agent tools that use storage layer

**Components:**
- `src/tools.py` - LangChain tool definitions

**Why This Order:**
- Storage layer verified and working
- Tools are pure functions, easy to test
- No agent orchestration complexity yet
- Can test with mock LLM responses

### Phase 2.1: Store Knowledge Tool

**File:** `src/tools.py` (Part 1)

**Purpose:** Tool for agent to store information

**Implementation:**
```python
@tool
def store_knowledge(content, entity_type, player_known=True, metadata=None):
    """Store information in the knowledge base."""
    # Use LLM to extract structured info from content
    # Call kb.add_entity()
    # Return confirmation message
```

**Tests:** `tests/test_tools.py`

**What to Test:**
- [ ] Tool callable with correct signature
- [ ] Stores entity in database
- [ ] Returns success message
- [ ] Extracts name from content (LLM call)
- [ ] Handles metadata correctly
- [ ] Validates entity_type
- [ ] Rejects empty content

**Success Criteria:**
```bash
pytest tests/test_tools.py::test_store_knowledge -v
# Tool executes successfully
# Entity appears in storage
# Returns proper message
```

**Verification:**
```python
# Manual tool invocation
result = store_knowledge.invoke({
    "content": "Elara Brightwind is the mayor",
    "entity_type": "npc",
    "player_known": True
})
print(result)  # Should confirm storage

# Verify in database
entities = kb.search("mayor", {}, 5)
assert len(entities) > 0
```

**Integration Points:** Depends on Phase 1 (storage)

---

### Phase 2.2: Search Knowledge Tool

**File:** `src/tools.py` (Part 2)

**Purpose:** Tool for agent to search knowledge base

**Implementation:**
```python
@tool
def search_knowledge(query, player_known_only=False, entity_types=None, limit=5):
    """Search the knowledge base semantically."""
    # Build filters
    # Call kb.search()
    # Format results for LLM
    # Return formatted string
```

**Tests:** `tests/test_tools.py`

**What to Test:**
- [ ] Returns relevant results
- [ ] Respects player_known filter
- [ ] Respects entity_type filter
- [ ] Respects limit parameter
- [ ] Formats results readably
- [ ] Handles no results gracefully
- [ ] Empty query handled

**Success Criteria:**
```bash
pytest tests/test_tools.py::test_search_knowledge -v
# Search returns expected results
# Filters work correctly
# Output format is LLM-friendly
```

**Integration Points:** Depends on Phase 1 + 2.1

---

### Phase 2.3: Query Structured Tool

**File:** `src/tools.py` (Part 3)

**Purpose:** Tool for exact lookups (relationships, specific fields)

**Implementation:**
```python
@tool
def query_structured(entity_id=None, query_type="relationships"):
    """Query structured data about entities."""
    # Handle different query types:
    # - relationships
    # - entity by ID
    # - list all of type
    # Return structured results
```

**Tests:** `tests/test_tools.py`

**What to Test:**
- [ ] Can get entity by ID
- [ ] Can list relationships
- [ ] Can list all entities of type
- [ ] Invalid ID returns helpful message
- [ ] Results include all relevant data

**Success Criteria:**
```bash
pytest tests/test_tools.py::test_query_structured -v
# Structured queries work
# Returns complete data
```

**Integration Points:** Depends on Phase 1

---

### Phase 2.4: Generate Wiki Tool (Basic)

**File:** `src/tools.py` (Part 4)

**Purpose:** Generate markdown wiki page for an entity

**Implementation:**
```python
@tool
def generate_wiki_page(entity_id):
    """Generate wiki-style markdown for an entity."""
    # Get entity
    # Get relationships
    # Use LLM to format as markdown
    # Return markdown string
```

**Tests:** `tests/test_tools.py`

**What to Test:**
- [ ] Generates valid markdown
- [ ] Includes entity content
- [ ] Includes relationships as links
- [ ] Includes metadata
- [ ] Handles entities without relationships
- [ ] Invalid entity ID handled

**Success Criteria:**
```bash
pytest tests/test_tools.py::test_generate_wiki -v
# Markdown output is valid
# Includes all entity data
# Links work (format: [Name](entity_id))
```

**Integration Points:** Depends on Phase 1 + LLM (Ollama)

---

### Phase 2 Complete: Tools Integration Test

**File:** `tests/test_tools_integration.py`

**What to Test:**
- [ ] Store 5 entities with store_knowledge
- [ ] Search for each using search_knowledge
- [ ] Query relationships with query_structured
- [ ] Generate wiki pages for all
- [ ] Verify wiki pages have correct links
- [ ] All tools work together cohesively

**Success Criteria:**
```bash
pytest tests/test_tools_integration.py -v
# Complete workflow using only tools
# All tools integrate properly
```

---

## Phase 3: Agent Layer

**Goal:** Orchestrate tools with LangGraph agent

**Components:**
- `src/agent.py` - LangGraph agent definition

**Why This Order:**
- Storage and tools verified
- Agent is pure orchestration
- Can test with tool call verification
- Can mock LLM for predictable testing

### Phase 3.1: Basic Agent Setup

**File:** `src/agent.py` (Part 1)

**Purpose:** Create minimal LangGraph agent with tools

**Implementation:**
```python
def create_agent():
    # Configure Ollama LLM
    # Bind tools
    # Define state graph
    # Return compiled agent
```

**Tests:** `tests/test_agent.py`

**What to Test:**
- [ ] Agent initializes without errors
- [ ] Tools are bound correctly
- [ ] Can invoke agent with simple query
- [ ] Agent state persists across turns
- [ ] Error handling works

**Success Criteria:**
```bash
pytest tests/test_agent.py::test_agent_creation -v
# Agent creates successfully
# Tools registered
# Basic invocation works
```

**Manual Verification:**
```python
agent = create_agent()
response = agent.invoke({"input": "Hello"})
print(response["output"])  # Should respond
```

**Integration Points:** Depends on Phase 2 (tools)

---

### Phase 3.2: Agent Routing Logic

**File:** `src/agent.py` (Part 2)

**Purpose:** Agent correctly chooses which tool to use

**Implementation:**
```python
# LangGraph state machine:
# START → classify_intent → route_to_tool → execute → format_response → END
```

**Tests:** `tests/test_agent.py`

**What to Test:**
- [ ] "Store this" triggers store_knowledge tool
- [ ] "What is X" triggers search_knowledge tool
- [ ] "Who is related to X" triggers query_structured tool
- [ ] "Show me wiki for X" triggers generate_wiki_page tool
- [ ] Ambiguous input prompts clarification
- [ ] Agent handles tool errors gracefully

**Success Criteria:**
```bash
pytest tests/test_agent.py::test_agent_routing -v
# Agent picks correct tool for each query type
# Tool results incorporated into response
```

**Verification:**
```python
# Test each query pattern
queries = [
    ("Store: Grendel is a bartender", "store_knowledge"),
    ("Who is the bartender?", "search_knowledge"),
    ("What are Grendel's relationships?", "query_structured"),
    ("Generate wiki for Grendel", "generate_wiki_page")
]

for query, expected_tool in queries:
    # Capture tool calls
    response = agent.invoke({"input": query})
    assert expected_tool in response["tool_calls"]
```

**Integration Points:** Depends on Phase 3.1

---

### Phase 3.3: Conversation Memory

**File:** `src/agent.py` (Part 3)

**Purpose:** Agent remembers conversation context

**Implementation:**
```python
# Add message history to state
# LLM sees previous messages
# Context used for follow-up questions
```

**Tests:** `tests/test_agent.py`

**What to Test:**
- [ ] Agent remembers previous messages
- [ ] Follow-up questions work ("What about his son?")
- [ ] Context influences tool selection
- [ ] Memory persists across invocations
- [ ] Can clear/reset conversation

**Success Criteria:**
```bash
pytest tests/test_agent.py::test_conversation_memory -v
# Multi-turn conversations work
# Context maintained
```

**Verification:**
```python
agent = create_agent()

# Turn 1
r1 = agent.invoke({"input": "Tell me about Grendel"})

# Turn 2 (implicit reference)
r2 = agent.invoke({"input": "What about his son?"})
# Should understand "his" refers to Grendel

assert "son" in r2["output"].lower()
```

**Integration Points:** Depends on Phase 3.2

---

### Phase 3.4: Player Knowledge Filtering

**File:** `src/agent.py` (Part 4)

**Purpose:** Agent respects player_known flag

**Implementation:**
```python
# Add player_known_filter to agent state
# Pass to search/query tools
# UI controls this flag
```

**Tests:** `tests/test_agent.py`

**What to Test:**
- [ ] When filter ON, only player-known entities returned
- [ ] When filter OFF, all entities returned
- [ ] Agent explains when withholding secret info
- [ ] Filter persists across conversation

**Success Criteria:**
```bash
pytest tests/test_agent.py::test_player_filter -v
# Filter works correctly
# Secrets hidden when enabled
```

**Integration Points:** Depends on Phase 3.3

---

### Phase 3 Complete: Agent Integration Test

**File:** `tests/test_agent_integration.py`

**What to Test:**
- [ ] Complete conversation flow:
  - Store 3 NPCs with relationships
  - Ask about each NPC
  - Ask about relationships
  - Generate wiki
  - Toggle player filter
  - Verify secrets hidden
- [ ] Agent handles errors gracefully
- [ ] Response quality acceptable (readable, coherent)

**Success Criteria:**
```bash
pytest tests/test_agent_integration.py -v
# End-to-end agent workflow succeeds
# All features work together
```

---

## Phase 4: UI Layer

**Goal:** Create web interface for agent interaction

**Components:**
- `src/ui.py` - Gradio interface

**Why Last:**
- All backend functionality working
- UI is just presentation layer
- Can test manually in browser
- Visual testing less critical

### Phase 4.1: Basic Chat Interface

**File:** `src/ui.py` (Part 1)

**Purpose:** Simple chat interface to agent

**Implementation:**
```python
import gradio as gr

def chat(message, history):
    # Call agent
    # Return response
    
demo = gr.ChatInterface(fn=chat)
demo.launch()
```

**Tests:** `tests/test_ui.py` (minimal - mostly manual)

**What to Test:**
- [ ] Gradio interface launches
- [ ] Can send message
- [ ] Receives response
- [ ] Chat history displays

**Success Criteria:**
```bash
# Manual test
./run.sh
# Open http://localhost:7860
# Send message, get response
```

**Integration Points:** Depends on Phase 3 (agent)

---

### Phase 4.2: Image Upload

**File:** `src/ui.py` (Part 2)

**Purpose:** Upload images for vision model processing

**Implementation:**
```python
# Add image input to UI
# Process with Qwen2-VL
# Include description in agent context
```

**Tests:** Manual testing

**What to Test:**
- [ ] Can upload image
- [ ] Vision model describes image
- [ ] Description sent to agent
- [ ] Agent uses description in response

**Success Criteria:**
```bash
# Upload character portrait
# Agent describes character
# Can store as NPC with description
```

**Integration Points:** Depends on Phase 4.1 + Ollama vision model

---

### Phase 4.3: Player Knowledge Toggle

**File:** `src/ui.py` (Part 3)

**Purpose:** UI control for player_known filter

**Implementation:**
```python
# Add checkbox to UI
# Pass to agent state
# Agent respects filter
```

**Tests:** Manual testing

**What to Test:**
- [ ] Checkbox toggles filter
- [ ] Filter affects search results
- [ ] Visual indication of filter state

**Success Criteria:**
```bash
# Store secret entity
# Toggle filter ON
# Search should exclude secret
# Toggle filter OFF
# Search should include secret
```

**Integration Points:** Depends on Phase 4.1 + Phase 3.4

---

### Phase 4.4: Wiki View Tab

**File:** `src/ui.py` (Part 4)

**Purpose:** Browse knowledge as wiki

**Implementation:**
```python
# Add second tab
# List all entities
# Click entity → show wiki page
# Search/filter entities
```

**Tests:** Manual testing

**What to Test:**
- [ ] Tab switches work
- [ ] Entity list displays
- [ ] Click entity shows wiki
- [ ] Wiki markdown renders
- [ ] Links between entities work
- [ ] Can filter by type

**Success Criteria:**
```bash
# Switch to Wiki tab
# See list of entities
# Click NPC
# See formatted wiki page
# Click relationship link
# Navigate to related entity
```

**Integration Points:** Depends on Phase 4.1 + Phase 2.4 (wiki tool)

---

### Phase 4 Complete: UI Integration Test

**Manual Test Suite:**

**Test 1: Basic Flow**
- [ ] Start Bob
- [ ] Open browser
- [ ] Send message
- [ ] Get response
- [ ] Response makes sense

**Test 2: Knowledge Storage**
- [ ] Tell agent about NPC
- [ ] Ask about that NPC
- [ ] Agent recalls correctly
- [ ] Information persists after restart

**Test 3: Image Processing**
- [ ] Upload character art
- [ ] Agent describes it
- [ ] Store as NPC with description
- [ ] Retrieve later with description

**Test 4: Player Filter**
- [ ] Store secret info
- [ ] Toggle filter
- [ ] Verify secrets hidden/shown

**Test 5: Wiki**
- [ ] Switch to wiki tab
- [ ] Browse entities
- [ ] Generate wiki page
- [ ] Follow links
- [ ] Search works

**Success Criteria:**
- All manual tests pass
- No crashes or errors
- Performance acceptable (<5 sec per response)
- UI intuitive

---

## Phase 5: Polish & Advanced Features

**Goal:** Improve UX and add enhancements

### Phase 5.1: Wiki Generation Improvements

**Enhancements:**
- Generate multi-page wiki (all entities)
- Export wiki as HTML
- Include images in wiki
- Category pages (all NPCs, all Locations)

**Tests:**
- Full wiki export test
- HTML validation

---

### Phase 5.2: Backup/Restore UI

**Enhancements:**
- Export button in UI
- Import from backup file
- Automatic backups

**Tests:**
- Export from UI
- Import from UI
- Verify data integrity

---

### Phase 5.3: Advanced Search

**Enhancements:**
- Search syntax (type:npc, known:yes)
- Search by date added
- Search by relationship

**Tests:**
- Advanced query parsing
- Complex filter combinations

---

### Phase 5.4: Voice Input (Optional)

**Enhancements:**
- Whisper integration
- Real-time transcription
- Voice commands

**Tests:**
- Audio processing
- Transcription accuracy

---

## Testing Commands Reference

### Run All Tests
```bash
source venv/bin/activate
pytest tests/ -v
```

### Run Specific Phase
```bash
pytest tests/test_storage.py -v        # Phase 1
pytest tests/test_tools.py -v          # Phase 2
pytest tests/test_agent.py -v          # Phase 3
pytest tests/test_ui.py -v             # Phase 4 (minimal)
```

### Run Integration Tests Only
```bash
pytest tests/ -v -k "integration"
```

### Run with Coverage
```bash
pytest tests/ --cov=src --cov-report=html
open htmlcov/index.html
```

### Run Single Test
```bash
pytest tests/test_storage.py::test_add_entity -v
```

---

## Success Criteria Summary

**Phase 1 Complete When:**
- ✓ All storage tests pass
- ✓ Can store/retrieve entities
- ✓ Relationships work
- ✓ Backup/restore works

**Phase 2 Complete When:**
- ✓ All tool tests pass
- ✓ Each tool works independently
- ✓ Tools integrate with storage

**Phase 3 Complete When:**
- ✓ All agent tests pass
- ✓ Agent routes correctly
- ✓ Conversation memory works
- ✓ Player filter works

**Phase 4 Complete When:**
- ✓ UI launches successfully
- ✓ Can have conversation
- ✓ Images work
- ✓ Wiki tab works
- ✓ All manual tests pass

**Bob 1.0 Launch Ready When:**
- ✓ All phases complete
- ✓ All automated tests pass
- ✓ All manual tests pass
- ✓ Performance acceptable
- ✓ No critical bugs

---

## Development Workflow

**For Each Component:**

1. **Write Test First**
   - Define expected behavior
   - Write failing test
   - Commit: `git commit -m "Add test for X"`

2. **Implement Minimal Code**
   - Write just enough to pass test
   - No premature optimization
   - Commit: `git commit -m "Implement X"`

3. **Verify Integration**
   - Run integration tests
   - Fix any issues
   - Commit: `git commit -m "Fix X integration"`

4. **Manual Verification**
   - Test in REPL or UI
   - Confirm user-facing behavior
   - Document any issues

5. **Move to Next Component**

---

## Component Integration Map

```
config.py (standalone)
    ↓
storage.py (uses config)
    ↓
tools.py (uses storage, config)
    ↓
agent.py (uses tools, config)
    ↓
ui.py (uses agent, config)
```

**Testing Dependencies:**
- Config: No dependencies
- Storage: Needs config
- Tools: Needs storage + Ollama running
- Agent: Needs tools + Ollama running
- UI: Needs agent + Ollama running

**Can Test Independently:**
- ✓ Config (no external dependencies)
- ✓ Storage (only needs filesystem)
- ✓ Tools (can mock LLM for some tests)
- ✗ Agent (needs real LLM)
- ✗ UI (needs full stack)

---

## Next Steps

**You are here:** Ready to start Phase 1

**To begin:**
1. Confirm installation complete (`./verify.sh` passes)
2. Confirm Ollama running (`ollama list` shows models)
3. Activate environment: `source venv/bin/activate`
4. Say "Let's start Phase 1.1" and we'll begin with config.py

**Estimated Timeline:**
- Phase 1: 2-3 hours (foundation is slowest)
- Phase 2: 1-2 hours (tools are straightforward)
- Phase 3: 1-2 hours (agent logic takes iteration)
- Phase 4: 1-2 hours (UI is mostly manual testing)
- **Total:** 5-9 hours of focused development

We'll work through each phase incrementally, testing as we go. Ready when you are!
