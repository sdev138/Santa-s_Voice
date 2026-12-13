import os
import subprocess

import httpx
from dotenv import dotenv_values
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

NO_STORE = {"Cache-Control": "no-store"}
TOKEN_URL = "https://api.elevenlabs.io/v1/convai/conversation/token"


def credential(value: str | None, error_code: str) -> str:
    value = (value or "").strip()
    if not value or not value.isascii() or not value.isprintable():
        raise HTTPException(503, error_code, headers=NO_STORE)
    return value


def read_field(ref: str) -> str:
    try:
        result = subprocess.run(
            ["op", "read", "--no-newline", ref],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=8,
            check=True,
        )
    except (OSError, subprocess.SubprocessError, UnicodeError):
        raise HTTPException(503, "vault_unavailable", headers=NO_STORE) from None
    return credential(result.stdout, "vault_unavailable")


def session_credentials() -> tuple[str, str]:
    demo_path = os.environ.get("SANTA_DEMO_ENV_FILE")
    if demo_path is None:
        return (
            read_field("op://SantaVoice/ElevenLabs/api_key"),
            read_field("op://SantaVoice/ElevenLabs/agent_id"),
        )

    try:
        with open(demo_path, encoding="utf-8") as stream:
            key = dotenv_values(stream=stream, interpolate=False).get("ELEVEN_LABS_API")
    except (OSError, UnicodeError):
        raise HTTPException(503, "demo_credentials_unavailable", headers=NO_STORE) from None
    return (
        credential(key, "demo_credentials_unavailable"),
        credential(os.environ.get("ELEVENLABS_AGENT_ID"), "demo_credentials_unavailable"),
    )


def session(request: Request) -> JSONResponse:
    if request.headers.get("origin") != "http://localhost:3000":
        raise HTTPException(403, "origin_denied", headers=NO_STORE)
    key, agent = session_credentials()
    try:
        reply = httpx.get(
            TOKEN_URL,
            params={"agent_id": agent},
            headers={"xi-api-key": key},
            timeout=5.0,
            follow_redirects=False,
        )
        if reply.status_code == 429:
            raise HTTPException(429, "voice_busy", headers=NO_STORE)
        body = reply.json() if reply.status_code == 200 else None
    except httpx.TimeoutException:
        raise HTTPException(504, "voice_timeout", headers=NO_STORE) from None
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "voice_unavailable", headers=NO_STORE) from None

    token = body.get("token") if isinstance(body, dict) else None
    if not isinstance(token, str) or not token.strip():
        raise HTTPException(502, "voice_unavailable", headers=NO_STORE)
    return JSONResponse({"token": token}, headers=NO_STORE)
