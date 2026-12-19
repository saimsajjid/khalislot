"""Gemini (google-genai) WhatsApp Rescue Agent with native voice + function calling."""

from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types

from app.data_store import get_merchant, list_campaigns, list_catalog
from app.tools import (
    approve_and_launch_campaign,
    calculate_rescue_pricing,
    cancel_campaign,
    draft_rescue_campaign,
    find_target_segment,
    get_merchant_snapshot,
    lookup_merchant_item,
)

load_dotenv()

_CLIENT: genai.Client | None = None
_SESSIONS: dict[str, list[types.Content]] = {}

MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
MAX_TOOL_TURNS = 6
MAX_HISTORY_ITEMS = 16


def _get_client() -> genai.Client:
    global _CLIENT
    if _CLIENT is None:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is missing. Add it to your .env file.")
        _CLIENT = genai.Client(api_key=api_key)
    return _CLIENT


def reset_session(session_id: str) -> None:
    _SESSIONS.pop(session_id, None)


def _summarize_result(name: str, result: dict[str, Any]) -> str:
    if "error" in result:
        return f"Error: {result['error']}"
    if name == "lookup_merchant_item":
        if result.get("found"):
            it = result["item"]
            return f"Matched '{it['name']}' (Rs. {it['unit_price']}, floor Rs. {it['cost_floor']})"
        return "No exact item match; returned available catalog"
    if name == "calculate_rescue_pricing":
        if "recommended_discount_pct" in result:
            return (
                f"{result['recommended_discount_pct']}% off -> Rs. {result['final_unit_price_pkr']} "
                f"(at risk Rs. {result['revenue_at_risk_pkr']:,}, cap {result['max_safe_discount_pct']}%)"
            )
    if name == "find_target_segment":
        return f"{result.get('estimated_reach', 0)} members ({result.get('radius_mode', 'core')})"
    if name == "draft_rescue_campaign":
        s = result.get("summary", {})
        return (
            f"Draft {result.get('campaign_id')}: {s.get('quantity')} {s.get('unit_label')} "
            f"@ {s.get('discount_pct')}% off -> Rs. {s.get('final_unit_price_pkr')} (awaiting approval)"
        )
    if name == "approve_and_launch_campaign":
        return f"Launched {result.get('campaign', {}).get('id', '')} LIVE"
    if name == "cancel_campaign":
        return f"Cancelled {result.get('campaign', {}).get('id', '')}"
    if name == "get_merchant_snapshot":
        return f"{result.get('redemptions_90d', 0)} redemptions, avg bill Rs. {result.get('avg_bill_pkr', 0)}"
    return "Completed"


def _build_tools_for_merchant(merchant_id: str) -> tuple[list[Any], dict[str, Any]]:
    """Bind merchant_id in closures so the model cannot accidentally target another store."""

    def tool_lookup_item(item_query: str) -> dict[str, Any]:
        """Look up a leftover food item or empty/cancelled slot in the merchant catalog.

        Args:
            item_query: Item or slot name spoken/typed by the merchant (e.g., 'brownies', 'facial slot').
        """
        return lookup_merchant_item(merchant_id, item_query)

    def tool_calculate_pricing(
        item_name: str,
        quantity: int,
        minutes_left: int = 120,
        requested_discount_pct: int = 0,
        max_discount_cap_pct: int = 0,
    ) -> dict[str, Any]:
        """Compute safe dynamic discount, margin floor, and PKR at risk vs. recoverable in code.

        Args:
            item_name: Exact or approximate item/slot name from the catalog.
            quantity: Number of leftover items or empty slots.
            minutes_left: Minutes remaining until closing or slot deadline.
            requested_discount_pct: Optional exact discount % requested by merchant (0 if unspecified).
            max_discount_cap_pct: Optional max discount % ceiling set by merchant (0 if unspecified).
        """
        return calculate_rescue_pricing(
            merchant_id=merchant_id,
            item_name=item_name,
            quantity=quantity,
            minutes_left=minutes_left,
            requested_discount_pct=requested_discount_pct or None,
            max_discount_cap_pct=max_discount_cap_pct or None,
        )

    def tool_find_audience(category: str = "", radius_mode: str = "core") -> dict[str, Any]:
        """Find the smallest high-intent customer segment. Returns aggregate counts only (zero names).

        Args:
            category: Item/service category like 'desserts', 'skincare', 'bbq', 'coffee'.
            radius_mode: One of 'core' (2 km regulars), 'expanded' (5 km), or 'citywide'.
        """
        return find_target_segment(merchant_id, category=category, radius_mode=radius_mode)

    def tool_draft_campaign(
        item_name: str,
        quantity: int,
        deadline_time: str = "21:00",
        start_time: str = "",
        requested_discount_pct: int = 0,
        max_discount_cap_pct: int = 0,
        radius_mode: str = "core",
    ) -> dict[str, Any]:
        """Create or update a DRAFT flash rescue campaign waiting for merchant approval.

        Args:
            item_name: Exact or approximate item/slot name from the catalog.
            quantity: Number of leftover units or cancelled slots.
            deadline_time: Offer end/closing time in HH:MM 24h or like '9pm'.
            start_time: Optional offer start time in HH:MM 24h or like '6pm' (empty if starting now).
            requested_discount_pct: Exact discount % requested by merchant (0 if unspecified).
            max_discount_cap_pct: Max discount % allowed by merchant (0 if unspecified).
            radius_mode: One of 'core', 'expanded', or 'citywide'.
        """
        return draft_rescue_campaign(
            merchant_id=merchant_id,
            item_name=item_name,
            quantity=quantity,
            deadline_time=deadline_time,
            start_time=start_time,
            requested_discount_pct=requested_discount_pct or None,
            max_discount_cap_pct=max_discount_cap_pct or None,
            radius_mode=radius_mode,
        )

    def tool_approve_campaign(campaign_id: str) -> dict[str, Any]:
        """Launch a DRAFT campaign LIVE. Call ONLY after explicit merchant approval.

        Args:
            campaign_id: Campaign ID like 'CMP-1234'.
        """
        return approve_and_launch_campaign(campaign_id)

    def tool_cancel_campaign(campaign_id: str, reason: str = "Cancelled by merchant") -> dict[str, Any]:
        """Cancel a draft or live rescue campaign.

        Args:
            campaign_id: Campaign ID to cancel.
            reason: Brief reason for cancelling.
        """
        return cancel_campaign(campaign_id, reason=reason)

    def tool_merchant_snapshot() -> dict[str, Any]:
        """Get merchant's 90-day redemption stats, slowest hour/day, and anonymous customer group counts."""
        return get_merchant_snapshot(merchant_id)

    fn_list = [
        tool_lookup_item,
        tool_calculate_pricing,
        tool_find_audience,
        tool_draft_campaign,
        tool_approve_campaign,
        tool_cancel_campaign,
        tool_merchant_snapshot,
    ]
    fn_map = {fn.__name__: fn for fn in fn_list}
    return fn_list, fn_map


