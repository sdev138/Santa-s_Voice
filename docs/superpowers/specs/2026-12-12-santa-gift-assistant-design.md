# Santa's Voice — gift assistant design

**Date:** 2026-12-12 · **Audience:** a shopper choosing a gift for one person · **Release:** local, English, US

## What a successful call feels like

The shopper clicks **Talk to Santa** and hears “Ho ho ho! Who are we shopping for today?” A large red blob grows and shrinks with Santa's actual voice. As the shopper answers, the right pane fills with short, readable observations. Santa explains a few specific gifts, and the shopper can open those same products without searching for them.

Example: “My sister likes coffee. Fifty dollars tops.” Santa asks what to avoid. “Nothing in particular.” The panel shows up to three coffee gifts. “Actually, keep it under thirty dollars” changes the cap to $29.99 and removes the more expensive picks. Ending the call leaves the links on screen. Starting over clears the list.

### Decisions and limits

- Use the existing `sv_frontend/` Next.js App Router project and the sibling `Santa-s_Voice/` repository for Python FastAPI and shared documentation. These are separate Git repositories.
- English voice, US product pages, USD, one recipient per call. Show up to three hand-checked products. Prices are snapshots before tax and shipping.
- Connect the browser directly to a private ElevenLabs agent over WebRTC. Resolve the ElevenLabs key and agent ID with 1Password CLI on every new call.
- Keep the right pane read-only. Keep the brief and results in tab memory until reset or refresh. No accounts, database, checkout, live shopping API, or stored call history in this release.

## Responsibilities and data flow

1. **Next.js** serves a static page shell with an interactive client component. Explain microphone use and ElevenLabs processing before requesting access. Request permission only on an explicit click. Stop the permission-check stream immediately; the SDK owns the actual call.
2. **FastAPI** receives `POST /api/voice/session` through a Next.js rewrite. It reads two fixed `op://` references using `op read`, then calls `GET https://api.elevenlabs.io/v1/convai/conversation/token` with the configured `agent_id` and the key in `xi-api-key`. It returns only `{"token":"…"}` with `Cache-Control: no-store`. Neither credentials nor raw provider errors reach the browser.
3. **ElevenLabs** handles listening, turn-taking, reasoning, interruption, and Santa speech. The browser passes the new `conversationToken` to the ElevenLabs JavaScript SDK. Audio never passes through FastAPI. Do not reuse tokens, log them or persist them.
4. **One blocking client tool**, `update_gift_brief`, sends the browser a full snapshot after each answer or correction. This avoids extracting facts from partial transcripts or asking another model to interpret the conversation. The browser updates the insight bubbles immediately. Once complete, it posts only interests, exclusions and budget to `POST /api/gifts`.
5. **FastAPI** filters a local catalog and returns validated cards. The browser renders those cards and returns their titles, prices, dates and reasons to Santa as a JSON string. Santa speaks only from that tool result. URLs come exclusively from the catalog and stay out of spoken output.
6. **End or disconnect** invalidates pending work and releases the call, audio and animation resources. The last completed list stays readable. A new call starts with an empty brief and a fresh token.

The public catalog lookup is safe for a browser to initiate. The tool is a presentation mechanism, never proof of identity or authorization. This avoids a public webhook or tunnel to a development laptop.

## Contracts and decisions

### Agent and browser

Choose an English, warm, jolly, lower-register voice eligible for ElevenAgents, audition it with the greeting and a product name, and attach it to the private agent. Use a tool-capable conversational model. Enable interruption and **Wait for response** for `update_gift_brief`. Disable unnecessary recording, configure the shortest available retention for audio and transcripts, and disclose the actual provider settings. App memory and provider retention are independent.

The tool input is a replacement, never a patch. Omit unknown keys; keep every known value on the next call. The input fields are:

- `recipient`: short descriptive relationship, e.g. `"sister"`, never a full name or contact detail.
- `interests`: one or more short tags. Initial catalog interests: `coffee`, `journaling`, `hiking`. Keep unrelated interests literal; do not force an unrelated match.
- `max_cents`: inclusive integer USD ceiling. “Up to $30” is `3000`; “under $30” is `2999`. Clarify vague or non-USD budgets.
- `avoid`: exclusion tags, or `[]` after the shopper explicitly says none. Omit this field until known. A constraint the catalog cannot verify must prompt clarification.

