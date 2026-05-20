"""
Agent module for Bob - D&D Knowledge Agent

Architecture: two distinct paths with a single LLM for all calls.

READ path  (search / list / wiki):
  classify_intent → execute_intent → synthesize_response → natural prose

WRITE path (write — unified store + update):
  classify_intent → execute_write → KB-aware routing → brief confirmation
  The LLM extracts fields; the code decides store vs append vs clarify based
  on what actually exists in the KB.

CLARIFY:
  classify_intent returns clarify → question returned, nothing executes.
"""

import json
import re
import logging
from typing import Optional

log = logging.getLogger("bob")

try:
    from src import config
    from src.storage import KnowledgeBase
    from src.tools import (
        store_knowledge, search_knowledge, query_structured,
        generate_wiki, set_kb, _resolve_entity, _format_entity_bullets,
    )
except ImportError:
    import config
    from storage import KnowledgeBase
    from tools import (
        store_knowledge, search_knowledge, query_structured,
        generate_wiki, set_kb, _resolve_entity, _format_entity_bullets,
    )


# ---------------------------------------------------------------------------
# Intent classification prompt
# ---------------------------------------------------------------------------

INTENT_PROMPT = """You are a D&D knowledge assistant. Given a user message, output ONLY a valid JSON array of action objects. No explanation, no markdown, just the array.

A single message can contain multiple actions. Identify ALL implied actions.

Action types:

{"action": "search", "query": "...", "entity_type": null}
  → User is asking ABOUT something (who is, what is, tell me about, find, describe)
  → entity_type: "npc" | "location" | "event" | "item" | "lore" | null

{"action": "list", "entity_type": null}
  → User wants to see all entities, or all of one type

{"action": "write", "entity_type": "npc", "name": "...", "content": "...", "player_known": true}
  → User is recording NEW information OR adding facts to something that exists
  → The system will check the knowledge base and decide whether to store or append
  → entity_type: npc | location | event | item | lore
  → player_known: false only if user says "secret", "DM only", "players don't know"
  → content: everything the user said about this entity, written as a statement

{"action": "wiki", "name": "..."}
  → User wants a wiki-style summary page for an entity

{"action": "clarify", "question": "...your question for the user..."}
  → Use when intent is genuinely ambiguous or name is unclear
  → If ANY action is unclear, return ONLY: [{"action": "clarify", "question": "..."}]

Examples:

"Store Thrilliam the Bard - he's a one-eyed bard who speaks Common and Elvish"
→ [{"action": "write", "entity_type": "npc", "name": "Thrilliam the Bard", "content": "Thrilliam the Bard is a one-eyed bard who speaks Common and Elvish.", "player_known": true}]

"Thrilliam lives in a village called Werkington"
→ [
    {"action": "write", "entity_type": "location", "name": "Werkington", "content": "Werkington is a village.", "player_known": true},
    {"action": "write", "entity_type": "npc", "name": "Thrilliam", "content": "Thrilliam lives in Werkington.", "player_known": true}
  ]

"Tell me about Thrilliam"
→ [{"action": "search", "query": "Thrilliam"}]

"List all NPCs"
→ [{"action": "list", "entity_type": "npc"}]

"What is Blake's job?" (asking a question, NOT recording information)
→ [{"action": "search", "query": "Blake job"}]

Rules:
- NEVER emit "write" in response to a question — questions are always "search"
- Include ALL implied actions from a single message
- When writing about multiple entities mentioned together, emit a write for each
- Respond with ONLY the JSON array"""


# ---------------------------------------------------------------------------
# JSON parsing
# ---------------------------------------------------------------------------

