"""WhatsApp Cloud API (Meta) & Twilio Sandbox adapter for KhaliSlot.

Routes real WhatsApp text, voice notes (.ogg/opus), and interactive button taps
into the exact same agent loop and deterministic tools used by the web radar.
"""

from __future__ import annotations

import base64
import os
from typing import Any

import httpx
from dotenv import load_dotenv

from app.agent import run_agent_turn
from app.data_store import list_campaigns
from app.tools import approve_and_launch_campaign, cancel_campaign, claim_campaign_unit

load_dotenv()

GRAPH_API_VERSION = "v21.0"


def whatsapp_status() -> dict[str, Any]:
    meta_ready = bool(os.getenv("WHATSAPP_ACCESS_TOKEN") and os.getenv("WHATSAPP_PHONE_NUMBER_ID"))
    twilio_ready = bool(os.getenv("TWILIO_ACCOUNT_SID") and os.getenv("TWILIO_AUTH_TOKEN"))
    wwebjs_ready = os.getenv("VPS_WWEBJS_BRIDGE", "").lower() in ("1", "true", "yes")
    mode = "wwebjs_demo" if wwebjs_ready else ("meta" if meta_ready else ("twilio" if twilio_ready else "local_ready"))
    return {
        "meta_cloud_configured": meta_ready,
        "twilio_configured": twilio_ready,
        "wwebjs_bridge_configured": wwebjs_ready,
        "demo_group": os.getenv("WHATSAPP_DEMO_GROUP", "DEMO"),
        "verify_token_set": bool(os.getenv("WHATSAPP_VERIFY_TOKEN")),
        "mode": mode,
    }


def _find_latest_live_campaign() -> dict[str, Any] | None:
    return next((c for c in list_campaigns() if c["status"] == "live"), None)


def _find_latest_draft_campaign() -> dict[str, Any] | None:
    return next((c for c in list_campaigns() if c["status"] == "draft"), None)


async def _download_meta_media(media_id: str) -> tuple[bytes, str]:
    token = os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(timeout=20.0) as client:
        meta_resp = await client.get(f"https://graph.facebook.com/{GRAPH_API_VERSION}/{media_id}", headers=headers)
        meta_resp.raise_for_status()
        info = meta_resp.json()
        media_url = info["url"]
        mime_type = info.get("mime_type", "audio/ogg")
        file_resp = await client.get(media_url, headers=headers)
        file_resp.raise_for_status()
        return file_resp.content, mime_type


async def send_meta_text(to_number: str, text: str) -> dict[str, Any]:
    token = os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    phone_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
    if not token or not phone_id:
        return {"sent": False, "reason": "Meta WhatsApp credentials not configured in .env"}

    url = f"https://graph.facebook.com/{GRAPH_API_VERSION}/{phone_id}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "text",
        "text": {"body": text[:4096]},
    }
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(url, json=payload, headers={"Authorization": f"Bearer {token}"})
        return {"sent": resp.is_success, "status_code": resp.status_code}


async def send_meta_approval_buttons(to_number: str, body_text: str, campaign_id: str) -> dict[str, Any]:
    """Send real WhatsApp Reply Buttons (Approve & Launch / Cancel) for a draft campaign."""
    token = os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    phone_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
    if not token or not phone_id:
        return {"sent": False, "reason": "Meta WhatsApp credentials not configured in .env"}

    url = f"https://graph.facebook.com/{GRAPH_API_VERSION}/{phone_id}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "interactive",
        "interactive": {
            "type": "button",
            "body": {"text": body_text[:1024]},
            "action": {
                "buttons": [
                    {"type": "reply", "reply": {"id": f"APPROVE:{campaign_id}", "title": "Approve & Launch"}},
                    {"type": "reply", "reply": {"id": f"CANCEL:{campaign_id}", "title": "Cancel Draft"}},
                ]
            },
        },
    }
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(url, json=payload, headers={"Authorization": f"Bearer {token}"})
        return {"sent": resp.is_success, "status_code": resp.status_code}


