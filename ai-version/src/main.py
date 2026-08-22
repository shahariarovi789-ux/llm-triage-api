# AI-generated version for Stage 7 AI Rematch
import json
import os
from fastapi import FastAPI, HTTPException
from openai import OpenAI
from pydantic import BaseModel

app = FastAPI(title="AI Generated LLM Triage")
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY", "dummy"))


class TriageIn(BaseModel):
    text: str


@app.post("/triage")
def triage(payload: TriageIn):
    # AI often leaves the 10-minute default timeout, does not validate string bounds,
    # does not implement a repair retry loop, and returns raw model text or raises 500
    try:
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "Classify the support ticket into JSON: category, urgency, reason."},
                {"role": "user", "content": payload.text}
            ]
        )
        raw_text = response.choices[0].message.content
        return json.loads(raw_text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
