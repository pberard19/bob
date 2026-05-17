# Bob - Issue Backlog

Issues and ideas captured here for later. When something is noticed during development or play, add it here and come back to it.

---

## Format

```
### [SHORT TITLE]
**Area**: ui | storage | agent | tools | tests | infra
**Priority**: low | medium | high
**Notes**: Brief description of the issue or idea.
```

---

## Open Issues

### Updating existing records
**Area**: ui, tools
**Priority**: medium
**Notes**: No way to edit an entity after it's been created. Must delete and re-add. Need an update flow in both the UI form and as a tool the agent can call.

### Auto-linking related records
**Area**: agent, tools
**Priority**: medium
**Notes**: When storing a new entity that mentions existing entities by name, Bob could suggest or auto-create relationships. Could be a toggle — explicit only vs. AI-suggested.

### Speed up tests
**Area**: tests
**Priority**: medium
**Notes**: Test suite takes a while because Ollama embedding calls are real. Consider caching embeddings in test fixtures or using a test double for the embedding model.

### Full integration test (end-to-end)
**Area**: tests
**Priority**: high
**Notes**: No test covers the full path: UI input → agent → tools → storage → response. Add one integration test that exercises this entire stack.

### Generate / store images for entities
**Area**: storage, ui
**Priority**: low
**Notes**: NPC portraits, location maps, item art. Could be AI-generated (local diffusion) or user-uploaded. Storage already has an images/ directory.

### Deployment plan outline
**Area**: infra
**Priority**: low
**Notes**: Think through local Docker packaging, standalone executable, and eventually a cloud-hosted option for campaigns that want sharing. Relevant to Phase C planning.

### Learn and encode D&D rules
**Area**: agent
**Priority**: low
**Notes**: Bob currently knows nothing about D&D rules — only what you tell it. Could add a rules reference layer (SRD) that Bob can query for mechanics questions.

### Connect more tools
**Area**: tools
**Priority**: low
**Notes**: Potential additions: dice roller, encounter builder, initiative tracker, VTT sync (Foundry/Roll20). Keep modular.

### verify.sh model list is out of date
**Area**: infra
**Priority**: low
**Notes**: verify.sh checks for `qwen2.5:14b` and `llava:7b` but the project now uses `llama3.1:8b`. Needs updating.

---

## Completed / Resolved

_Move items here when closed, with a note on what was done._
