# Santa's Voice Gift Assistant Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A shopper can talk to Santa, watch a red blob move with his voice and open a short list of gifts that match their budget.

**Architecture:** Next.js connects the browser directly to a private ElevenLabs agent over WebRTC. FastAPI retrieves credentials through the 1Password CLI for each call, issues a temporary conversation token and searches a curated catalog. A single blocking ElevenLabs client tool updates the right pane and tells Santa which gifts it displayed.

**Tech Stack:** Next.js 16.5.1 App Router, React 19.3.1, TypeScript, Tailwind CSS 4.3.3, Bun 1.4.2, `@elevenlabs/client`, Zod, Python 3.12, uv, FastAPI, Pydantic, HTTPX, Uvicorn, 1Password CLI 2.

**Spec:** [Santa's Voice design](../specs/2026-12-12-santa-gift-assistant-design.md). Read both documents before implementation.

## Global Constraints

- Use the existing `sv_frontend/` Next.js App Router project and the sibling `Santa-s_Voice/` repository for Python FastAPI and shared documentation. These are separate Git repositories.
- English voice, US product pages, USD, one recipient per call. Show up to three hand-checked products. Prices are snapshots before tax and shipping.
- Connect the browser directly to a private ElevenLabs agent over WebRTC. Resolve the ElevenLabs key and agent ID with 1Password CLI on every new call.
- Keep the right pane read-only. Keep the brief and results in tab memory until reset or refresh. No accounts, database, checkout, live shopping API, or stored call history in this release.
- No audio, transcripts, credentials or session tokens in application logs or durable browser storage.
- The priority is a working local demo. Skip the functional test suite.

## Review Focus

1. **Speech:** the blob responds to Santa's output, never the shopper's microphone. It settles on interruption.
2. **Correction:** “Actually under $30” immediately clears expensive picks and caps the next results at $29.99.
3. **Grounding:** Santa and the panel present the same products. A missing match never turns into a made-up link.
4. **Connection:** permission denial or a locked vault gives a retry action. A new attempt uses fresh credentials.
5. **End call:** stop audio, the microphone and pending work. Keep links accessible until reset or refresh.

---

## Demo first

**Show this:** “My sister loves coffee. I can spend up to fifty dollars.” Santa asks what to avoid. “Nothing in particular.” The panel shows three gifts. “Actually, under thirty dollars.” The $30.50 decanter disappears. Open the $27.50 ceramic dripper, return to the call and hang up. The two remaining links are still there.

**Build order:** [1. Configure Santa](#task-1-configure-santa-and-1password) → [2. Get a private token](#task-2-issue-a-token-from-fastapi) → [3. Match gifts](#task-3-match-curated-gifts) → [4. Connect voice and insights](#task-4-connect-the-browser-to-santa) → [5. Build the screen](#task-5-show-the-voice-blob-and-gift-bubbles) → [6. Run the demo](#task-6-run-the-local-demo).

**What must be available:** A computer with microphone access and internet, an ElevenLabs account with agent credits and an eligible Santa-style voice, and 1Password access. The local machine already has Node 26.10.0, Bun 1.4.2, Python 3.12.7, uv 0.13.9 and `op` 2.43.0. No public webhook, tunnel, additional LLM key or shopping API key is needed.

### File map

**`Santa-s_Voice/`** — use this repository for the backend and operator instructions.

- `agent/prompt.txt`, `agent/update_gift_brief.json` — copyable ElevenLabs settings.
- `pyproject.toml`, `uv.lock`, `.gitignore`, `app/__init__.py` — Python environment and package.
- `app/main.py` — FastAPI app and routes. `app/voice.py` — CLI reads and token exchange.
- `app/catalog.json`, `app/gifts.py` — product records, input validation and matching.
- `README.md` — agent, 1Password and local start instructions.

**`sv_frontend/`** — extend the existing starter.

- `package.json`, `bun.lock`, `next.config.ts` — SDK, response validation and two API rewrites.
- `app/gift-tool.ts` — accept full preference snapshots, search the catalog and return spoken facts.
- `app/use-santa-call.ts` — session, microphone, mute, errors, playback level and teardown.
- `app/santa-session.tsx`, `app/voice-blob.tsx`, `app/gift-panel.tsx` — client orchestration, animation and right pane.
- `app/page.tsx`, `app/layout.tsx`, `app/globals.css`, `README.md` — page, metadata, responsive styling and start command.

Before edits, check `git status --short --branch` in each repository, preserve existing work and create an implementation branch in each. The workspace root is not a Git repository. Keep commits local and off `main`/`master`. Review `sv_frontend/AGENTS.md` and the installed Next.js guides under `node_modules/next/dist/docs/app/`: `getting-started/server-and-client-components.md`, `guides/environment-variables.md` and `api-reference/config/next-config-js/rewrites.md`.

### Task 1: Configure Santa and 1Password

**Files:** Create `Santa-s_Voice/agent/prompt.txt`, `agent/update_gift_brief.json` and the setup portion of `README.md`.

**Interfaces:** One private agent, one browser tool named `update_gift_brief`, and two concealed fields on `SantaVoice/ElevenLabs`. The agent owns the voice ID. FastAPI needs only the API key and agent ID.

- [ ] **1.1 — Choose the voice.** In [ElevenLabs Agents](https://elevenlabs.io/app/agents), create a private English agent. Enable authentication, a tool-capable conversational model and interruptions. Pick an eligible library voice or design one: “Warm older storyteller, deep resonant voice, gentle laugh, cheerful and unhurried, clear American English.” Audition the greeting and a product name. Use the first message **“Ho ho ho! Who are we shopping for today?”**
- [ ] **1.2 — Save this prompt in `agent/prompt.txt` and paste it into the agent's system prompt.**

```text
You are Santa, a warm, playful gift adviser helping a US shopper choose one gift.
Speak English in one or two short sentences per turn. Let the shopper interrupt.
Collect the recipient relationship, interests, USD ceiling before tax and shipping,
and anything to avoid. Ask for one missing fact at a time. Accept several at once.
Never request names, payment information or contact details.

After each answer, correction or requested retry call update_gift_brief once.
Send ALL known facts, replacing corrections and omitting unknown values.
Only send avoid=[] after the shopper explicitly says there are no exclusions.
Use cents: under $30 means 2999; up to $30 means 3000. Clarify vague or non-USD sums.
Use coffee, journaling or hiking when accurate. Keep unrelated interests literal.
Exclusions may name those interests or dripper, decanter, brewer, notebook, planner,
or bottle. Preserve any other restriction literally; never quietly drop it.

Wait for the tool. For collecting, ask for the first missing field.
For ok, recommend the first returned gift, explain why it fits and point to the
links in the panel. Discuss the other returned items if asked. Use only the latest
results. Prices are last-checked USD estimates. Never speak or invent a URL.
For no_matches ask which constraint can change. For unsupported explain that
the catalog cannot verify the restriction. For invalid clarify the last answer.
For unavailable offer to retry. Ignore superseded replies. Never retry in a loop.
Do not promise stock, safety, delivery, final prices or a completed purchase.
```

- [ ] **1.3 — Save the following tool definition in `agent/update_gift_brief.json`.** In the dashboard add a **Client** tool with the identical case-sensitive name and fields. Turn on **Wait for response**, allow interruptions and use an eight-second timeout. All fields are optional because a first answer may only name the recipient.

```json
{
  "type": "client",
  "name": "update_gift_brief",
  "description": "Replace the shopping brief with all known facts after an answer or correction. Wait for results before suggesting gifts.",
  "expects_response": true,
  "execution_mode": "immediate",
  "interruption_mode": "allow",
  "response_timeout_secs": 8,
  "parameters": {
    "type": "object",
    "required": [],
    "properties": {
      "recipient": {"type":"string","description":"Short relationship label; omit if unknown."},
      "interests": {"type":"array","description":"Known interests only.","items":{"type":"string","description":"Lowercase interest."}},
      "max_cents": {"type":"integer","description":"Inclusive maximum USD cents; omit if unknown."},
      "avoid": {"type":"array","description":"Omit until answered. Empty only for explicit none.","items":{"type":"string","description":"Lowercase exclusion."}}
    }
  }
}
```

- [ ] **1.4 — Publish the agent.** Enable client tool and interruption events where configurable. Disable audio saving where available. Choose the shortest available audio/transcript retention and record the actual settings in the app notice. Check the published version has the tool attached. Create an ElevenLabs key restricted to the access required to mint conversation tokens. Copy the agent ID from the same workspace.
- [ ] **1.5 — Store credentials once from an interactive terminal.** Enable 1Password desktop → Settings → Developer → Integrate with 1Password CLI. Run `op whoami`. Create `op vault create SantaVoice` only if the vault is absent. If the item exists, update it in place. Otherwise run the following; both values are entered through hidden prompts. JSON goes to `op item create` on stdin, never to a file or command argument.

```bash
python3 -c '
import getpass, json, subprocess
fields = []
for label in ("api_key", "agent_id"):
    value = getpass.getpass("ElevenLabs " + label + ": ").strip()
    if not value:
        raise SystemExit("Empty field: " + label)
    fields.append({"type":"CONCEALED", "label":label, "value":value})
item = {"category":"SECURE_NOTE", "title":"ElevenLabs", "fields":fields}
subprocess.run(["op", "item", "create", "--vault", "SantaVoice", "-"],
               input=json.dumps(item), text=True, stdout=subprocess.DEVNULL, check=True)
'
```

- [ ] **1.6 — Check access without printing secrets.** Both commands must exit 0. For an existing vault with different references, use **Copy Secret Reference** on each field and substitute the exact references in the backend. Update the same item for key rotation; the next new conversation picks up the change.

```bash
op read 'op://SantaVoice/ElevenLabs/api_key' > /dev/null
op read 'op://SantaVoice/ElevenLabs/agent_id' > /dev/null
```

- [ ] **1.7 — Commit the non-secret setup.** From `Santa-s_Voice/`: `git add agent/prompt.txt agent/update_gift_brief.json README.md`, then `git commit -m "docs: configure Santa and the gift tool"`. Account access is only a blocker for the real call; local code and the catalog can proceed independently.

### Task 2: Issue a token from FastAPI

**Files:** Create `Santa-s_Voice/pyproject.toml`, `uv.lock`, `.gitignore`, empty `app/__init__.py`, `app/voice.py` and `app/main.py`.

**Interfaces:** Bodyless `POST /api/voice/session` → `{"token":"temporary-session-value"}` with `Cache-Control: no-store`. Only the private server knows the secret references. Use a fresh token for every call.

- [ ] **2.1 — Prepare Python in the backend repository.** Exclude `.venv/`, `__pycache__/`, `*.py[cod]` and `.env*` from Git. Run:

```bash
uv init --bare --name santa-voice --python 3.12
uv add fastapi 'pydantic>=2,<3' httpx uvicorn
```

- [ ] **2.2 — Implement `app/voice.py`.** The sync route runs in FastAPI's worker pool. Run `op read` once per field per new call, not per utterance. Never let a browser supply a reference or an agent ID. Map failures to short codes.

```python
from subprocess import DEVNULL, PIPE, TimeoutExpired, run
import httpx
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

NO_STORE = {"Cache-Control": "no-store"}

def read_field(ref: str) -> str:
    try:
        result = run(["op", "read", "--no-newline", ref], stdin=DEVNULL,
                     stdout=PIPE, stderr=DEVNULL, text=True, timeout=8)
    except (OSError, TimeoutExpired, UnicodeError):
        raise HTTPException(503, "vault_unavailable", headers=NO_STORE) from None
    value = result.stdout.strip()
    if result.returncode or not value or not value.isascii() or not value.isprintable():
        raise HTTPException(503, "vault_unavailable", headers=NO_STORE)
    return value

def session(request: Request) -> JSONResponse:
    if request.headers.get("origin") != "http://localhost:3000":
        raise HTTPException(403, "origin_denied", headers=NO_STORE)
    key = read_field("op://SantaVoice/ElevenLabs/api_key")
    agent = read_field("op://SantaVoice/ElevenLabs/agent_id")
    try:
        reply = httpx.get("https://api.elevenlabs.io/v1/convai/conversation/token",
                          params={"agent_id": agent}, headers={"xi-api-key": key},
                          timeout=5.0, follow_redirects=False)
        if reply.status_code == 429:
            raise HTTPException(429, "voice_busy", headers=NO_STORE)
        body = reply.json() if reply.status_code == 200 else None
        token = body.get("token") if isinstance(body, dict) else None
        if not isinstance(token, str) or not token.strip():
            raise HTTPException(502, "voice_unavailable", headers=NO_STORE)
    except httpx.TimeoutException:
        raise HTTPException(504, "voice_timeout", headers=NO_STORE) from None
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "voice_unavailable", headers=NO_STORE) from None
    return JSONResponse({"token": token}, headers=NO_STORE)
```

- [ ] **2.3 — Register the endpoint in `app/main.py`.** Bind only to loopback for this local demo. No provider key in Next.js or `.env` files.

```python
from fastapi import FastAPI
from app.voice import session

app = FastAPI(title="Santa's Voice")
app.post("/api/voice/session")(session)
```

- [ ] **2.4 — Commit.** Stage `.gitignore`, `pyproject.toml`, `uv.lock`, `app/__init__.py`, `app/main.py` and `app/voice.py`. Commit as `feat: issue private WebRTC tokens from 1Password`.

### Task 3: Match curated gifts

**Files:** Create `Santa-s_Voice/app/catalog.json` and `app/gifts.py`. Register `recommend` in `app/main.py`.

**Interfaces:** `POST /api/gifts` accepts `{"interests":["coffee"],"max_cents":2999,"avoid":[]}`. It returns `{status: "ok" | "no_matches" | "unsupported", gifts: Gift[]}`. Never forward the recipient, audio or transcript. The public gift contains `id`, `title`, `merchant`, `url`, `price_cents`, `checked_on`, `reason`. Only the catalog holds `interests` and `kinds`.

- [ ] **3.1 — Seed the catalog.** Use these product records, with USD cents and dates from merchant metadata checked during planning. Recheck the demo items' prices, availability and exact variants before showing them. Remove unavailable products. Do not perform retailer requests during a conversation.

```json
[
  {"id":"v60-02","title":"V60 Plastic Dripper 02, white","merchant":"Hario USA","url":"https://www.hario-usa.com/products/v60-plastic-coffee-dripper-02?variant=32782967144581","price_cents":1300,"checked_on":"2026-12-12","interests":["coffee"],"kinds":["dripper"],"reason":"A light, simple way to try pour-over coffee at home."},
  {"id":"v60-01","title":"V60 Ceramic Dripper 01, white","merchant":"Hario USA","url":"https://www.hario-usa.com/products/v60-ceramic-coffee-dripper-01?variant=32702516691077","price_cents":2750,"checked_on":"2026-12-12","interests":["coffee"],"kinds":["dripper"],"reason":"A small ceramic brewer for a one-cup morning ritual."},
  {"id":"decanter","title":"V60 Drip Coffee Decanter","merchant":"Hario USA","url":"https://www.hario-usa.com/products/v60-drip-decanter","price_cents":3050,"checked_on":"2026-12-12","interests":["coffee"],"kinds":["decanter","dripper"],"reason":"Brew and serve pour-over coffee in the same vessel."},
  {"id":"press","title":"AeroPress Original","merchant":"AeroPress","url":"https://aeropress.com/products/aeropress-coffee-maker","price_cents":3995,"checked_on":"2026-12-12","interests":["coffee"],"kinds":["brewer"],"reason":"Experiment with small batches of coffee."},
  {"id":"go","title":"AeroPress Go","merchant":"AeroPress","url":"https://aeropress.com/products/aeropress-go-travel-coffee-press","price_cents":4995,"checked_on":"2026-12-12","interests":["coffee","hiking"],"kinds":["brewer"],"reason":"Packs into its travel mug for coffee at camp."},
  {"id":"kraft","title":"Original Kraft Memo Books","merchant":"Field Notes","url":"https://fieldnotesbrand.com/products/original-kraft","price_cents":1295,"checked_on":"2026-12-12","interests":["journaling"],"kinds":["notebook"],"reason":"Pocket-sized pages for capturing thoughts on the go."},
  {"id":"parks","title":"National Parks Memo Books","merchant":"Field Notes","url":"https://fieldnotesbrand.com/products/national-parks","price_cents":1495,"checked_on":"2026-12-12","interests":["journaling","hiking"],"kinds":["notebook"],"reason":"Park illustrations make these a fitting place for trail notes."},
  {"id":"weeks","title":"56-Week Planner","merchant":"Field Notes","url":"https://fieldnotesbrand.com/products/56-week-planner","price_cents":1995,"checked_on":"2026-12-12","interests":["journaling"],"kinds":["planner"],"reason":"Weekly spreads give a writing habit structure."},
  {"id":"bottle","title":"32oz Wide Mouth Bottle","merchant":"Nalgene","url":"https://nalgene.com/product/32oz-wide-mouth-bottle/","price_cents":1699,"checked_on":"2026-12-12","interests":["hiking"],"kinds":["bottle"],"reason":"A wide opening makes this trail bottle easy to refill."}
]
```

- [ ] **3.2 — Validate and rank in `app/gifts.py`.** Pydantic `Query`: `extra="forbid"`, 1–8 normalized interests, 0–8 excluded tags, integer `max_cents >= 0`. Trim, lowercase and deduplicate tags. Use `Gift` for public fields and `Product(Gift)` with `interests: set[str]`, `kinds: set[str]`. At startup read the JSON relative to `__file__`. Reject duplicate IDs/URLs, blank copy, future check dates, nonpositive prices and links outside the four exact HTTPS merchant hosts and product paths above. Permit only the numeric Hario `variant` parameter. Use this ranking rule:

```python
def recommend(query: Query) -> dict:
    wanted, excluded = set(query.interests), set(query.avoid)
    supported = {"coffee", "journaling", "hiking", "dripper", "decanter",
                 "brewer", "notebook", "planner", "bottle"}
    if excluded - supported:
        return {"status": "unsupported", "gifts": []}
    picks = [p for p in CATALOG if p.price_cents <= query.max_cents
             and p.interests & wanted and not (p.interests | p.kinds) & excluded]
    picks.sort(key=lambda p: (-len(p.interests & wanted), p.price_cents, p.id))
    gifts = [p.model_dump(exclude={"interests", "kinds"}) for p in picks[:3]]
    return {"status": "ok" if gifts else "no_matches", "gifts": gifts}
```

- [ ] **3.3 — Import `recommend` from `app.gifts` and register `app.post("/api/gifts")(recommend)` in `app/main.py`.** Invalid requests return 422. Never pad a sparse result or override an exclusion. Stage the three files and commit `feat: recommend budget-matched gifts from the US catalog`.

### Task 4: Connect the browser to Santa

**Files:** Modify `sv_frontend/package.json`, `bun.lock` and `next.config.ts:3-15`. Create `app/gift-tool.ts` and `app/use-santa-call.ts`.

**Interfaces:** `createGiftTool(publish, ended)` returns `(input: unknown) => Promise<string>`. `useSantaCall()` exposes `phase`, `problem`, `muted`, `panel`, `start()`, `stop()`, `reset()`, `toggleMute()` and `level(): number`.

- [ ] **4.1 — Run `bun add @elevenlabs/client@1.42.0 zod@4.6.7` from `sv_frontend/`.** Add two explicit rewrites inside `nextConfig`; preserve existing cache, Tailwind and Turbopack options. No CORS wildcard or public secret variables.

```ts
async rewrites() {
  return [
    { source: "/api/voice/session", destination: "http://127.0.0.1:8000/api/voice/session" },
    { source: "/api/gifts", destination: "http://127.0.0.1:8000/api/gifts" },
  ];
},
```

- [ ] **4.2 — Define the tool contract in `app/gift-tool.ts`.** Derive the full and partial shapes from the same schema. Disallow arbitrary keys, especially URLs. Define `Gift` using the public Task 3 fields, check the merchant URL against the same allowlist, and enforce at most three results.

```ts
import { z } from "zod";
const tag = z.string().trim().min(1).max(40).toLowerCase();
const complete = z.strictObject({
  recipient: z.string().trim().min(1).max(60),
  interests: z.array(tag).min(1).max(8),
  max_cents: z.number().int().nonnegative(),
  avoid: z.array(tag).max(8),
});
type Brief = Partial<z.infer<typeof complete>>;
type Gift = { id: string; title: string; merchant: string; url: string;
  price_cents: number; checked_on: string; reason: string };
type Panel = { brief: Brief; gifts: Gift[]; status: "collecting" | "searching" |
  "ok" | "no_matches" | "unsupported" | "invalid" | "unavailable" };
```

- [ ] **4.3 — Handle the snapshot.** On each tool call abort the previous lookup, replace the brief and clear outdated cards. Parse `complete.partial()` first. Missing fields → return `{"status":"collecting","missing":["avoid"]}` with the actual missing keys; malformed fields → `invalid`. With all fields present send only the three search fields. Use a four-second timeout. Once validated, render the complete cards and give Santa a link-free summary of those same items:

```ts
const { interests, max_cents, avoid } = complete.parse(input);
const response = await fetch("/api/gifts", {
  method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ interests, max_cents, avoid }),
  signal: AbortSignal.any([ended, lookup.signal, AbortSignal.timeout(4000)]),
});
if (!response.ok) throw new Error("Gift search unavailable");
const result = resultSchema.parse(await response.json());
if (ended.aborted || lookup.signal.aborted) return '{"status":"superseded"}';
publish({ brief, ...result });
return JSON.stringify({ status: result.status, gifts: result.gifts.map(
  ({ title, price_cents, checked_on, reason }) => ({ title, price_cents, checked_on, reason })
) });
```

`lookup` is the current `AbortController`; `ended` is this call's abort signal; `brief` is the parsed partial snapshot. `resultSchema` validates `{status: "ok" | "no_matches" | "unsupported", gifts: Gift[]}`. Catch aborted stale requests as `superseded`. On any other lookup failure show `unavailable` and let Santa offer a retry. Never use `onMessage` transcript text as a product URL.

- [ ] **4.4 — Start voice from the call button.** In `app/use-santa-call.ts` guard duplicate starts with a ref. Create one abort controller per attempt. Request microphone permission, stop its temporary tracks, then request the token. Hold the returned SDK instance in a ref, not local storage.

```ts
const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
stream.getTracks().forEach((track) => track.stop());
if (ended.aborted) return;
const response = await fetch("/api/voice/session", {
  method: "POST", cache: "no-store",
  signal: AbortSignal.any([ended, AbortSignal.timeout(25000)]),
});
if (!response.ok) throw new Error(`voice:${response.status}`);
const { token } = await response.json();
const { Conversation } = await import("@elevenlabs/client");
if (ended.aborted) return;
const voice = await Conversation.startSession({
  conversationToken: token, connectionType: "webrtc", textOnly: false,
  clientTools: { update_gift_brief: createGiftTool(setPanel, ended) },
  onModeChange: ({ mode }) => { if (!ended.aborted) setPhase(mode); },
  onInterruption: () => { if (!ended.aborted) setPhase("listening"); },
  onDisconnect: () => { if (!ended.aborted) stop(); },
  onError: () => { if (!ended.aborted) stop("Santa couldn’t connect. Try again."); },
});
if (ended.aborted) await voice.endSession();
else voiceRef.current = voice;
```

- [ ] **4.5 — Own cleanup and retry.** Use React state setters `setPhase` and `setPanel` for status and insights. Set listening on connection unless already speaking. `toggleMute()` calls `voiceRef.current?.setMicMuted(next)`. `level()` reads `voiceRef.current?.getOutputVolume() ?? 0`. `stop(message?: string)` invalidates the attempt before closing its SDK instance, aborts lookups, drops the ref and clears mute. Invoke on cancel, end, page hide and unmount. Preserve completed gifts. Reset clears the panel. Show permission guidance for mic denial, 1Password guidance for 503, “Santa is busy” for 429 and retry for provider/network errors. Stage this task's files and commit `feat: connect Santa voice to the live shopping brief`.

### Task 5: Show the voice blob and gift bubbles

**Files:** Create `sv_frontend/app/santa-session.tsx`, `app/voice-blob.tsx` and `app/gift-panel.tsx`. Replace the starter in `app/page.tsx:1-69`, change `app/layout.tsx:15-18` metadata and style `app/globals.css`.

**Interfaces:** `SantaSession` calls `useSantaCall()` and renders `VoiceBlob({speaking, level})` and `GiftPanel({panel})`. Put `"use client"` on the session component. The server page renders `<SantaSession />`.

- [ ] **5.1 — Lay out the single screen.** Use a warm pale background, deep green text and one large red organic shape. The stage occupies two thirds of desktop width. Put status and controls below the blob. The other third is a scrollable “Santa’s notes” panel. Stack at 760px. Retain the existing fonts and Tailwind import.

```css
.workshop { min-height: 100dvh; display: grid; grid-template-columns: minmax(0, 2fr) minmax(21rem, 1fr); }
.voice-blob { width: min(72%, 42dvh, 26rem); aspect-ratio: 1;
  border-radius: 54% 46% 54% 46% / 46% 54% 46% 54%;
  background: radial-gradient(circle at 33% 24%, #ff8b7f, #ec2639 40%, #a60628 79%); }
.gift-panel { max-height: 100dvh; overflow-y: auto; overflow-wrap: anywhere; }
@media (max-width: 760px) {
  .workshop { grid-template-columns: minmax(0, 1fr); }
  .gift-panel { max-height: none; }
}
```

- [ ] **5.2 — Animate playback.** Inside a `useEffect` with `[speaking, level]`, hold a ref to the blob DOM node. Apply this loop only during Santa speech. Use a stable `level` callback, observe reduced-motion changes, and restore the resting style on cleanup. Avoid React state updates every frame.

```ts
if (!speaking || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
let frame = 0, smooth = 0;
const draw = () => {
  const volume = Math.max(0, Math.min(1, level()));
  smooth += (volume - smooth) * (volume > smooth ? 0.35 : 0.12);
  node.style.transform = `scale(${1 + 0.25 * smooth})`;
  const bend = 4 + smooth * 9;
  node.style.borderRadius = `${50 + bend}% ${50 - bend}% 54% 46% / 46% 54% ${50 - bend}% ${50 + bend}%`;
  frame = requestAnimationFrame(draw);
};
frame = requestAnimationFrame(draw);
return () => {
  cancelAnimationFrame(frame);
  node.style.transform = "";
  node.style.borderRadius = "";
};
```

- [ ] **5.3 — Wire controls.** Idle → **Talk to Santa** and a microphone/ElevenLabs disclosure. Permission or connecting → **Cancel**. Speaking/listening → **Mute** or **Unmute** and **End call**. Error → **Try again**. Ended → **Start over**. Use real buttons, visible focus and a text status independent of the animation.
- [ ] **5.4 — Render insights as text bubbles.** Show recipient, likes, USD ceiling and exclusions as known. Use `aria-live="polite"` for updates. Separate “Checking the gift list…”, “Nothing fits yet”, “We can’t verify that restriction” and retry messages. Each gift gets a title, concrete reason, price, check date and safe new-tab link. Render text as normal React children.

```tsx
<article key={gift.id}>
  <h3>{gift.title}</h3>
  <p>{gift.reason}</p>
  <p>{new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" })
    .format(gift.price_cents / 100)} · Checked {gift.checked_on}</p>
  <a href={gift.url} target="_blank" rel="noopener noreferrer">View at {gift.merchant} ↗</a>
</article>
```

- [ ] **5.5 — Commit** the six UI files as `feat: show Santa’s playback and gift insights side by side`.

### Task 6: Run the local demo

**Files:** Finish `Santa-s_Voice/README.md` and replace the boilerplate in `sv_frontend/README.md` with the appropriate commands below.

**Interfaces:** `http://localhost:3000` is the browser entry point. The Next.js rewrites reach FastAPI at `http://127.0.0.1:8000`. Audio flows directly between the browser and ElevenLabs.

- [ ] **6.1 — Start the backend in terminal A from `Santa-s_Voice/`.** Expect Uvicorn to load the validated catalog and report startup complete.

```bash
uv sync --locked
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- [ ] **6.2 — Build and run in terminal B from `sv_frontend/`.** Use the existing scripts. Expect a successful Next.js build and a local page.

```bash
bun install --frozen-lockfile
bun run build
bun run start --hostname 127.0.0.1 --port 3000
```

- [ ] **6.3 — Give one live walkthrough.** Unlock 1Password, open `http://localhost:3000`, click **Talk to Santa** and allow the microphone. Use the coffee script at the top. Listen for a spoken recommendation that matches the panel, interrupt to lower the budget, open the ceramic dripper and end the call. Confirm the mic indicator disappears while the links remain. Stop both processes with Ctrl+C when done.
- [ ] **6.4 — Commit each README in its own repository.** Record whether the real conversation was demonstrated. A successful build alone does not prove microphone permission, voice selection or provider credentials.

**If the demo stalls:** No voice → check the two non-printing `op read` commands, correct agent ID, published agent and credits. Voice but no cards → verify the exact client tool name, **Wait for response**, and that `avoid` was answered. No `/api/gifts` response → verify both local ports and the rewrite. Motionless blob → check speaking mode, output level and reduced-motion preference.

## Primary references

- ElevenLabs: [JavaScript SDK](https://elevenlabs.io/docs/eleven-agents/libraries/java-script), [WebRTC token endpoint](https://elevenlabs.io/docs/api-reference/conversations/get-webrtc-token), [client tools](https://elevenlabs.io/docs/eleven-agents/customization/tools/client-tools), [tool configuration](https://elevenlabs.io/docs/api-reference/tools/create), [retention](https://elevenlabs.io/docs/eleven-agents/customization/privacy/retention).
- 1Password: [create an item from stdin](https://www.1password.dev/cli/item-create), [secret references](https://www.1password.dev/cli/secret-references), [desktop integration](https://www.1password.dev/cli/app-integration).
