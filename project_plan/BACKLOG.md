# Bob - Issue Backlog

Issues and ideas captured here for later. When something is noticed during development or play, add it here and come back to it.

Reference issues by number (e.g. "issue #3").

---

## Format

```
### #N — [SHORT TITLE]
**Area**: ui | storage | agent | tools | tests | infra
**Priority**: low | medium | high
**Notes**: Brief description of the issue or idea.
```

---

## Open Issues

### #1 — BUG: Entities stored via chat do not appear in Entity Browser
**Area**: agent, ui
**Priority**: high
**Notes**: When the agent calls `store_knowledge` via chat, the tool reports success but the entity does not appear in the Entity Browser. Example: "Create new NPC Blinksy the Toy Maker" triggered a `store_knowledge` call with correct parameters, but the Entity Browser still shows only pre-existing entities. Likely cause: the agent and the UI are using separate `KnowledgeBase` instances, so the agent writes to one and the UI reads from another. Fix should ensure a single shared KB instance across the agent and UI layers.

### #2 — Agent returns raw JSON instead of formatted responses
**Area**: agent
**Priority**: low
**Notes**: Largely resolved by synthesis step — `synthesize_response()` now converts retrieved data to natural prose for all read operations. The bulleted format in tools still exists for Entity Browser display and for when synthesis falls back to raw output. No further action needed unless the raw fallback becomes a problem.

### #7 — Generate / store images for entities (partial)
**Area**: storage, ui
**Priority**: low
**Notes**: Full image feature (upload UI, AI generation model selection) still pending. Data layer is ready: `image_path` column added to entities table, `set_image_path()` / `get_image_path()` helpers added to `KnowledgeBase`. UI and generation pipeline to be designed when Phase A (voice) is complete.

### #8 — Deployment plan outline
**Area**: infra
**Priority**: low
**Notes**: Think through local Docker packaging, standalone executable, and eventually a cloud-hosted option for campaigns that want sharing. Relevant to Phase C planning.

### #9 — Learn and encode D&D rules
**Area**: agent
**Priority**: low
**Notes**: Bob currently knows nothing about D&D rules — only what you tell it. Could add a rules reference layer (SRD) that Bob can query for mechanics questions.

### #10 — Connect more tools
**Area**: tools
**Priority**: low
**Notes**: Potential additions: dice roller, encounter builder, initiative tracker, VTT sync (Foundry/Roll20). Keep modular.

### #13 — LLM-generated voice responses with Bob's personality
**Area**: agent, ui
**Priority**: low
**Notes**: Currently `voice_friendly()` in `tts.py` is a regex stripper — it removes markdown and extracts content fields for TTS. A better long-term approach: after executing the intent and getting the result, make a second LLM call asking it to produce a natural 1–2 sentence spoken response in Bob's voice (snarky dungeon master's aide). This gives Bob character rather than just reading data aloud. Trade-off: adds ~1–2s latency to the voice pipeline, potentially pushing past the 5s target. Implementation options: (a) always use LLM voice pass when TTS is enabled, keeping regex as fallback on failure; (b) make it a separate toggle ("Bob personality mode"); (c) use a smaller/faster model for just this pass. Current `voice_friendly()` stays as the fast fallback regardless.

### #12 — Agent intent misclassification on ambiguous queries
**Area**: agent
**Priority**: low
**Notes**: Structurally improved by the write/read split — questions can no longer produce write actions (the classifier prompt explicitly prohibits it, and `execute_write` is only called for `write` actions). Monitor in use — may resurface with edge cases. The separate `execute_write` path also makes the symptom less severe since even a misclassified write now goes through KB-aware routing rather than blindly appending.

### #14 — Bulk data ingestion from file or document
**Area**: ui, agent
**Priority**: high
**Notes**: Patrick has an existing Google Doc of campaign world info to ingest. Currently the only way in is one message at a time via chat or the Entity Browser form. Need a way to paste or upload a block of text and have Bob extract entities from it. Options: (a) a dedicated "Import" tab where you paste markdown/text and the LLM extracts structured entities; (b) a CLI command `python cli.py import file.md`; (c) accepting a JSON/CSV with pre-structured entities. Option (a) is the most useful for the Google Doc use case. Future sessions will also generate information — transcription-based import is Phase C.

