"""Замер: страница поста, когда сервис комментариев деградирует. docker compose run --rm load /load/bench.py"""

import asyncio
import math
import random
import time
from collections import Counter

import httpx

WEB, EDGE, API, COMMENTS = "http://web:3000", "http://nginx", "http://api:8000", "http://comments:8000"
SECONDS = 10


def page(kind: str, n: int) -> str:
    return f"/{kind}/00000000-0000-0000-0000-{n:012x}"


async def run(name: str, base: str, kind: str, rps: int, posts) -> None:
    """Открытая нагрузка: новые гости приходят с постоянной частотой, даже если прежние ещё ждут."""
    times, seen = [], Counter()
    async with httpx.AsyncClient(
        base_url=base, headers={"Host": "localhost"}, timeout=30, limits=httpx.Limits(max_connections=None)
    ) as c, httpx.AsyncClient() as inner:
        before = (await inner.get(f"{COMMENTS}/stats")).json()["requests"]

        async def guest(n: int) -> None:
            t = time.perf_counter()
            try:
                r = await c.get(page(kind, n))
                seen[r.status_code] += 1
                for s in ("fresh", "stale", "unavailable"):
                    seen[s] += f'data-comments="{s}"' in r.text
            except httpx.HTTPError as e:
                seen[type(e).__name__] += 1
            times.append(time.perf_counter() - t)

        t0, tasks = time.perf_counter(), []
        for i in range(rps * SECONDS):
            await asyncio.sleep(max(0, t0 + i / rps - time.perf_counter()))
            tasks.append(asyncio.create_task(guest(posts(i))))
        await asyncio.gather(*tasks)
        calls = (await inner.get(f"{COMMENTS}/stats")).json()["requests"] - before
    times.sort()
    q = lambda p: round(times[math.ceil(p * len(times)) - 1] * 1000)  # noqa: E731
    print(
        f"{name:<58} p50 {q(.5):>6}  p95 {q(.95):>6}  p99 {q(.99):>6}  max {q(1):>6} мс | "
        f"запросов {len(times)}, к комментариям {calls} | {dict((k, v) for k, v in seen.items() if v)}",
        flush=True,
    )


async def control(mode: str, reset: bool = False) -> None:
    async with httpx.AsyncClient() as c:
        await c.post(f"{COMMENTS}/control/{mode}")
        if reset:
            await c.post(f"{API}/control/reset")


async def main() -> None:
    first = random.randrange(1, 3000)
    known, new = (lambda i: first + i), (lambda i: first + 800 + i)
    await control("normal", reset=True)
    print("Каждая страница рендерится заново, мимо кэша nginx, 40 в секунду")
    await run("1. Обычный режим, с защитой", WEB, "p", 40, known)
    await run("2. Обычный режим, без защиты", WEB, "naive", 40, known)
    await asyncio.sleep(6)  # запасные копии комментариев должны устареть (15 с)
    await control("slow")
    await run("3. Деградация, с защитой, посты уже открывали", WEB, "p", 40, known)
    await control("slow", reset=True)
    await run("4. Деградация, с защитой, посты открывают впервые", WEB, "p", 40, new)
    await run("5. Деградация, без защиты", WEB, "naive", 40, known)
    print("Как видят гости: через nginx, 50 популярных постов, 300 в секунду")
    await control("slow", reset=True)
    await run("6. Деградация, с защитой и кэшем nginx", EDGE, "p", 300, lambda i: first + 1700 + i % 50)
    await control("normal")


asyncio.run(main())
