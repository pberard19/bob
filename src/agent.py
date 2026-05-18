"""
Agent module for Bob - D&D Knowledge Agent

Intent classification approach: the LLM's only job is to read the user's
message and output a JSON array of action objects. We execute each in sequence.

A single message can produce multiple actions — e.g. "Thrilliam lives in
Werkington" stores the location AND updates Thrilliam's record.

If any action is "clarify", the entire sequence pauses and the question is
returned to the user before anything is executed.

Six actions: search, list, store, update (append only), wiki, clarify.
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

A single message can contain multiple actions. Identify ALL implied actions and include each as a separate object in the array.

Action types:

{"action": "search", "query": "...", "entity_type": null}
  → User is asking ABOUT something (who is, what is, tell me about, find, describe)
  → entity_type: "npc" | "location" | "event" | "item" | "lore" | null

{"action": "list", "entity_type": null}
  → User wants to see all entities, or all of one type

{"action": "store", "entity_type": "npc", "name": "...", "content": "...", "player_known": true}
  → NEW information that does not exist yet
  → entity_type must be one of: npc, location, event, item, lore
  → player_known: false only if user says "secret", "DM only", "players don't know"

{"action": "update", "name": "...", "content": "...new facts only..."}
  → ADDING facts to something that already exists
  → content: only the new information (it will be appended)
  → Never use this to replace the whole description

{"action": "wiki", "name": "..."}
  → User wants a wiki-style summary page

{"action": "clarify", "question": "...your question for the user..."}
  → Use when intent is ambiguous, name is unclear, or you need more info
  → If ANY action is unclear, include a clarify and NOTHING else

Examples:

"Thrilliam lives in a village called Werkington"
→ [
    {"action": "store", "entity_type": "location", "name": "Werkington", "content": "Werkington is a village.", "player_known": true},
    {"action": "update", "name": "Thrilliam", "content": "Thrilliam lives in a village called Werkington."}
  ]

"Tell me about Thrilliam"
→ [{"action": "search", "query": "Thrilliam"}]

"Store this NPC: Aldric is a blacksmith"
→ [{"action": "store", "entity_type": "npc", "name": "Aldric", "content": "Aldric is a blacksmith.", "player_known": true}]

Rules:
- Include ALL implied actions, not just the most obvious one
- If a message mentions an existing entity and new information about it, add an update
- If a message introduces a new place/person/thing AND connects it to an existing entity, store the new one AND update the existing one
- If anything is unclear, output only: [{"action": "clarify", "question": "..."}]
- Respond with ONLY the JSON array"""


# ---------------------------------------------------------------------------
# JSON parsing (handles Python literals from the model)
# ---------------------------------------------------------------------------

def _parse_intent(raw: str) -> Optional[list]:
    """
    Parse the LLM's output into a list of intent dicts.
    Always returns a list, or None on unrecoverable parse failure.
    Handles both array output (new) and single-object output (fallback).
    """
    text = raw.strip()

    # Normalise Python literals → JSON
    text = re.sub(r'\bTrue\b', 'true', text)
    text = re.sub(r'\bFalse\b', 'false', text)
    text = re.sub(r'\bNone\b', 'null', text)

    # Try parsing the whole response first (array or object)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return parsed
        if isinstance(parsed, dict):
            return [parsed]
    except json.JSONDecodeError:
        pass

    # Extract array from prose/markdown: [...]
    array_match = re.search(r'\[.*\]', text, re.DOTALL)
    if array_match:
        try:
            parsed = json.loads(array_match.group(0))
            if isinstance(parsed, list):
                return parsed
        except json.JSONDecodeError:
            pass

    # Extract single object from prose/markdown: {...}
    obj_match = re.search(r'\{.*\}', text, re.DOTALL)
    if obj_match:
        try:
            parsed = json.loads(obj_match.group(0))
            if isinstance(parsed, dict):
                return [parsed]
        except json.JSONDecodeError:
            pass

    # Last resort: ast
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
    """
    Ask the LLM to classify the user's message into a list of action dicts.
    Falls back to a single clarify action if parsing fails.
    """
    from langchain_ollama import ChatOllama
    from langchain_core.messages import SystemMessage, HumanMessage, AIMessage as AI

    llm = ChatOllama(
        model=config.MAIN_MODEL,
        base_url=config.OLLAMA_BASE_URL,
        temperature=0,
    )

    messages = [SystemMessage(content=INTENT_PROMPT)]

    # Include recent history so pronouns ("him", "her", "it") can be resolved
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
        return [{"action": "clarify", "question": "I didn't understand that. Could you rephrase what you'd like to do?"}]

    log.info("Classified %d action(s): %s", len(intents), [i["action"] for i in intents])
    return intents