Ask one missing question at a time. Accept multiple facts in one answer. Never prompt for information already provided. Once complete, replace old cards with a searching state. Abort superseded requests and ignore late results from earlier revisions or calls. Invalid data, missing facts, unsupported constraints, no matches and service failures have distinct outcomes. Do not invent prices, links, availability, shipping or alternatives.

### Catalog and API

`POST /api/gifts` accepts, for example, `{"interests":["coffee"],"max_cents":2999,"avoid":[]}`. The response has `status` (`ok`, `no_matches` or `unsupported`) and `gifts`. Each gift contains `id`, `title`, `merchant`, `url`, `price_cents`, `checked_on` (ISO date), and `reason`. Display USD with `Intl.NumberFormat`. Reject malformed input with 422. Requests are independent; the server stores no shopper profile.

Start with nine products across three interests, covering several price points. Validate unique IDs and URLs, positive integer prices, dates, complete copy, and exact trusted HTTPS merchant hosts and product paths at startup. Each row has interest and exclusion tags and a concrete reason it fits. Exclusions may name an interest or product type (`dripper`, `decanter`, `brewer`, `notebook`, `planner`, `bottle`). Do not infer allergen, material, medical or safety properties. Return `unsupported` for unrecognized exclusions. Exclude above-budget and excluded items; require an interest match. Rank by number of distinct matched interests descending, price ascending, then ID ascending. Return at most three; never pad with unrelated items.

Recheck product, variant, US availability, checkout destination, price and date manually before demo day. Remove broken or unavailable entries. Treat every displayed price as last checked; the retailer is authoritative.

## Interaction and recovery

- Desktop: about two thirds for the red blob, call status and controls, one third for the scrollable insights panel. On narrow screens stack controls and blob above the panel. Use text and keyboard-accessible controls, visible focus, and a polite live region for changes.
- `idle → requesting microphone → connecting → listening ⇄ speaking → ended`. Allow cancellation during setup, mute/unmute while connected, explicit retry after errors and reset after a call. Disable duplicate starts. Interruption returns the blob to rest. Ignore events from an ended call.
- During speech, sample `getOutputVolume()` using `requestAnimationFrame`, clamp to 0–1 and smooth changes. Animate scale and silhouette without triggering per-frame React renders. At rest, during listening and with reduced motion, keep a stable shape with a text status.
- Denied microphone: explain how to grant permission and retry. Locked vault, missing CLI or timeout: return a sanitized 503. Provider rejection or malformed response: 502; busy: 429; upstream timeout: 504. Keep gift errors recoverable inside the call. When a brief changes, never leave invalid old suggestions on screen.
- Local only: bind both processes to loopback. Next.js proxies two explicit paths to FastAPI. Check the browser origin before minting a token. This is not end-user authentication. Public exposure requires an authenticated, rate-limited token endpoint, HTTPS, an unattended vault identity, and a reviewed usage budget.

## Verification criteria

1. Automated backend tests use a fake CLI and fake ElevenLabs responses. Consecutive calls read rotated credentials. Failure paths expose no raw values. Catalog tests cover filtering, tie-breaking, limits, strict ceilings and unsupported constraints.
2. Browser-side tests use fake audio and tool events. Verify permission denial, rapid starts, mute, interruption, cancellation, out-of-order responses, link safety, reduced motion and cleanup. Test the real Next.js rewrite against local FastAPI.
3. One local, user-initiated live call checks Santa's sound, red blob synchronization, questions, revised budget, no-match recovery and direct links. Stop both servers afterward. External credentials and credits are required for this live check only.
4. Pass backend tests, frontend tests, type checking, lint and production build. Inspect the browser network and logs for credential isolation. No audio, transcripts, credentials or session tokens in application logs or durable browser storage.

## References

- ElevenLabs [JavaScript SDK](https://elevenlabs.io/docs/eleven-agents/libraries/java-script), [WebRTC token](https://elevenlabs.io/docs/api-reference/conversations/get-webrtc-token), [client tools](https://elevenlabs.io/docs/eleven-agents/customization/tools/client-tools), [retention](https://elevenlabs.io/docs/eleven-agents/customization/privacy/retention).
- 1Password [CLI item creation](https://www.1password.dev/cli/item-create) and [secret references](https://www.1password.dev/cli/secret-references).
- Next.js local guides under `sv_frontend/node_modules/next/dist/docs/app/`: `getting-started/server-and-client-components.md`, `guides/environment-variables.md`, `api-reference/config/next-config-js/rewrites.md`.