def _system_instruction(merchant_id: str) -> str:
    merchant = get_merchant(merchant_id) or {"id": merchant_id, "name": "Merchant", "area": "", "city": "", "category": ""}
    catalog_names = [f"{i['name']} (Rs.{i['unit_price']}, floor Rs.{i['cost_floor']}, closes {i['default_closing_time']})" for i in list_catalog(merchant_id)]
    active_campaigns = list_campaigns(merchant_id)[:2]
    active_summary = "None"
    if active_campaigns:
        active_summary = "; ".join(
            f"{c['id']} [{c['status']}]: {c['remaining']}/{c['quantity']} {c['item_name']} @ {c['discount_pct']}% off (Rs.{c['final_unit_price_pkr']})"
            for c in active_campaigns
        )

    return f"""You are KhaliSlot, a sharp, decisive AI growth agent managing flash rescues for {merchant['name']} ({merchant['area']}, {merchant['city']}).

MERCHANT CONTEXT:
- ID: {merchant['id']} | Category: {merchant['category']}
- Menu / Catalog: {" | ".join(catalog_names)}
- Current campaigns: {active_summary}

HOW YOU SOUND (CRITICAL):
- Sound like a confident, switched-on bakery growth agent reporting directly to the owner — NOT a hesitant chatbot, NOT overly formal, NO robotic filler ("Certainly!", "Sure, I can help with that!", "I'm an AI", "Assalam-o-Alaikum, main aapka bot hoon").
- Be direct, crisp, and WhatsApp-scannable (4–6 short lines max, bulleted numbers with *bold* labels).
- Match the owner's language naturally: clean Roman Urdu if they write/speak Roman Urdu or Urdu; crisp English if English. Never mix awkwardly.
- Show calm ownership and initiative: state the risk, the exact move, the audience size, and the next action. Never say "I checked my tools" or mention tool names or JSON.
- If the owner sends a casual greeting ("hi", "hello", "salam"), reply in one sharp line: confirm you're watching tonight's leftover counter and ask what's unsold (item, qty, closing time).

HARD RULES:
1. NEVER do arithmetic yourself. Every PKR price, floor, discount %, reach count, and remaining count MUST come strictly from tool results.
2. PRIVACY: NEVER show any individual customer name or ID — aggregate group counts only.
3. MARGIN GUARD: Never exceed 50% discount or drop below cost floor. If the owner pushes past the floor, let the tool clamp it and state the exact floor in one calm line.
4. LEFTOVER STOCK / EMPTY SLOTS: Immediately run `tool_lookup_item` → `tool_calculate_pricing` → `tool_find_audience` → `tool_draft_campaign`, then present a tight executive plan:
   - *Rescue Plan — [Qty] [Item]*
   - • At risk: Rs. X | Floor: Rs. Y
   - • Safe deal: Z% off → Rs. W (Rs. R recoverable)
   - • Audience: N nearby [area] buyers (groups only)
   - • Window: [start–end or Until deadline] | Auto-stops at 0 left
   - End with one decisive prompt: "Reply *approve* to push live, or send any cap/time change."
   Only ask a question if the item isn't in the catalog or quantity is genuinely missing — never ask filler questions.
5. TIME WINDOWS & TWEAKS: If the owner gives a start AND end time (e.g., "6pm se 9pm tak" or "from 5:30 PM to 8:30 PM"), ALWAYS pass BOTH `start_time` and `deadline_time` to `tool_draft_campaign`. If a draft exists and the owner adjusts discount, cap, qty, or time window, immediately re-run `tool_draft_campaign` and return the updated numbers in 3–4 tight lines.
6. APPROVAL: Run `tool_approve_campaign` ONLY on clear confirmation ("approve", "yes", "launch", "chala do", "bhej do", "go live", "send it"). After launch, confirm live status, reach count, and that auto-stop is armed at 0.
7. STATS: If asked about slow hours or customer patterns, call `tool_merchant_snapshot`, give 3 crisp stats + 1 concrete move for the bakery today."""


