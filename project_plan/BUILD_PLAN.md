# Bob - Build Plan

## Completed Foundation

The core knowledge system is built and tested:
- Storage layer: SQLite + ChromaDB, dual-write, semantic search, relationships, backup/restore
- Tools layer: store, search, query, wiki generation — all with Pydantic schemas
- Agent layer: LangGraph ReAct agent with llama3.1:8b
- UI layer: Gradio web interface (chat, entity browser, wiki, about)
- CLI: Interactive command-line interface
- Tests: ~4,300 lines across 15 test files

---

## Phase A: Voice I/O ✅ Complete

**What was built**:
- **`src/stt.py`** — `faster-whisper` (tiny model by default, configurable via `BOB_STT_MODEL`). Handles stereo→mono, 48kHz→16kHz resampling, lazy model load.
- **`src/tts.py`** — `piper-tts` with `en_GB-northern_english_male-medium`. Model downloaded at install time. Returns `int16` numpy array.
- **`voice_friendly()`** in `tts.py` — converts bulleted entity responses to spoken prose before synthesis (up to 2 results spoken, remainder counted).
- **UI** — push-to-talk mic button + 🔊 voice toggle in the Chat tab. Text input still works in parallel.
- **Smoke test** — `python scripts/test_tts.py` synthesizes "Hello, the tests pass" and plays via `afplay`.

**Key decisions**:
- Push-to-talk for simplicity during development; wake word ("Hey Bob") deferred to Phase C.
- `piper-tts` chosen over Coqui/pyttsx3 — faster, better quality, `en_GB-northern_english_male-medium` voice gives Bob character.
- Voice model downloaded at install time (`install.sh`) not lazily at first use.
- `synthesize()` always returns `int16`. Gradio 4.x silently truncates float32 to silence — conversion to float32 is done only at the Gradio boundary, not inside `synthesize()`.
- `voice_friendly()` currently uses regex (fast). LLM-based voice summarisation with personality is backlog item #13.

---

## Phase B: DM Mode

**Goal**: Clear separation between what players see and DM secrets. One Bob, two views.

**Scope**:
- UI mode toggle: Player View vs. DM View
- In Player View: `player_known=False` entities are hidden from all search and display
- In DM View: all entities visible, secrets clearly flagged
- Store and retrieve with explicit mode context
- DM View gets a separate chat context (agent knows it's talking to the DM, can reveal secrets)

**Design constraints**:
- `player_known` field already exists in storage — this is UI and agent enforcement
- Modes should be switchable without restarting
- No separate databases — one KB, access controlled by query filters

**Test approach**:
- Integration tests: store secret entity, verify it's hidden in player search, visible in DM search
- Agent tests: verify agent respects mode when answering questions
- UI tests: mode toggle changes search results

**Success criteria**:
- Players can use Bob at the table without accidentally seeing DM secrets
- DM can switch to DM mode to add lore or check secrets
- Secrets are clearly marked in DM view

---

## Phase C: Table-Side Form Factor

**Goal**: Bob runs on dedicated hardware (Raspberry Pi or similar inside a 3D-printed skull) and is always present at the table.

**Scope**:
- Always-listening mode with wake word or push-to-talk button
- Lightweight interface suitable for embedded deployment (replace Gradio with FastAPI + minimal frontend, or just CLI + voice)
- Hardware integration: physical button, speaker, microphone
- Deployment packaging: single command to install and run on target hardware
- Player and DM modes accessible without a laptop

**Design constraints**:
- Storage and agent layers must run on ARM (Raspberry Pi 5 or similar)
- Models must fit within hardware memory budget — may need smaller models
- Modularity from earlier phases makes this possible: swap UI layer, keep everything below

**Test approach**:
- Deployment test on target hardware
- Latency benchmarks (question → spoken response)
- Always-listening reliability test (extended session)

**Success criteria**:
- Bob runs headlessly on dedicated hardware
- Players can ask questions by pressing a button and speaking
- DM has a simple way to switch to DM mode (second button or voice command)
- Survives a full 4-hour session without restart

---

## Working Principles

1. **Test-driven** — write integration tests before implementing features; unit tests for new modules
2. **Integration tests over unit tests** — prefer tests that exercise real behavior across layers
3. **Issue backlog** — small bugs and ideas go in `BACKLOG.md`, not into active work
4. **Modularity** — keep layers independent; the UI layer will be replaced in Phase C without touching storage or agent
5. **Local-first** — no cloud services; everything runs on the user's hardware
