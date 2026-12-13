from fastapi import FastAPI

from app.gifts import recommend
from app.voice import session

app = FastAPI(title="Santa's Voice")
app.post("/api/voice/session")(session)
app.post("/api/gifts")(recommend)
