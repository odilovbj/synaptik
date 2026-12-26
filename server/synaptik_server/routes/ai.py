"""The AI assistant. The key stays on the server. Every request is counted before it is sent."""
from typing import Literal
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from ..core import Core

URLS = {"anthropic": "https://api.anthropic.com/v1/messages", "openai": "https://api.openai.com/v1/chat/completions"}
RULES = "You help inside Synaptik, a neuroscience learning and research tool. Never invent papers, DOIs, quotations or data. Say when you are not sure. Your text is an interpretation and not evidence. Never give personal medical advice, a diagnosis or a treatment recommendation; suggest a doctor instead."


class Turn(BaseModel): role: Literal["user", "assistant"]; content: str = Field(min_length=1, max_length=60_000)
class Ask(BaseModel): prompt: str | None = Field(default=None, min_length=1, max_length=60_000); messages: list[Turn] | None = Field(default=None, max_length=40); web: bool = False


def key(core: Core) -> str:
    return core.secret("ai_key") or core.s.ai_key


def ready(core: Core) -> bool:
    v = core.settings()
    return bool(v["features"]["ai"] and v["ai"]["model"] and (key(core) or (v["ai"]["provider"] == "openai" and v["ai"]["url"])))


def send(core: Core, messages: list[dict], most: int | None = None) -> dict:
    """Speaks to Anthropic, or to any service with the same interface as OpenAI's chat completions, also one on your own computer."""
    v, k = core.settings()["ai"], key(core)
    url, most = v["url"] or URLS[v["provider"]], most or int(v["max_tokens"])
    if v["provider"] == "anthropic":
        head, body = {"x-api-key": k, "anthropic-version": "2023-06-01"}, {"model": v["model"], "max_tokens": most, "system": RULES, "messages": messages}
    else:
        head, body = {"authorization": f"Bearer {k}"} if k else {}, {"model": v["model"], "max_tokens": most, "messages": [{"role": "system", "content": RULES}, *messages]}
    r = core.web.post(url, timeout=120, headers=head, json=body)
    if r.status_code != 200:
        raise ValueError(f"status {r.status_code}")
    j = r.json(); use = j.get("usage") or {}
    if v["provider"] == "anthropic":
        text, a, b = "".join(x.get("text", "") for x in j.get("content", []) if x.get("type") == "text"), use.get("input_tokens", 0), use.get("output_tokens", 0)
    else:
        text, a, b = (j.get("choices") or [{}])[0].get("message", {}).get("content") or "", use.get("prompt_tokens", 0), use.get("completion_tokens", 0)
    return {"text": text, "in": int(a), "out": int(b), "model": j.get("model", v["model"])}


def routes(core: Core) -> APIRouter:
    r, User = APIRouter(prefix="/api", tags=["AI"]), core.User

    @r.post("/ai")
    def ask(b: Ask, u: User):
        if not ready(core):
            raise HTTPException(503, "AI is not set up on this server.")
        core.verified(u)
        v = core.settings()["ai"]
        turns = [t.model_dump() for t in b.messages] if b.messages else [{"role": "user", "content": b.prompt or ""}]
        if not turns[-1]["content"].strip() or turns[-1]["role"] != "user" or sum(len(t["content"]) for t in turns) > 120_000:
            raise HTTPException(422, "Write a question first, or start a new conversation.")
        while turns and turns[0]["role"] != "user":
            turns.pop(0)
        core.limit("ai:" + str(u["id"]), int(v["per_minute"]), 1)
        with core.db() as c:
            if c.execute("select coalesce(sum(tokens), 0) as n from ai_use where day >= date_trunc('month', current_date)").fetchone()["n"] >= v["monthly_tokens"]:
                raise HTTPException(429, "This server has reached its AI limit for the month.")
            own = c.execute("select ai_daily from users where id = %s", (u["id"],)).fetchone()["ai_daily"]
            most = int(v["daily_per_user"] if own is None else own)
            x = c.execute("insert into ai_use (day, user_id, requests) values (current_date, %s, 1) on conflict (day, user_id) do update set requests = ai_use.requests + 1 where ai_use.requests < %s returning requests", (u["id"], most)).fetchone() if most > 0 else None
            if not x:
                raise HTTPException(429, f"You have used today's {most} AI requests on this server.")
        try:
            a = send(core, turns)
        except (httpx.HTTPError, ValueError) as e:
            core.error("ai", f"The AI service did not answer ({type(e).__name__}{', ' + str(e) if isinstance(e, ValueError) else ''})")
            with core.db() as c:
                c.execute("update ai_use set errors = errors + 1, requests = greatest(requests - 1, 0) where day = current_date and user_id = %s", (u["id"],))
            raise HTTPException(502, "The AI service did not answer. Everything else in Synaptik works. Try again later.")
        cost = (a["in"] * float(v["price_in"] or 0) + a["out"] * float(v["price_out"] or 0)) / 1e6
        with core.db() as c:
            c.execute("update ai_use set tokens = tokens + %s, tokens_in = tokens_in + %s, tokens_out = tokens_out + %s, cost = cost + %s where day = current_date and user_id = %s", (a["in"] + a["out"], a["in"], a["out"], cost, u["id"]))
        return {"text": a["text"], "sources": [], "model": a["model"], "left": most - x["requests"]}

    @r.get("/ai/use")
    def use(u: User):
        with core.db() as c:
            x = c.execute("select coalesce(sum(requests) filter (where day = current_date), 0)::int as today, coalesce(sum(tokens) filter (where day >= date_trunc('month', current_date)), 0)::int as month_tokens from ai_use where user_id = %s", (u["id"],)).fetchone()
            own = c.execute("select ai_daily from users where id = %s", (u["id"],)).fetchone()["ai_daily"]
        return {"on": ready(core), "today": x["today"], "daily": core.settings()["ai"]["daily_per_user"] if own is None else own, "month_tokens": x["month_tokens"]}
    return r
