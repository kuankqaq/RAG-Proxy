from __future__ import annotations

import asyncio
from typing import Any, AsyncIterator

from app.config import AgentConfig, get_config
from app.services.llm import call_chat_completion

PLANNER_HINT_PROMPT = (
    "You are a planning assistant. Read conversation and return 3 concise execution hints "
    "for the responder model. No markdown, no explanations."
)

UPGRADE_KEYWORDS = (
    "步骤",
    "计划",
    "分步",
    "tool",
    "tools",
    "function",
    "workflow",
    "pipeline",
    "analyze deeply",
)


class OrchestratorResult(dict):
    pass


def _enabled_agents() -> dict[str, AgentConfig]:
    cfg = get_config()
    return {a.name: a for a in cfg.agents if a.enabled}


def _should_upgrade(messages: list[dict[str, Any]], last_user_message: str) -> tuple[bool, str]:
    cfg = get_config()
    if cfg.orchestrator.max_upgrades <= 0:
        return False, "disabled"
    if len(last_user_message) >= cfg.orchestrator.complex_input_chars:
        return True, "long_input"
    low = last_user_message.lower()
    if any(k in low for k in UPGRADE_KEYWORDS):
        return True, "keyword"
    if len(messages) >= 14:
        return True, "long_context"
    return False, "simple"


async def _call_with_timeout(
    agent: AgentConfig,
    messages: list[dict[str, Any]],
    model: str,
    stream: bool,
    **kwargs: Any,
) -> dict[str, Any] | AsyncIterator[bytes]:
    timeout = max(1, agent.timeout_seconds)
    async with asyncio.timeout(timeout):
        return await call_chat_completion(messages, model=model, stream=stream, **kwargs)


async def run_chat(
    messages: list[dict[str, Any]],
    requested_model: str | None,
    stream: bool,
    **kwargs: Any,
) -> OrchestratorResult:
    cfg = get_config()
    agents = _enabled_agents()

    if cfg.orchestrator.primary_agent not in agents:
        raise RuntimeError("primary agent is not enabled")

    primary = agents[cfg.orchestrator.primary_agent]
    planner = agents.get(cfg.orchestrator.planner_agent)

    responder_model = requested_model or primary.model
    upgraded = False
    upgrade_reason = "simple"
    used_agents = [primary.name]

    last_user = ""
    for m in reversed(messages):
        if m.get("role") == "user" and m.get("content"):
            last_user = str(m["content"])
            break

    model_messages = list(messages)

    async with asyncio.timeout(cfg.orchestrator.total_timeout_seconds):
        should_upgrade, reason = _should_upgrade(messages, last_user)
        if should_upgrade and planner:
            upgrade_reason = reason
            try:
                planner_messages = [
                    {"role": "system", "content": PLANNER_HINT_PROMPT},
                    {"role": "user", "content": last_user or "No user message provided."},
                ]
                plan_resp = await _call_with_timeout(
                    planner,
                    planner_messages,
                    planner.model,
                    stream=False,
                    temperature=0.2,
                    max_tokens=180,
                )
                plan_text = plan_resp["choices"][0]["message"].get("content", "").strip()
                if plan_text:
                    model_messages = [
                        {"role": "system", "content": f"Execution hints:\n{plan_text}"},
                        *messages,
                    ]
                    upgraded = True
                    used_agents = [planner.name, primary.name]
            except Exception:
                # Fallback to single-agent responder for latency and stability.
                upgraded = False
                used_agents = [primary.name]

        response = await _call_with_timeout(
            primary,
            model_messages,
            responder_model,
            stream=stream,
            **kwargs,
        )

    return OrchestratorResult(
        response=response,
        messages=model_messages,
        used_agents=used_agents,
        upgraded=upgraded,
        upgrade_reason=upgrade_reason,
        model=responder_model,
    )
