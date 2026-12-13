# Santa’s Voice

## Run the local demo

Keep this backend and `sv_frontend/` beside each other. Use Python 3.12, uv, Bun and Node. From the **workspace root**, run:

```sh
bash Santa-s_Voice/demo.sh --env
```

Open **http://localhost:3000**. Select **Talk to Santa** and allow microphone access. Try “My sister enjoys coffee. Fifty dollars tops.” When Santa asks what to avoid, say “Nothing.” Then say “Actually, keep it under thirty dollars.” Open a gift and end the call; the links stay on the page. Ctrl+C in the terminal stops both servers.

`--env` is an explicit local shortcut. FastAPI reads `ELEVEN_LABS_API` from the supplied `sv_frontend/.env` for each call. The launcher reads the private agent ID from the ignored `.env.demo-agent` file next to this README. On another checkout, set `ELEVENLABS_AGENT_ID` in the backend environment instead. No API key goes to the browser. The two HTTP services bind to loopback; this setup is for local use.

## Use 1Password instead

Enable the desktop app's CLI integration and authenticate with `op`. Create a vault named `SantaVoice` (`op vault create SantaVoice` if absent). From this directory, with the supplied `.env` and the provisioned agent ID present, run the following **once** to create the `ElevenLabs` item. If it already exists, update its two fields in place. The item template is sent through stdin.

```sh
uv sync --locked
uv run python - <<'PY'
from pathlib import Path
import json, os, subprocess
from dotenv import dotenv_values

key = dotenv_values("../sv_frontend/.env", interpolate=False)["ELEVEN_LABS_API"]
agent = os.getenv("ELEVENLABS_AGENT_ID") or Path(".env.demo-agent").read_text().strip()
if not key or not agent:
    raise SystemExit("Missing API key or agent ID")
item = {"title": "ElevenLabs", "category": "SECURE_NOTE", "fields": [
    {"type": "CONCEALED", "label": "api_key", "value": key},
    {"type": "CONCEALED", "label": "agent_id", "value": agent},
]}
subprocess.run(["op", "item", "create", "--vault", "SantaVoice", "-"],
               input=json.dumps(item), text=True, check=True, stdout=subprocess.DEVNULL)
PY
bash demo.sh
```

In default mode the API calls `op read` for `op://SantaVoice/ElevenLabs/api_key` and `op://SantaVoice/ElevenLabs/agent_id` at session start. Rotations take effect on the next call. No app restart is required.

## ElevenLabs configuration

The demo agent is **Santa’s Voice — Gift Workshop**, with **Mr. Claus – The Classic Jolly Santa** as its voice, Flash v2 for speech, and GPT-4.1 mini for conversation. Authentication is enabled. Audio recording is off, and transcript deletion is scheduled with a zero-day retention period. The app itself saves no conversations.

To reproduce it in another workspace, create a private English agent, use [the prompt](agent/prompt.txt), and set the first message to “Ho ho ho! Who are we shopping for today?” Add [the client tool](agent/update_gift_brief.json), attach it to the agent, enable **Wait for response** and interruptions, and publish. Use that agent's ID and a key from the same workspace. Live calls use ElevenLabs credits.

## If the demo stalls

- **Microphone:** use `http://localhost:3000`, allow the mic in the browser and check the OS input permission.
- **Voice:** check the configured credential source, available credits and private agent ID. Use `op whoami` to check vault access in default mode.
- **No gift cards:** the agent waits until it knows the recipient, interests, USD limit and exclusions. “Nothing to avoid” is a valid answer. The catalog covers coffee, hiking and journaling.
- **Ports:** 3000 and 8000 must be free. The frontend proxies only `POST /api/gifts` and `POST /api/voice/session`; live audio goes directly to ElevenLabs.
