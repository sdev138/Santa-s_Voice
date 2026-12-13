from fastapi import FastAPI

from app.voice import session

app = FastAPI(title="Santa's Voice")
app.post("/api/voice/session")(session)
