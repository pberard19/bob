# Bob Quick Reference

## Installation

```bash
# 1. Clone/download project
cd ~/bob

# 2. Install dependencies
./install.sh

# 3. Verify installation
./verify.sh
```

## Running Bob

### Interactive CLI
```bash
python cli.py
```

### Python API
```python
from src.storage import KnowledgeBase
from src.tools import store_knowledge, search_knowledge, set_kb

kb = KnowledgeBase()
set_kb(kb)

# Use tools
store_knowledge.invoke({...})
search_knowledge.invoke({...})
```

## CLI Commands

| Command | Description | Example |
|---------|-------------|---------|
| `store <type> <n>: <desc>` | Store entity | `store npc Grendel: A bartender` |
| `search <query>` | Semantic search | `search bartender` |
| `get <entity_id>` | Get by ID | `get npc_abc123...` |
| `list <type>` | List all of type | `list npc` |
| `wiki <entity_id>` | Generate wiki | `wiki npc_abc123...` |
| `chat <message>` | Chat with Bob | `chat What can you help with?` |
| `help` | Show help | `help` |
| `exit` / `quit` | Exit | `exit` |

## Entity Types

- `npc` - Non-player characters
- `location` - Places, buildings, regions
- `event` - Occurrences, quests, encounters
- `item` - Objects, equipment, artifacts
- `lore` - History, legends, knowledge

## Testing

```bash
# Run all tests (100+)
./run_all_tests.sh

# Run specific phase
./test_phase_1_4.sh

# Run specific file
pytest tests/test_storage_read.py -v
```

## File Locations

```
~/bob/
├── cli.py                 # Interactive CLI
├── requirements.txt       # Dependencies
├── install.sh            # Installation script
├── verify.sh             # Verification script
├── run_all_tests.sh      # Master test runner
│
├── src/
│   ├── config.py         # Configuration
│   ├── storage.py        # Storage layer
│   ├── tools.py          # LangChain tools
│   └── agent.py          # AI agent
│
├── tests/                # Test files
└── data/                 # Created on first run
    ├── chroma/           # Vector database
    ├── campaign.db       # SQLite database
    └── backups/          # Backup files
```

## Common Tasks

### Store an NPC
```bash
bob> store npc Grendel Ironfoot: A gruff bartender who runs The Rusty Nail tavern in Silverwood
```

### Store a Location
```bash
bob> store location The Rusty Nail: A cozy tavern in the town square with 20 rooms and a secret basement
```

### Search
```bash
bob> search bartender
bob> search tavern in silverwood
bob> search who runs the rusty nail
```

### List All NPCs
```bash
bob> list npc
```

### Generate Wiki
```bash
bob> get npc_abc123...  # Get entity ID first
bob> wiki npc_abc123... # Generate wiki page
```

### Chat Mode
```bash
bob> chat Tell me about the entities I've stored
bob> chat What locations are in my campaign?
bob> chat How many NPCs do I have?
```

### Backup Campaign
```python
from src.storage import KnowledgeBase

kb = KnowledgeBase()
kb.export_to_file('backups/my_campaign.json')
kb.close()
```

### Restore Campaign
```python
from src.storage import KnowledgeBase

kb = KnowledgeBase()
kb.import_from_file('backups/my_campaign.json')
kb.close()
```

## Configuration

Edit `src/config.py` to change:
- Models (MAIN_MODEL, EMBEDDING_MODEL)
- Data directory (DATA_DIR)
- Search limits (DEFAULT_SEARCH_LIMIT)
- API settings (OLLAMA_BASE_URL)

## Troubleshooting

### Ollama Not Running
```bash
brew services start ollama
# OR
ollama serve &
```

### Model Not Found
```bash
ollama pull qwen2.5:14b
ollama pull nomic-embed-text
```

### Tests Failing
```bash
# Check prerequisites
./verify.sh

# Run specific test to see error
pytest tests/test_storage_read.py -v

# Check Ollama is responding
curl http://localhost:11434/api/tags
```

### Port Conflict
```bash
# Check what's using port 11434
lsof -i :11434

# Use different port (edit config.py)
OLLAMA_BASE_URL = "http://localhost:XXXX"
```

### ChromaDB Telemetry Warnings
These are harmless. ChromaDB tries to send telemetry but we have it disabled. Safe to ignore:
```
ERROR chromadb.telemetry.product.posthog:posthog.py:61 Failed to send telemetry event
```

## Performance Tips

### Speed Up Embeddings
```python
# Batch similar entities together
# Embeddings are generated per entity (~100-200ms each)
```

### Improve Search Accuracy
```python
# Use more specific queries
search_knowledge.invoke({
    "query": "tavern owner silverwood",  # Better
    # vs
    "query": "person"  # Too vague
})
```

### Limit Search Results
```python
search_knowledge.invoke({
    "query": "npc",
    "limit": 3  # Faster than default 5
})
```

## Features

✅ Semantic search (finds related concepts)
✅ 100% local (zero cloud costs)
✅ Relationship graphs (entity connections)
✅ Player knowledge filtering (secrets)
✅ Metadata storage (HP, AC, custom fields)
✅ Wiki generation (markdown format)
✅ Backup/restore (JSON export)
✅ Conversational AI assistant
✅ 100+ tests (fully validated)

## Resources

- **[README.md](README.md)** - Project overview
- **[ARCHITECTURE.md](ARCHITECTURE.md)** - System architecture
- **[BUILD_PLAN.md](BUILD_PLAN.md)** - Development plan
- **[PROGRESS.md](PROGRESS.md)** - Build progress
- **[PROJECT_COMPLETE.md](PROJECT_COMPLETE.md)** - Completion summary

## Support

For issues or questions:
1. Check [ARCHITECTURE.md](ARCHITECTURE.md) for how things work
2. Run `./verify.sh` to check setup
3. Run `./run_all_tests.sh` to validate installation
4. Check Ollama is running: `ollama list`

## License

[Your license here]

---

**Happy adventuring!** 🐉⚔️🎲
