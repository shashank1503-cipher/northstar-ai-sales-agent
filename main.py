from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

import agent

app = FastAPI(title="Northstar Homes AI Sales Agent")


class Msg(BaseModel):
    session_id: str
    message: str


@app.get("/")
def index():
    return FileResponse("static/index.html")


@app.post("/chat")
def chat(m: Msg):
    return {"reply": agent.reply(m.session_id, m.message)}


@app.post("/end/{session_id}")
def end(session_id: str):
    return agent.analytics(session_id)
