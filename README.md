# 🎙️ PersonaPlex — AI Voice Agent with Phone Call Support

**PersonaPlex** is an intelligent, low-latency Voice AI system designed to hold seamless, human-like conversations. Built as part of a 7-Day AI Challenge, it replaces frustrating, robotic phone tree systems with an agent that actually listens, reasons, and responds naturally.

### Key Features:
- **Ultra-Fast Voice Pipeline:** Hears you instantly with Deepgram STT, reasons with OpenAI GPT-4o-mini, and speaks naturally with Edge TTS.
- **Interruptible (Full Duplex):** The agent knows when you stop speaking and if you interrupt it, it stops and listens just like a real human.
- **100% Customizable Personas:** Driven by a simple YAML file. Instantly transform the agent into a customer support rep, technical interviewer, math tutor, or triage nurse.
- **Phone Call Integration:** Works directly in the browser OR natively answers real phone calls via Twilio Media Streams.
- **RAG Powered:** Integrates with ChromaDB so the agent remembers context and answers grounded in your custom data.

This project is a complete, production-ready foundation for businesses looking to implement Voice AI for customer support, inbound routing, or outbound screening at scale.

---

---

## Stack

| Layer | Technology |
|---|---|
| Backend | FastAPI + WebSockets |
| STT | Deepgram (nova-2 model) |
| LLM | OpenAI GPT-4o-mini |
| TTS | edge-tts (free Microsoft voices) |
| Phone | Twilio Media Streams |
| Personas | YAML-based persona system |

---

## Setup

### 1. Install dependencies
```bash
cd "Day 02/personaplex-agent"
pip install -r requirements.txt
```

### 2. Configure environment
Copy `.env.example` to `.env` and fill in your keys:
```bash
cp .env.example .env
```

Edit `.env`:
```env
OPENAI_API_KEY=sk-...
DEEPGRAM_API_KEY=5a2cc452...          # already filled in
STT_PROVIDER=deepgram
TTS_PROVIDER=edge
TWILIO_ACCOUNT_SID=AC...
TWILIO_AUTH_TOKEN=...
TWILIO_PHONE_NUMBER=+1...
API_KEY=any-random-secret
```

### 3. Run the server
```bash
python main.py
```
Open **http://localhost:8000** in your browser.

---

## Testing — Browser (No Twilio needed)

1. Open `http://localhost:8000`
2. Select a persona (Brody or Professor Chen)
3. Click the 🎙️ microphone button
4. Allow microphone access → speak → hear the AI respond

---

## Testing — Phone Calls (Twilio)

### Step 1: Expose your server publicly
```bash
# Download ngrok from https://ngrok.com/download
ngrok http 8000
```
Copy the `https://xxxx.ngrok.io` URL

### Step 2: Configure Twilio webhook
1. Go to [Twilio Console](https://console.twilio.com) → Phone Numbers → Manage → Active Numbers
2. Click your number
3. Under **Voice & Fax**, set **"A call comes in"**:
   - Type: `Webhook`
   - URL: `https://xxxx.ngrok.io/twilio/inbound`
   - Method: `HTTP POST`
4. Save

### Step 3: Make a test call
Call your Twilio number from your mobile phone. You should hear the AI persona answer!

---

## Personas

Personas are defined in `personas/*.yaml`. Two are included:

| File | Name | Role |
|---|---|---|
| `customer_service.yaml` | Brody Murphy | Health Insurance Specialist |
| `teacher.yaml` | Professor Chen | Education Mentor |

### Add a new persona
Create `personas/my_persona.yaml` following the existing format, then select it in the UI or set `DEFAULT_PERSONA=my_persona` in `.env`.

---

## Project Structure

```
personaplex-agent/
├── main.py                    ← Entry point
├── .env                       ← Your API keys
├── requirements.txt
├── frontend/
│   └── index.html             ← Browser UI
├── personas/
│   ├── customer_service.yaml
│   └── teacher.yaml
└── src/
    ├── config.py
    ├── api/main.py            ← FastAPI app + browser WebSocket
    ├── telephony/
    │   └── twilio_handler.py  ← Phone call handler
    ├── stt/                   ← Deepgram / Azure STT
    ├── tts/                   ← edge-tts / ElevenLabs / Azure TTS
    ├── llm/                   ← OpenAI conversation manager
    ├── persona/               ← YAML persona loader
    ├── duplex/                ← Barge-in / interruption handler
    └── tools/                 ← Weather + time tools
```

---

## API Keys Needed

| Key | Where to get | Cost |
|---|---|---|
| `OPENAI_API_KEY` | [platform.openai.com](https://platform.openai.com) | ~$0.001/convo |
| `DEEPGRAM_API_KEY` | [console.deepgram.com](https://console.deepgram.com) | Free $200 credit |
| Twilio keys | [twilio.com](https://twilio.com) | Free $15 trial |
| edge-tts | Built-in | **Free, no key** |
