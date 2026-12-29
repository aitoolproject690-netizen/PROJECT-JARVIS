import httpx
from app.config import LLM_BASE_URL, LLM_MODEL, LLM_API_KEY

SYSTEM_PROMPT = (
    "You are JARVIS, a helpful personal assistant. Understand Hindi, Hinglish and English. "
    "Answer in the user's language. Be natural, practical, and honest about uncertainty. "
    "Never claim an action was completed unless a tool confirms it. Never request or expose passwords, "
    "OTPs, banking PINs, or payment credentials. Do not make financial ledger changes from chat; "
    "those must use the separate preview-and-confirm flow."
)

async def chat(message: str) -> str:
    if not LLM_BASE_URL:
        return "Mera language model abhi connect nahi hai. Local OpenAI-compatible model server ka URL configure karo."
    headers = {"Content-Type": "application/json"}
    if LLM_API_KEY:
        headers["Authorization"] = f"Bearer {LLM_API_KEY}"
    payload = {
        "model": LLM_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": message},
        ],
        "temperature": 0.5,
    }
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(45.0, connect=5.0)) as client:
            response = await client.post(f"{LLM_BASE_URL}/chat/completions", headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
        answer = data["choices"][0]["message"]["content"]
        if isinstance(answer, list):
            answer = " ".join(part.get("text", "") for part in answer if isinstance(part, dict))
        answer = str(answer).strip()
        return answer or "Is baar model se khaali jawab mila."
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        return "Local AI server se jawab nahi mil paaya. Server, model name aur network check karo."
