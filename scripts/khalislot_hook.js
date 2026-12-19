/**
 * KhaliSlot isolated hook for whatsapp-vault.
 * ONLY processes messages from the dedicated "Demo" WhatsApp group.
 * Never touches university groups, DMs, or academic vault storage.
 */

const DEMO_GROUP_JID = process.env.KHALISLOT_DEMO_JID || 'YOUR_DEMO_GROUP_JID@g.us';
const KHALISLOT_URL = process.env.KHALISLOT_URL || 'http://127.0.0.1:8088/webhook/wwebjs';
const BOT_PREFIX = '*KhaliSlot*\n';

// Track outbound bot message IDs + recent texts to guarantee ZERO echo loops
const sentIds = new Set();
const sentTexts = new Map(); // normalized text -> timestamp

function normalizeText(t) {
    return String(t || '').trim().replace(/\s+/g, ' ').slice(0, 200);
}

function markSent(sentMsg, text) {
    const id = sentMsg?.id?._serialized || sentMsg?.id?.id;
    if (id) {
        sentIds.add(id);
        if (sentIds.size > 500) {
            const first = sentIds.values().next().value;
            sentIds.delete(first);
        }
    }
    const norm = normalizeText(text);
    if (norm) {
        sentTexts.set(norm, Date.now());
        // Prune entries older than 60s
        const now = Date.now();
        for (const [k, ts] of sentTexts.entries()) {
            if (now - ts > 60000) sentTexts.delete(k);
        }
    }
}

function isBotEcho(msgId, body) {
    if (msgId && sentIds.has(msgId)) return true;
    const raw = String(body || '');
    if (raw.startsWith(BOT_PREFIX) || raw.startsWith('*KhaliSlot*') || raw.startsWith('🤖 *KhaliSlot:')) return true;
    const norm = normalizeText(raw);
    if (norm && sentTexts.has(norm) && Date.now() - sentTexts.get(norm) < 15000) {
        return true;
    }
    return false;
}

async function downloadAudioBase64(client, msg, msgId) {
    try {
        if (typeof msg.downloadMedia === 'function') {
            const media = await msg.downloadMedia();
            if (media && media.data) {
                return { data: media.data, mimetype: media.mimetype || 'audio/ogg' };
            }
        }
    } catch (e) {
        // Fall through to getMessageById fallback
    }

    try {
        if (msgId && typeof client.getMessageById === 'function') {
            const fullMsg = await client.getMessageById(msgId);
            if (fullMsg && typeof fullMsg.downloadMedia === 'function') {
                const media = await fullMsg.downloadMedia();
                if (media && media.data) {
                    return { data: media.data, mimetype: media.mimetype || 'audio/ogg' };
                }
            }
        }
    } catch (e) {
        console.error('[KhaliSlot] Audio fallback download error:', e.message);
    }
    return null;
}

/**
 * Returns true if this message belonged to the Demo group (and was handled/consumed),
 * so vault_listener.js skips academic vault ingestion completely.
 */
async function maybeHandleKhaliSlot(client, msg, msgId, remoteJid, fromJid) {
    const isDemo = remoteJid === DEMO_GROUP_JID || fromJid === DEMO_GROUP_JID;
    if (!isDemo) return false;

    const rawBody = String(msg.body || msg.caption || '').trim();
    if (isBotEcho(msgId, rawBody)) {
        return true; // Consume bot's own echo silently
    }

    const msgType = String(msg.type || '');
    const isAudio = msgType === 'ptt' || msgType === 'audio' || String(msg.mimetype || '').startsWith('audio/');
    const isOtherMedia = !isAudio && Boolean(
        msg.hasMedia || ['image', 'video', 'document', 'sticker'].includes(msgType)
    );

    if (!isAudio && !isOtherMedia && !rawBody) {
        return true; // Ignore empty system/protocol notifications
    }

    console.log(`\n🤖 [KHALISLOT DEMO] ${isAudio ? '[VOICE NOTE]' : `"${rawBody.slice(0, 80)}"`} from ${msg._data?.notifyName || msg.author || remoteJid}`);

    let mediaBase64 = null;
    let mediaMimetype = msg.mimetype || 'audio/ogg';
    if (isAudio) {
        const dl = await downloadAudioBase64(client, msg, msgId);
        if (!dl) {
            const errText = `${BOT_PREFIX}Audio didn't come through clearly — resend the voice note or drop the item & qty in text.`;
            const sent = await client.sendMessage(DEMO_GROUP_JID, errText);
            markSent(sent, errText);
            return true;
        }
        mediaBase64 = dl.data;
        mediaMimetype = dl.mimetype;
    }

    try {
        const payload = {
            chat_id: DEMO_GROUP_JID,
            chat_name: 'Demo',
            sender: msg.author || remoteJid,
            text: rawBody,
            is_media: isAudio || isOtherMedia,
            media_base64: mediaBase64,
            media_mimetype: mediaMimetype,
            merchant_id: process.env.KHALISLOT_MERCHANT_ID || 'M01',
        };

        const resp = await fetch(KHALISLOT_URL, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });
        const data = await resp.json();

        if (!resp.ok || !data.reply) {
            console.error('[KhaliSlot] Backend error:', resp.status, data);
            return true;
        }

        const outText = `${BOT_PREFIX}${data.reply}`;
        const sent = await client.sendMessage(DEMO_GROUP_JID, outText);
        markSent(sent, outText);

        if (data.merchant_alert) {
            const alertText = `${BOT_PREFIX}${data.merchant_alert}`;
            const alertSent = await client.sendMessage(DEMO_GROUP_JID, alertText);
            markSent(alertSent, alertText);
        }
    } catch (err) {
        console.error('[KhaliSlot] Forward error:', err.message);
        try {
            const failText = `${BOT_PREFIX}Backend temporarily unreachable (${err.message}).`;
            const sent = await client.sendMessage(DEMO_GROUP_JID, failText);
            markSent(sent, failText);
        } catch (_) {}
    }

    return true;
}

module.exports = { maybeHandleKhaliSlot, DEMO_GROUP_JID, markSent };
