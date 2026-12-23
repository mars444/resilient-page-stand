"""Внутренний сервис комментариев. Умеет изображать обычный режим и деградацию в час пик."""

import asyncio
import math
import random

from fastapi import FastAPI

app = FastAPI()

# (медиана, p95) времени ответа в секундах. Распределение логнормальное, как у живых сервисов
MODES = {"normal": (0.08, 0.16), "slow": (1.0, 3.0), "stuck": (10.0, 10.1)}
state = {"mode": "normal", "requests": 0}


@app.get("/posts/{post_id}/comments")
async def comments(post_id: str, limit: int = 20):
    state["requests"] += 1
    median, p95 = MODES[state["mode"]]
    await asyncio.sleep(random.lognormvariate(math.log(median), math.log(p95 / median) / 1.645))
    return [{"id": i, "author": f"Читатель {i}", "text": f"Комментарий {i}"} for i in range(1, limit + 1)]


@app.post("/control/{mode}")
async def control(mode: str):
    """Переключить режим и обнулить счётчик запросов."""
    MODES[mode]
    state.update(mode=mode, requests=0)
    return state


@app.get("/stats")
async def stats():
    return state
