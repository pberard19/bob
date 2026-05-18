"""
Agent module for Bob - D&D Knowledge Agent

Intent classification approach: the LLM's only job is to read the user's
message and output a JSON action object. We then execute it deterministically.

This avoids relying on structured tool-calling, which is unreliable with local
models like llama3.1:8b. The LLM classifies; we execute.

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

INTENT_PROMPT = """You are a D&D knowledge assistant. Given a user message, output ONLY a valid JSON object describing what action to take. No explanation, no markdown, just the JSON.

Actions:

{"action": "search", "query": "...", "entity_type": null}
  → User is asking ABOUT something (who is, what is, tell me about, find, describe)
  → entity_type: "npc" | "location" | "event" | "item" | "lore" | null

{"action": "list", "entity_type": null}
  → User wants to see all entities, or all of one type

{"action": "store", "entity_type": "npc", "name": "...", "content": "...", "player_known": true}
  → User is recording NEW information that does not exist yet
  → entity_type must be one of: npc, location, event, item, lore
  → player_known: false only if user says "secret", "DM only", "players don't know"

{"action": "update", "name": "...", "content": "...new facts only..."}
  → User is ADDING facts to something that already exists
  → content: only the new information (it will be appended to the existing entry)
  → Never use this to replace the whole description

{"action": "wiki", "name": "..."}
  → User wants a wiki-style summary page

{"action": "clarify", "question": "...your question for the user..."}
  → Use this when:
    - You cannot tell if the entity is new or existing
    - The entity name is ambiguous or incomplete
    - The intent could be interpreted multiple ways
    - You need more information before acting safely
  → Always clarify rather than guess when in doubt

Rules:
- Lean toward "clarify" rather than guessing between store and update
- Respond with ONLY the JSON object"""


# ---------------------------------------------------------------------------
# JSON parsing (handles Python literals from the model)
# ---------------------------------------------------------------------------

def _parse_intent(raw: str) -> Optional[dict]:
    """Parse the LLM's output into an intent dict, tolerating model quirks."""
    text = raw.strip()

    # Extract JSON if the model wrapped it in prose or markdown
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        text = match.group(0)

    # Normalise Python literals → JSON
    text = re.sub(r'\bTrue\b', 'true', text)
    text = re.sub(r'\bFalse\b', 'false', text)
    text = re.sub(r'\bNone\b', 'null', text)

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Fallback: ast handles any remaining Python syntax
    try:
        import ast
        return ast.literal_eval(raw.strip())
    except (ValueError, SyntaxError):
        return None


# ---------------------------------------------------------------------------
# Intent classification
# ---------------------------------------------------------------------------

def classify_intent(message: str, history: list = None) -> dict:
    """
    Ask the LLM to classify the user's message into a structured action.
    Returns a dict with at minimum {"action": "..."}.
    Falls back to a clarify action if parsing fails.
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
    log.debug("Intent raw: %s", raw[:200].replace('\n', ' '))

    intent = _parse_intent(raw)
    if not intent or "action" not in intent:
        log.warning("Could not parse intent from: %s", raw[:200])
        return {
            "action": "clarify",
            "question": "I didn't understand that. Could you rephrase what you'd like to do?",
        }

    log.info("Intent: action=%s", intent.get("action"))
    return intent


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
    """Classify the user's message then execute the intent."""
    set_kb(kb)
    intent = classify_intent(message, history)
    return execute_intent(intent, kb)