# ---------------------------------------------------------------------------
# Intent execution
# ---------------------------------------------------------------------------

def execute_intent(intent: dict, kb: KnowledgeBase) -> str:
    """Execute a classified intent. Returns a response string for the user."""
    action = intent.get("action", "clarify")

    # ---- search ------------------------------------------------------------
    if action == "search":
        query = intent.get("query", "")
        entity_type = intent.get("entity_type")
        params = {"query": query}
        if entity_type:
            params["entity_types"] = [entity_type]
        return search_knowledge.invoke(params)

    # ---- list --------------------------------------------------------------
    elif action == "list":
        entity_type = intent.get("entity_type")
        if entity_type:
            return query_structured.invoke({
                "query_type": "list_by_type",
                "entity_type": entity_type,
            })
        # No type specified — list everything
        all_entities = kb.list_all()
        if not all_entities:
            return "No entities in the knowledge base yet."
        blocks = [_format_entity_bullets(e) for e in all_entities]
        return f"All entities ({len(all_entities)}):\n\n" + "\n---\n".join(blocks)

    # ---- store -------------------------------------------------------------
    elif action == "store":
        return store_knowledge.invoke({
            "content": intent.get("content", ""),
            "entity_type": intent.get("entity_type", "npc"),
            "name": intent.get("name", ""),
            "player_known": intent.get("player_known", True),
        })

    # ---- update (always append) -------------------------------------------
    elif action == "update":
        name = intent.get("name", "").strip()
        new_info = intent.get("content", "").strip()

        if not name:
            return "Please specify which entity to update."
        if not new_info:
            return "Please specify what information to add."

        entity, clarification = _resolve_entity(kb, name)
        if clarification:
            return clarification  # multiple matches or not found — ask user

        combined = entity["content"].rstrip() + "\n" + new_info
        kb.update_entity(entity["id"], content=combined)
        return f"Updated '{entity['name']}' — appended new information."

    # ---- wiki --------------------------------------------------------------
    elif action == "wiki":
        name = intent.get("name", "").strip()
        if not name:
            return "Please specify which entity you'd like a wiki page for."
        entity, clarification = _resolve_entity(kb, name)
        if clarification:
            return clarification
        return generate_wiki.invoke({"entity_id": entity["id"]})

    # ---- clarify -----------------------------------------------------------
    elif action == "clarify":
        return intent.get("question", "Could you clarify what you'd like to do?")

    else:
        return (
            f"I'm not sure how to handle that (action='{action}'). "
            "Try rephrasing what you'd like to do."
        )


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def run_agent(message: str, history: list, kb: KnowledgeBase) -> str:
    """
    Classify the user's message into one or more actions, then execute them.

    If any action is 'clarify', stop immediately and return the question
    before executing anything else.
    """
    set_kb(kb)
    intents = classify_intent(message, history)

    # Clarify gates the whole sequence — ask first, act later
    for intent in intents:
        if intent.get("action") == "clarify":
            return intent.get("question", "Could you clarify what you'd like to do?")

    # Execute all actions and collect results
    results = []
    for intent in intents:
        result = execute_intent(intent, kb)
        results.append(result)

    return "\n\n".join(results)