def _parse_intent(raw: str) -> Optional[list]:
    """Parse LLM output into a list of intent dicts. Always returns a list or None."""
    text = raw.strip()
    text = re.sub(r'\bTrue\b', 'true', text)
    text = re.sub(r'\bFalse\b', 'false', text)
    text = re.sub(r'\bNone\b', 'null', text)

    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return parsed
        if isinstance(parsed, dict):
            return [parsed]
    except json.JSONDecodeError:
        pass

    for pattern in (r'\[.*\]', r'\{.*\}'):
        match = re.search(pattern, text, re.DOTALL)
        if match:
            try:
                parsed = json.loads(match.group(0))
                if isinstance(parsed, list):
                    return parsed
                if isinstance(parsed, dict):
                    return [parsed]
            except json.JSONDecodeError:
                pass

    try:
        import ast
        parsed = ast.literal_eval(raw.strip())
        if isinstance(parsed, list):
            return parsed
        if isinstance(parsed, dict):
            return [parsed]
    except (ValueError, SyntaxError):
        pass

    return None


# ---------------------------------------------------------------------------
# Intent classification
# ---------------------------------------------------------------------------

def classify_intent(message: str, history: list = None) -> list:
    """Classify user message into a list of action dicts."""
    from langchain_ollama import ChatOllama
    from langchain_core.messages import SystemMessage, HumanMessage, AIMessage as AI

    llm = ChatOllama(
        model=config.MAIN_MODEL,
        base_url=config.OLLAMA_BASE_URL,
        temperature=0,
    )

    messages = [SystemMessage(content=INTENT_PROMPT)]
    if history:
        for user_msg, bot_msg in history[-3:]:
            messages.append(HumanMessage(content=str(user_msg)))
            messages.append(AI(content=str(bot_msg)))
    messages.append(HumanMessage(content=message))

    response = llm.invoke(messages)
    raw = response.content if hasattr(response, "content") else str(response)
    log.debug("Intent raw: %s", raw[:300].replace('\n', ' '))

    intents = _parse_intent(raw)
    if not intents or not all(isinstance(i, dict) and "action" in i for i in intents):
        log.warning("Could not parse intents from: %s", raw[:200])
        return [{"action": "clarify", "question": "I didn't understand that. Could you rephrase?"}]

    log.info("Classified %d action(s): %s", len(intents), [i["action"] for i in intents])
    return intents


# ---------------------------------------------------------------------------
# Read path — execute + synthesize
# ---------------------------------------------------------------------------

def execute_read(intent: dict, kb: KnowledgeBase) -> str:
    """Execute a read intent and return raw data for synthesis."""
    action = intent.get("action")

    if action == "search":
        query = intent.get("query", "")
        entity_type = intent.get("entity_type")
        params = {"query": query}
        if entity_type:
            params["entity_types"] = [entity_type]
        return search_knowledge.invoke(params)

    elif action == "list":
        entity_type = intent.get("entity_type")
        if entity_type:
            return query_structured.invoke({
                "query_type": "list_by_type",
                "entity_type": entity_type,
            })
        all_entities = kb.list_all()
        if not all_entities:
            return "No entities in the knowledge base yet."
        blocks = [_format_entity_bullets(e) for e in all_entities]
        return f"All entities ({len(all_entities)}):\n\n" + "\n---\n".join(blocks)

    elif action == "wiki":
        name = intent.get("name", "").strip()
        if not name:
            return "Please specify which entity you'd like a wiki page for."
        entity, clarification = _resolve_entity(kb, name)
        if clarification:
            return clarification
        return generate_wiki.invoke({"entity_id": entity["id"]})

    return ""


