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

### #2 — Agent returns raw JSON instead of formatted responses (open — format TBD)
**Area**: agent
**Priority**: medium
**Notes**: Interim format implemented: bulleted list where each key is bolded on its own line followed by the value on the next line. Applied to `search_knowledge`, `query_structured` (get_by_id and list_by_type). Format expected to change. Tests in `test_tools_formatting.py`.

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

### #11 — verify.sh model list is out of date
**Area**: infra
**Priority**: low
**Notes**: verify.sh checks for `qwen2.5:14b` and `llava:7b` but the project now uses `llama3.1:8b`. Needs updating.

---

## Completed / Resolved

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
