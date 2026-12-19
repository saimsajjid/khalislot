"""FastAPI server for KhaliSlot — Voice/WhatsApp Merchant Rescue Agent."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.agent import MODEL_NAME, reset_session, run_agent_turn
from app.data_store import (
    get_merchant,
    list_campaigns,
    list_catalog,
    list_merchants,
    save_json,
)
from app.tools import (
    approve_and_launch_campaign,
    cancel_campaign,
    claim_campaign_unit,
    get_merchant_snapshot,
    trigger_slow_uptake_check,
)
from app.whatsapp import (
    handle_meta_webhook,
    handle_twilio_webhook,
    handle_wwebjs_webhook,
    whatsapp_status,
)

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="KhaliSlot — Bogo Liv Rescue Agent", version="1.0.0")

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class ChatRequest(BaseModel):
    merchant_id: str = "M01"
    session_id: str = "web_demo"
    message: str


class ResetRequest(BaseModel):
    session_id: str = "web_demo"
    clear_campaigns: bool = False


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="UI file not found")
    return FileResponse(str(index_path))


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "model": MODEL_NAME,
        "gemini_key_loaded": bool(os.getenv("GEMINI_API_KEY", "").strip()),
        "whatsapp": whatsapp_status(),
    }


@app.get("/api/merchants")
def api_merchants() -> list[dict[str, Any]]:
    return list_merchants()


@app.get("/api/merchants/{merchant_id}/context")
def api_merchant_context(merchant_id: str) -> dict[str, Any]:
    merchant = get_merchant(merchant_id)
    if not merchant:
        raise HTTPException(status_code=404, detail="Merchant not found")
    return {
        "merchant": merchant,
        "snapshot": get_merchant_snapshot(merchant_id),
        "catalog": list_catalog(merchant_id),
        "campaigns": list_campaigns(merchant_id),
        "whatsapp": whatsapp_status(),
    }


@app.get("/api/campaigns")
def api_campaigns(merchant_id: str | None = Query(default=None)) -> list[dict[str, Any]]:
    return list_campaigns(merchant_id)


@app.post("/api/chat")
def api_chat(req: ChatRequest) -> dict[str, Any]:
    if not get_merchant(req.merchant_id):
        raise HTTPException(status_code=404, detail="Merchant not found")
    try:
        return run_agent_turn(
            merchant_id=req.merchant_id,
            session_id=req.session_id,
            user_text=req.message,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent error: {exc}") from exc


@app.post("/api/chat/voice")
async def api_chat_voice(
    merchant_id: str = Form("M01"),
    session_id: str = Form("web_demo"),
    audio: UploadFile = File(...),
) -> dict[str, Any]:
    if not get_merchant(merchant_id):
        raise HTTPException(status_code=404, detail="Merchant not found")
    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio upload")
    mime_type = (audio.content_type or "audio/webm").split(";")[0].strip()
    if mime_type == "application/octet-stream":
        mime_type = "audio/webm"
    try:
        return run_agent_turn(
            merchant_id=merchant_id,
            session_id=session_id,
            audio_bytes=audio_bytes,
            audio_mime_type=mime_type,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Voice agent error: {exc}") from exc


@app.post("/api/campaigns/{campaign_id}/approve")
def api_approve(campaign_id: str) -> dict[str, Any]:
    res = approve_and_launch_campaign(campaign_id)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Cannot approve"))
    return res


@app.post("/api/campaigns/{campaign_id}/claim")
def api_claim(campaign_id: str, count: int = Query(default=1, ge=1, le=20)) -> dict[str, Any]:
    last_res: dict[str, Any] = {}
    alerts: list[str] = []
    vouchers: list[str] = []
    for _ in range(count):
        res = claim_campaign_unit(campaign_id, channel="customer_whatsapp_sim")
        last_res = res
        if res.get("voucher_code"):
            vouchers.append(res["voucher_code"])
        if res.get("merchant_alert"):
            alerts.append(res["merchant_alert"])
        if res.get("sold_out") or res.get("auto_closed"):
            break
    last_res["vouchers_issued"] = vouchers
    last_res["merchant_alerts"] = alerts
    return last_res


@app.post("/api/campaigns/{campaign_id}/slow-uptake")
def api_slow_uptake(campaign_id: str) -> dict[str, Any]:
    res = trigger_slow_uptake_check(campaign_id)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Cannot escalate"))
    return res


@app.post("/api/campaigns/{campaign_id}/cancel")
def api_cancel(campaign_id: str) -> dict[str, Any]:
    res = cancel_campaign(campaign_id)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Cannot cancel"))
    return res


@app.post("/api/session/reset")
def api_reset(req: ResetRequest) -> dict[str, Any]:
    reset_session(req.session_id)
    if req.clear_campaigns:
        save_json("campaigns.json", [])
    return {"ok": True}


# --- Live Meta WhatsApp Cloud API Webhook ---
@app.get("/webhook/whatsapp")
def verify_meta_webhook(
    hub_mode: str = Query(default="", alias="hub.mode"),
    hub_verify_token: str = Query(default="", alias="hub.verify_token"),
    hub_challenge: str = Query(default="", alias="hub.challenge"),
) -> PlainTextResponse:
    expected = os.getenv("WHATSAPP_VERIFY_TOKEN", "khalislot_verify_2026")
    if hub_mode == "subscribe" and hub_verify_token == expected:
        return PlainTextResponse(hub_challenge)
    raise HTTPException(status_code=403, detail="Verification token mismatch")


@app.post("/webhook/whatsapp")
async def receive_meta_webhook(request: Request) -> dict[str, Any]:
    payload = await request.json()
    return await handle_meta_webhook(payload, default_merchant_id="M01")


# --- Live Twilio WhatsApp Sandbox Webhook ---
@app.post("/webhook/twilio")
async def receive_twilio_webhook(request: Request) -> Response:
    form = await request.form()
    reply_text = await handle_twilio_webhook(dict(form), default_merchant_id="M01")
    twiml = f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{escape(reply_text)}</Message></Response>'
    return Response(content=twiml, media_type="application/xml")


# --- Live VPS whatsapp-web.js Bridge Webhook (strictly allowlisted to DEMO group) ---
@app.post("/webhook/wwebjs")
async def receive_wwebjs_webhook(request: Request) -> dict[str, Any]:
    payload = await request.json()
    try:
        return await handle_wwebjs_webhook(payload, default_merchant_id="M01")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"wwebjs webhook error: {exc}") from exc