def handle_shortcut_command(text: str, channel: str = "whatsapp") -> dict[str, Any] | None:
    """Fast deterministic commands for real WhatsApp customer CLAIM or button taps."""
    clean = (text or "").strip()
    upper = clean.upper()

    # Customer claiming live deal
    if upper == "CLAIM" or upper.startswith("CLAIM:"):
        camp_id = upper.split(":", 1)[1].strip() if ":" in upper else None
        camp = next((c for c in list_campaigns() if c["id"] == camp_id), None) if camp_id else _find_latest_live_campaign()
        if not camp:
            return {"reply": "No active bakery drop right now. You'll be notified on the next rescue release."}
        res = claim_campaign_unit(camp["id"], channel=channel)
        if res.get("ok"):
            reply = res["customer_reply"]
            if res.get("auto_closed"):
                reply += "\nLast unit claimed — drop is now closed."
            return {"reply": reply, "merchant_alert": res.get("merchant_alert"), "campaign": res["campaign"]}
        return {"reply": res.get("reply", "This drop is sold out and closed."), "campaign": res.get("campaign")}

    # Interactive button approve / cancel
    if upper.startswith("APPROVE:"):
        cid = upper.split(":", 1)[1].strip()
        res = approve_and_launch_campaign(cid)
        if res.get("ok"):
            c = res["campaign"]
            return {
                "reply": (
                    f"*Live — {c['id']}*\n"
                    f"Pushed to {c['target_reach']} nearby buyers ({c['radius_label']}).\n"
                    f"{c['remaining']} {c['unit_label']} active. Auto-stop armed at 0."
                ),
                "campaign": c,
            }
        return {"reply": res.get("error", "Could not approve campaign.")}

    if upper.startswith("CANCEL:"):
        cid = upper.split(":", 1)[1].strip()
        res = cancel_campaign(cid)
        if res.get("ok"):
            return {"reply": f"Cancelled campaign {cid}. Nothing was sent.", "campaign": res["campaign"]}
        return {"reply": res.get("error", "Could not cancel campaign.")}

    return None


async def handle_meta_webhook(payload: dict[str, Any], default_merchant_id: str = "M01") -> dict[str, Any]:
    """Process Meta WhatsApp Cloud API incoming webhook event."""
    entries = payload.get("entry", [])
    handled: list[dict[str, Any]] = []

    for entry in entries:
        for change in entry.get("changes", []):
            value = change.get("value", {})
            messages = value.get("messages", [])
            for msg in messages:
                sender = msg.get("from", "")
                msg_type = msg.get("type", "")
                session_id = f"wa_{sender}"

                if msg_type == "interactive":
                    btn_reply = msg.get("interactive", {}).get("button_reply", {})
                    shortcut = handle_shortcut_command(btn_reply.get("id", ""), channel="whatsapp_meta")
                    reply_text = shortcut["reply"] if shortcut else "Done."
                    await send_meta_text(sender, reply_text)
                    handled.append({"from": sender, "type": "interactive", "reply": reply_text})
                    continue

                if msg_type == "text":
                    body = msg.get("text", {}).get("body", "")
                    shortcut = handle_shortcut_command(body, channel="whatsapp_meta")
                    if shortcut:
                        await send_meta_text(sender, shortcut["reply"])
                        handled.append({"from": sender, "type": "shortcut", "reply": shortcut["reply"]})
                        continue
                    agent_out = run_agent_turn(
                        merchant_id=default_merchant_id,
                        session_id=session_id,
                        user_text=body,
                    )
                    draft = _find_latest_draft_campaign()
                    if draft and draft["merchant_id"] == default_merchant_id:
                        await send_meta_approval_buttons(sender, agent_out["reply"], draft["id"])
                    else:
                        await send_meta_text(sender, agent_out["reply"])
                    handled.append({"from": sender, "type": "text", "reply": agent_out["reply"]})
                    continue

                if msg_type == "audio":
                    media_id = msg.get("audio", {}).get("id", "")
                    audio_bytes, mime_type = await _download_meta_media(media_id)
                    agent_out = run_agent_turn(
                        merchant_id=default_merchant_id,
                        session_id=session_id,
                        audio_bytes=audio_bytes,
                        audio_mime_type=mime_type,
                    )
                    draft = _find_latest_draft_campaign()
                    if draft and draft["merchant_id"] == default_merchant_id:
                        await send_meta_approval_buttons(sender, agent_out["reply"], draft["id"])
                    else:
                        await send_meta_text(sender, agent_out["reply"])
                    handled.append({"from": sender, "type": "audio", "reply": agent_out["reply"]})

    return {"ok": True, "handled": handled}


