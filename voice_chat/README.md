# Voice Chat (Python)

A minimal local voice chat app that:
- records from your microphone
- transcribes with Whisper
- sends the text to OpenAI for a reply
- speaks the reply aloud

## Setup

1. System deps (Linux):
   ```bash
   sudo apt-get update && sudo apt-get install -y python3-venv python3-dev portaudio19-dev ffmpeg espeak-ng
   ```

2. Create env and install Python deps:
   ```bash
   cd /workspace/voice_chat
   python3 -m venv .venv
   source .venv/bin/activate
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

3. Set API key:
   ```bash
   cp .env.example .env
   # edit .env and set OPENAI_API_KEY
   ```

## Run

```bash
source .venv/bin/activate
python main.py
```

- Say "stop" to end.