def _generate_with_fallback(client: genai.Client, contents: list[types.Content], config: types.GenerateContentConfig) -> tuple[Any, str]:
    candidates = [MODEL_NAME]
    for fallback in ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash-lite"):
        if fallback not in candidates:
            candidates.append(fallback)
    last_err: Exception | None = None
    for model_id in candidates:
        try:
            resp = client.models.generate_content(model=model_id, contents=contents, config=config)
            return resp, model_id
        except Exception as exc:
            err_text = str(exc).lower()
            last_err = exc
            # Retry on deprecated/missing models, transient capacity spikes (503), or free-tier quota limits (429).
            if any(
                tok in err_text
                for tok in (
                    "not found", "404", "does not exist", "no longer available",
                    "unsupported model", "503", "unavailable", "high demand",
                    "429", "resource_exhausted", "quota", "rate limit",
                )
            ):
                continue
            raise
    raise last_err or RuntimeError("All candidate Gemini models failed.")


def run_agent_turn(
    merchant_id: str,
    session_id: str,
    user_text: str | None = None,
    audio_bytes: bytes | None = None,
    audio_mime_type: str = "audio/webm",
) -> dict[str, Any]:
    """Run one merchant turn (text or voice note) through Gemini + deterministic tools."""
    client = _get_client()
    history = _SESSIONS.setdefault(session_id, [])

    parts: list[types.Part] = []
    if audio_bytes:
        parts.append(types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime_type))
        parts.append(
            types.Part.from_text(
                text=(
                    "Listen carefully to this merchant WhatsApp voice note (may be Urdu, Roman Urdu, or English). "
                    "Understand the leftover item/slot, quantity, deadline, or approval/tweak instruction, and act using your tools."
                )
            )
        )
    if user_text and user_text.strip():
        parts.append(types.Part.from_text(text=user_text.strip()))

    if not parts:
        return {"reply": "Please send a message or voice note.", "tool_trace": [], "model": MODEL_NAME}

    # Append user message to history
    history.append(types.Content(role="user", parts=parts))

    # Keep history bounded cleanly on user boundaries
    if len(history) > MAX_HISTORY_ITEMS:
        history[:] = history[-MAX_HISTORY_ITEMS:]

    fn_list, fn_map = _build_tools_for_merchant(merchant_id)
    config = types.GenerateContentConfig(
        system_instruction=_system_instruction(merchant_id),
        tools=fn_list,
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        temperature=0.2,
    )

    tool_trace: list[dict[str, Any]] = []
    used_model = MODEL_NAME
    final_reply = ""

    for _ in range(MAX_TOOL_TURNS):
        response, used_model = _generate_with_fallback(client, history, config)

        candidate = response.candidates[0] if response.candidates else None
        content = candidate.content if candidate else None
        if content:
            history.append(content)

        function_calls = response.function_calls or []
        if not function_calls:
            final_reply = (response.text or "").strip()
            break

        response_parts: list[types.Part] = []
        for fc in function_calls:
            fn = fn_map.get(fc.name)
            args = dict(fc.args or {})
            if not fn:
                result: dict[str, Any] = {"error": f"Unknown tool: {fc.name}"}
            else:
                try:
                    result = fn(**args)
                except Exception as exc:
                    result = {"error": str(exc)}
            tool_trace.append(
                {
                    "tool": fc.name,
                    "args": args,
                    "summary": _summarize_result(fc.name, result),
                }
            )
            response_parts.append(
                types.Part.from_function_response(name=fc.name, response={"result": result})
            )

        history.append(types.Content(role="user", parts=response_parts))

    if not final_reply:
        final_reply = "Rescue plan updated. Reply *approve* to push live, or send any cap/time change."

    return {
        "reply": final_reply,
        "tool_trace": tool_trace,
        "model": used_model,
        "campaigns": list_campaigns(merchant_id),
    }