### #15 — Synthesis response length control for voice
**Area**: agent, ui
**Priority**: medium
**Notes**: The synthesis step has no length constraint. Long answers (e.g., listing many entities) produce TTS output that's hard to listen to. When voice is enabled, the synthesis prompt should be instructed to keep responses to 2-3 sentences maximum. This could be a parameter passed from the voice path vs text path — text gets longer responses, voice gets shorter ones.

### #16 — Voice filler sounds during processing
**Area**: ui
**Priority**: low
**Notes**: Patrick suggested pre-recorded filler sounds ("hmm", "let me check") to play while the LLM processes, reducing the perceived silence between speaking and getting a response. The processing time is ~3-4s, which feels like a long pause. Implement as a short audio clip that plays immediately after STT completes, before synthesis starts. Relevant when pushing toward the <5s voice pipeline goal.

### #17 — verify.sh should check for voice model files
**Area**: infra
**Priority**: low
**Notes**: `scripts/verify.sh` checks Python packages and Ollama models but doesn't verify that `data/voices/en_GB-northern_english_male-medium.onnx` and `.onnx.json` exist. Running the app without these files produces a confusing error. Add a check and a helpful message pointing to `./install.sh`.

### #18 — Conversation context not persisted across sessions
**Area**: ui, storage
**Priority**: low
**Notes**: Conversation history is held in Gradio's component state — lost on page refresh or server restart. For casual desktop use this is fine, but for a table-side device running all session it matters. Options: persist history in SQLite alongside entities, or store as a session file in `data/`. Relevant to Phase C planning.

---

## Completed / Resolved

### #11 — verify.sh model list is out of date
**Resolved**: Updated `scripts/verify.sh` to check for `llama3.1:8b` and `nomic-embed-text`. Removed checks for `qwen2.5:14b` and `llava:7b`.

### #1 — BUG: Entities stored via chat do not appear in Entity Browser
**Resolved**: The KB instance sharing was correct. Root cause was two things: (1) if the embedding call to Ollama fails, `store_knowledge` returned a generic error string that the agent could silently swallow; (2) no integration test existed for this path. Fixed by: making error returns from `store_knowledge` start with "FAILED:" so the agent is instructed to relay them; adding explicit "FAILED" handling to the system prompt; adding an integration test `test_store_via_chat_appears_in_entity_browser` in `test_ui_entity_management.py`.

### #3 — Updating existing records
**Resolved**: Added `update_entity()` to `KnowledgeBase` (updates both SQLite and ChromaDB, partial updates supported). Added `update_knowledge` tool and wired it into the agent. Added "Edit" sub-tab to Entity Browser with `update_entity_handler`. Tests in `test_storage_update.py` and `test_ui_entity_management.py`.

### #4 — Auto-linking related records
**Resolved**: Added `_autolink()` helper in `tools.py`. After `store_knowledge` stores an entity, it scans all existing entity names for whole-word matches in the new content and auto-creates "mentions" relationships. Reports linked entities in the tool response. Tests in `test_tools_autolink.py`.

### #5 — Speed up tests
**Resolved**: Added `fast_embedding` fixture in `conftest.py` (autouse). Replaces `_generate_embedding` with a word-hash stub for all non-slow tests — no Ollama needed for storage/tools/UI tests. Tests that require real LLM inference are marked `@pytest.mark.slow` and still use real Ollama. Updated `run_all_tests.sh` to run fast and slow suites separately.

### #6 — Full integration test (end-to-end)
**Resolved**: Added `tests/test_integration_full.py` with four `@pytest.mark.slow` tests covering: store via chat → visible in browser; store then retrieve via chat; response is not raw JSON; update via chat.