def synthesize_response(user_message: str, raw_data: str, history: list = None) -> str:
    """
    Convert raw retrieved data into a natural conversational response.
    Called only for read operations — not for write confirmations.
    Falls back to raw_data if synthesis fails.
    """
    from langchain_ollama import ChatOllama
    from langchain_core.messages import SystemMessage, HumanMessage, AIMessage as AI

    system = """You are Bob, a helpful D&D knowledge assistant.
Given the user's question and data retrieved from the campaign knowledge base, write a natural, conversational response.

Rules:
- Write in prose, not bullet points or field labels
- Be concise: 1-3 sentences for simple queries, a short paragraph for complex ones
- Do not mention entity IDs, field names, or technical terms
- If no relevant data was found, say so clearly
- If data contains secrets (player_known: No), note it is DM-only information
- You may connect information across multiple results naturally
- Match the tone of the question — casual questions get casual answers"""

    prompt = (
        f'User asked: "{user_message}"\n\n'
        f"Retrieved from knowledge base:\n{raw_data}\n\n"
        f"Write a natural response:"
    )

    llm = ChatOllama(
        model=config.MAIN_MODEL,
        base_url=config.OLLAMA_BASE_URL,
        temperature=0.3,
    )

    messages = [SystemMessage(content=system)]
    if history:
        for user_msg, bot_msg in history[-2:]:
            messages.append(HumanMessage(content=str(user_msg)))
            messages.append(AI(content=str(bot_msg)))
    messages.append(HumanMessage(content=prompt))

    try:
        response = llm.invoke(messages)
        text = response.content.strip() if hasattr(response, "content") else str(response).strip()
        log.info("Synthesized response: %s", text[:100].replace('\n', ' '))
        return text
    except Exception as e:
        log.error("Response synthesis failed: %s", e)
        return raw_data  # fallback to raw data


# ---------------------------------------------------------------------------
# Write path — KB-aware routing
# ---------------------------------------------------------------------------

def execute_write(intent: dict, kb: KnowledgeBase) -> str:
    """
    Handle a write intent. The LLM extracted fields; we decide the operation.

    Resolution order:
      exact name match (1)   → append to existing entity
      exact name match (2+)  → ask which one
      partial name match (1) → append to existing entity
      partial name match (2+)→ ask which one
      no match               → store as new entity
    """
    name = intent.get("name", "").strip()
    entity_type = intent.get("entity_type", "npc")
    content = intent.get("content", "").strip()
    player_known = intent.get("player_known", True)

    if not name:
        return "Please specify the name of the entity to record."
    if not content:
        return "Please specify what information to record."

    if entity_type not in config.ENTITY_TYPES:
        entity_type = "npc"  # safe default

    all_entities = kb.list_all()

    def _fmt(matches):
        return "\n".join(
            f"  - {e['name']} [{e['type']}]  ID: {e['id']}" for e in matches[:5]
        )

    # Exact name match (case-insensitive)
    exact = [e for e in all_entities if e["name"].lower() == name.lower()]
    if len(exact) == 1:
        entity = exact[0]
        combined = entity["content"].rstrip() + "\n" + content
        kb.update_entity(entity["id"], content=combined)
        return f"Added to '{entity['name']}' ({entity['type']})."
    if len(exact) > 1:
        return (
            f"Multiple entities named '{name}':\n{_fmt(exact)}\n"
            f"Please specify the entity ID to update."
        )

    # Partial name match
    partial = [e for e in all_entities if name.lower() in e["name"].lower()]
    if len(partial) == 1:
        entity = partial[0]
        combined = entity["content"].rstrip() + "\n" + content
        kb.update_entity(entity["id"], content=combined)
        return f"Added to '{entity['name']}' ({entity['type']})."
    if len(partial) > 1:
        return (
            f"Found {len(partial)} entities matching '{name}':\n{_fmt(partial)}\n"
            f"Which one did you mean? Reply with the entity ID."
        )

    # No match — store as new entity
    return store_knowledge.invoke({
        "content": content,
        "entity_type": entity_type,
        "name": name,
        "player_known": player_known,
    })


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Bulk import
# ---------------------------------------------------------------------------

