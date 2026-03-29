from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import json
import re
from datetime import datetime
from difflib import get_close_matches
from groq import Groq
import os

# 🔑 API Key
os.environ["GROQ_API_KEY"] = "PASTE_YOUR_KEY"
client = Groq(api_key=os.environ["GROQ_API_KEY"])

app = FastAPI()

class DeedRequest(BaseModel):
    raw_text: str


# ---------------- LLM ----------------
def safe_json_load(content):
    try:
        return json.loads(content)
    except:
        match = re.search(r"\{.*\}", content, re.DOTALL)
        if match:
            return json.loads(match.group())
        raise ValueError("Invalid JSON from LLM")


def validate_schema(deed):
    required = ["doc_id","county","state","date_signed","date_recorded",
                "grantor","grantee","amount_numeric","amount_text","apn","status"]

    for field in required:
        if field not in deed:
            raise ValueError(f"Missing field: {field}")


def parse_deed_with_llm(raw_text):
    prompt = f"""
Extract structured JSON.

Return ONLY JSON.

Text:
{raw_text}
"""

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[{"role": "user", "content": prompt}],
        temperature=0
    )

    deed = safe_json_load(response.choices[0].message.content)
    validate_schema(deed)
    return deed


# ---------------- UTILS ----------------
def normalize_county(county_name, counties):
    names = [c["name"] for c in counties]
    match = get_close_matches(county_name, names, n=1, cutoff=0.5)
    return match[0] if match else None


def text_to_number(text):
    mapping = {"million":1_000_000,"thousand":1_000,"hundred":100}
    numbers = {"one":1,"two":2,"three":3,"four":4,"five":5,
               "six":6,"seven":7,"eight":8,"nine":9,"ten":10}

    words = text.lower().replace("dollars","").split()
    total, current = 0, 0

    for word in words:
        if word in numbers:
            current += numbers[word]
        elif word in mapping:
            current *= mapping[word]
            total += current
            current = 0

    return total + current


# ---------------- ENRICH ----------------
def enrich_deed(deed):
    with open("counties.json", "r") as f:
        counties = json.load(f)

    normalized = normalize_county(deed["county"], counties)

    tax_rate = next(c["tax_rate"] for c in counties if c["name"] == normalized)

    deed["normalized_county"] = normalized
    deed["tax_rate"] = tax_rate
    deed["estimated_tax"] = deed["amount_numeric"] * tax_rate

    return deed


# ---------------- VALIDATION ----------------
def validate_deed(deed):
    signed = datetime.fromisoformat(deed["date_signed"])
    recorded = datetime.fromisoformat(deed["date_recorded"])

    if recorded < signed:
        raise ValueError("LOGIC ERROR: Recorded before Signed")

    if "$" in deed["amount_text"]:
        raise ValueError("Invalid amount_text: expected words")

    numeric = float(deed["amount_numeric"])
    text_val = text_to_number(deed["amount_text"])

    if abs(numeric - text_val) > 1:
        raise ValueError("MONEY MISMATCH")


# ---------------- API ----------------
@app.post("/validate-deed")
def validate_api(request: DeedRequest):
    try:
        deed = parse_deed_with_llm(request.raw_text)
        deed = enrich_deed(deed)
        validate_deed(deed)

        return {"status": "VALID", "data": deed}

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))