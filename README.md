<div align="center">

# KhaliSlot

**AI Rescue Agent for Local Merchants — Built for DevFest Pakistan '26 × Bogo Liv**

Turn unsold perishable stock and cancelled appointment slots into margin-safe revenue in seconds, using natural voice or text in English, Urdu, and Roman Urdu.

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![Gemini](https://img.shields.io/badge/Google_Gemini-google--genai-4285F4?style=flat-square&logo=google&logoColor=white)
![Material 3](https://img.shields.io/badge/UI-Material_3-0B57D0?style=flat-square)
![Track](https://img.shields.io/badge/Theme_02-Merchant_Growth-146C2E?style=flat-square)

</div>

---

## Why KhaliSlot Exists

Every evening, bakeries, cafés, salons, and restaurants lose real money to **perishable inventory** and **empty time slots**:

- **Wait until closing:** Unsold brownies go stale (**Rs. 0 revenue**, sunk ingredient and labor cost lost).
- **Blast an unguarded discount:** Deep 50%+ markdowns push prices **below unit cost**, erode brand trust, and cause overselling when more customers show up than units remain.

**KhaliSlot** solves this from the counter in one message — protecting margins, respecting customer privacy, and closing offers automatically the moment inventory hits zero.

---

## Key Capabilities

| Capability | What It Does |
| :--- | :--- |
| **Multilingual Voice & Text** | Understands live audio notes and text in **English, Urdu, and Roman Urdu** directly via Gemini. |
| **Deterministic Margin Guard** | All pricing math runs in Python — enforces a hard **`<= 50%` discount cap** and never drops below the merchant's `cost_floor`. |
| **Privacy-First Audience Targeting** | Scores nearby repeat buyers, 30-day lapsed regulars, and category fans. Exposes **aggregate group counts only — zero customer names or IDs**. |
| **Time-Window Scheduling** | Supports exact flash windows (e.g., *"6pm se 9pm tak"* → `18:00–21:00`) reflected across both English and Roman Urdu offer copy. |
| **Human-in-the-Loop Control** | Drafts never publish until the owner explicitly approves. Supports live tweaks (*"Discount max 20% rakho"*) before launch. |
| **Closed-Loop Auto-Escalation & Auto-Stop** | Widens audience radius and nudges discounts safely within the approved floor on slow uptake; **deactivates immediately at `0` remaining** to guarantee zero oversells. |
| **Merchant Intelligence** | Surfaces 90-day redemptions, average bill, slowest day/hour, and repeat vs. lapsed cohorts on demand. |

---

## Architecture

KhaliSlot follows one core engineering principle: **the model decides, deterministic code does the math.**

```text
Voice / Text Input (EN · Urdu · Roman Urdu)
                │
                ▼
     Gemini Agent (google-genai)
     Function-Calling Loop (app/agent.py)
                │
                ▼
   Deterministic Python Tools (app/tools.py)
   ├── lookup_merchant_item()     → Catalog, selling price & cost floor
   ├── calculate_rescue_pricing() → Hard <=50% cap & Margin Guard math
   ├── find_target_segment()      → Privacy-safe aggregate cohort counts
   ├── draft_rescue_campaign()    → Time window & bilingual offer copy
   ├── approve_and_launch()       → Explicit owner confirmation gate
   ├── trigger_slow_uptake()      → Bounded autonomous escalation
   └── claim_campaign_unit()      → Voucher issuance & auto-close at 0
                │
                ▼
   Merchant Workspace + Live Customer Mobile Preview (static/index.html)
   + Optional WhatsApp Webhook Adapters (app/whatsapp.py)
```

- **Minimal Material 3 Interface (`static/index.html`):** Light, distraction-free chat workspace paired with a compact live rescue card, Margin Guard bar, collapsible verified tool-call trace, and an interactive **Bogo Liv customer notification preview** with live voucher claiming.
- **WhatsApp-Ready Backend (`app/whatsapp.py`):** Clean webhook adapters for **Meta WhatsApp Cloud API** (`/webhook/whatsapp`), **Twilio WhatsApp Sandbox** (`/webhook/twilio`), and an optional self-hosted `whatsapp-web.js` group hook (`/webhook/wwebjs`).
- **Zero-Database Local Setup:** Consistent JSON datasets stored under `data/` (`20` merchants, `50` offers, `40` customers, `300` redemptions, `21` catalog items).

---

## Project Structure

```text
khalislot/
├── app/
│   ├── main.py            # FastAPI routes, API endpoints & WhatsApp webhooks
│   ├── agent.py           # Gemini voice/text agent with automatic model fallback
│   ├── tools.py           # Margin Guard, targeting, vouchers & auto-close logic
│   ├── whatsapp.py        # Meta Cloud API, Twilio & wwebjs webhook adapters
│   └── data_store.py      # Thread-safe JSON persistence
├── data/                  # Synthetic Pakistani merchant, offer & redemption datasets
├── static/
│   └── index.html         # Single-file Material 3 UI & interactive phone preview
├── scripts/
│   ├── seed_data.py       # Reproducible dataset generator
│   └── khalislot_hook.js  # Optional isolated whatsapp-web.js hook
├── .env.example
└── requirements.txt
```

---

## Run Locally

```bash
git clone https://github.com/saimsajjid/khalislot.git
cd khalislot
pip install -r requirements.txt
cp .env.example .env
# Add your GEMINI_API_KEY in .env
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000**.

To regenerate the synthetic datasets:

```bash
python scripts/seed_data.py
```

---

## Built For

**DevFest Pakistan '26 × Bogo Liv Buildathon** — **Theme 02: AI Agents for Merchant Growth**

- **Data Privacy:** All records in `data/` are synthetic datasets representing Pakistani merchants and consumers in PKR. No real customer data or API credentials are included in this repository.
- **Model Resilience:** Configured with `gemini-3.5-flash-lite` via the official `google-genai` SDK, with automatic fallback across `gemini-3.1-flash-lite` and `gemini-2.5-flash-lite`.

---

## License

Built for educational and community showcase purposes at DevFest Pakistan '26.