BULK_IMPORT_PROMPT = """You are a D&D knowledge extractor. Given a block of campaign text, identify and extract every named entity.

Output ONLY a valid JSON array. Each element must have exactly these keys:
- "entity_type": one of "npc", "location", "event", "item", "lore"
- "name": the entity's short identifying name
- "content": a complete description drawn from the text
- "player_known": true  (false only if the text explicitly labels it a secret or DM-only)

Entity type guide:
- npc: named characters, people, or creatures
- location: named places (villages, inns, forests, rooms, regions)
- event: notable occurrences, battles, or historical happenings
- item: named objects, weapons, potions, or artifacts
- lore: legends, myths, history, or world-building facts not captured above

Rules:
- Extract EVERY named entity, including minor ones
- Output ONLY the JSON array — no explanation, no markdown fences"""


def bulk_import(text: str, kb: KnowledgeBase) -> str:
    """
    Extract entities from a block of text and store them in the knowledge base.

    Sends the text to the LLM with an extraction prompt, parses the returned
    JSON array of entity dicts, then calls store_knowledge for each one.
    Duplicate entities (same name + type) are skipped by store_knowledge's
    existing duplicate check. Returns a human-readable import summary.
    """
    from langchain_ollama import ChatOllama
    from langchain_core.messages import HumanMessage

    set_kb(kb)

    llm = ChatOllama(
        model=config.MAIN_MODEL,
        base_url=config.OLLAMA_BASE_URL,
        temperature=0,
    )

    prompt = f"{BULK_IMPORT_PROMPT}\n\nText:\n{text.strip()}"
    response = llm.invoke([HumanMessage(content=prompt)])
    raw = response.content if hasattr(response, "content") else str(response)
    log.debug("Bulk import LLM output: %s", raw[:500].replace("\n", " "))

    entities = _parse_intent(raw)
    if not entities or not isinstance(entities, list):
        log.warning("Bulk import: could not parse entity list")
        return "Could not extract entities from the provided text."

    valid = [
        e for e in entities
        if isinstance(e, dict)
        and e.get("name")
        and e.get("entity_type")
        and e.get("content")
    ]

    stored, skipped = [], []
    for e in valid:
        result = store_knowledge.invoke({
            "content": e["content"],
            "entity_type": e.get("entity_type", "lore"),
            "name": e["name"],
            "player_known": e.get("player_known", True),
        })
        label = f"{e['name']} ({e.get('entity_type', '?')})"
        if result.startswith("FAILED") or result.startswith("Error") or "already exists" in result:
            skipped.append(e["name"])
        else:
            stored.append(label)

    parts = []
    if stored:
        parts.append(f"Imported {len(stored)} entit{'y' if len(stored) == 1 else 'ies'}: {', '.join(stored)}.")
    if skipped:
        parts.append(f"Skipped {len(skipped)} (already exist or failed): {', '.join(skipped)}.")
    return " ".join(parts) if parts else "No entities were imported."


def run_agent(message: str, history: list, kb: KnowledgeBase) -> str:
    """
    Classify the user's message then execute via the appropriate path.

    Read operations  → execute + synthesize into natural prose
    Write operations → KB-aware routing + brief confirmation
    Clarify          → return question, nothing executes
    """
    set_kb(kb)
    intents = classify_intent(message, history)

    # Clarify gates the whole sequence
    for intent in intents:
        if intent.get("action") == "clarify":
            return intent.get("question", "Could you clarify what you'd like to do?")

    read_results = []
    write_results = []

    for intent in intents:
        action = intent.get("action")
        if action in ("search", "list", "wiki"):
            result = execute_read(intent, kb)
            if result:
                read_results.append(result)
        elif action == "write":
            result = execute_write(intent, kb)
            write_results.append(result)

    # Write-only: return brief confirmations — no synthesis needed
    if write_results and not read_results:
        return "\n".join(write_results)

    # Read results: synthesize into natural prose
    if read_results:
        raw = "\n\n".join(read_results)
        # Prepend any write confirmations that happened alongside the read
        if write_results:
            raw = "\n".join(write_results) + "\n\n" + raw
        return synthesize_response(message, raw, history)

    return "Done."