async def handle_twilio_webhook(form_data: dict[str, str], default_merchant_id: str = "M01") -> str:
    """Process Twilio WhatsApp Sandbox form webhook and return plain reply text for TwiML."""
    sender = form_data.get("From", "twilio_user")
    body = form_data.get("Body", "").strip()
    num_media = int(form_data.get("NumMedia", "0") or 0)
    session_id = f"twilio_{sender}"

    if body:
        shortcut = handle_shortcut_command(body, channel="whatsapp_twilio")
        if shortcut:
            return shortcut["reply"]

    if num_media > 0:
        media_url = form_data.get("MediaUrl0", "")
        media_type = form_data.get("MediaContentType0", "audio/ogg")
        if media_url and media_type.startswith("audio/"):
            auth = (os.getenv("TWILIO_ACCOUNT_SID", ""), os.getenv("TWILIO_AUTH_TOKEN", ""))
            async with httpx.AsyncClient(timeout=20.0) as client:
                r = await client.get(media_url, auth=auth if all(auth) else None)
                r.raise_for_status()
                out = run_agent_turn(
                    merchant_id=default_merchant_id,
                    session_id=session_id,
                    user_text=body or None,
                    audio_bytes=r.content,
                    audio_mime_type=media_type,
                )
                return out["reply"]

    out = run_agent_turn(
        merchant_id=default_merchant_id,
        session_id=session_id,
        user_text=body or "hi",
    )
    return out["reply"]


async def handle_wwebjs_webhook(payload: dict[str, Any], default_merchant_id: str = "M01") -> dict[str, Any]:
    """Process incoming message from VPS whatsapp-web.js bridge (DEMO group only).

    Expects JSON:
      {
        "chat_id": "...@g.us",
        "chat_name": "DEMO",
        "sender": "...",
        "text": "...",
        "is_media": false,
        "media_base64": null,
        "media_mimetype": "audio/ogg; codecs=opus",
        "merchant_id": "M01"
      }
    """
    chat_id = str(payload.get("chat_id") or "")
    sender = str(payload.get("sender") or chat_id or "demo_user")
    text = str(payload.get("text") or "").strip()
    merchant_id = str(payload.get("merchant_id") or default_merchant_id)
    is_media = bool(payload.get("is_media"))
    media_b64 = payload.get("media_base64")
    media_mime = str(payload.get("media_mimetype") or "audio/ogg").split(";")[0].strip()

    # Keep merchant planning in one shared session per DEMO group so any teammate can follow up.
    session_id = f"wwebjs_{chat_id or sender}"

    # Quick customer CLAIM / button shortcuts (works for any member in DEMO group!)
    if text and not is_media:
        shortcut = handle_shortcut_command(text, channel="whatsapp_demo_group")
        if shortcut:
            return {
                "ok": True,
                "kind": "shortcut",
                "reply": shortcut["reply"],
                "merchant_alert": shortcut.get("merchant_alert"),
                "campaign": shortcut.get("campaign"),
            }

    audio_bytes: bytes | None = None
    if is_media and media_b64 and media_mime.startswith("audio/"):
        audio_bytes = base64.b64decode(media_b64)
    elif is_media and media_b64 and not media_mime.startswith("audio/"):
        return {
            "ok": True,
            "kind": "ignored_media",
            "reply": "Send a text message or voice note (Urdu / Roman Urdu / English) and I'll handle the rescue plan!",
        }

    out = run_agent_turn(
        merchant_id=merchant_id,
        session_id=session_id,
        user_text=text or None,
        audio_bytes=audio_bytes,
        audio_mime_type=media_mime if audio_bytes else "audio/ogg",
    )
    return {
        "ok": True,
        "kind": "voice" if audio_bytes else "text",
        "reply": out["reply"],
        "tool_trace": out.get("tool_trace", []),
        "model": out.get("model"),
        "campaigns": out.get("campaigns", []),
    }

