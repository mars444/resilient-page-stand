"""Проверяет обещания из решения на живом стенде: docker compose run --rm load /load/check.py"""

import asyncio
import re
import sys
import time

import httpx

EDGE, API, COMMENTS, HOST = "http://nginx", "http://api:8000", "http://comments:8000", {"Host": "localhost"}
start = 1000 + int(time.time()) % 3900  # каждый запуск берёт холодные страницы
ids = (f"00000000-0000-0000-0000-{n:012x}" for n in range(start, 5000))
failed = 0


def check(name: str, ok: bool, detail="") -> None:
    global failed
    failed += not ok
    print("OK  " if ok else "СБОЙ", name, "" if ok else f"– получено: {detail}")


async def main() -> None:
    async with httpx.AsyncClient(base_url=EDGE, headers=HOST, timeout=5) as c, httpx.AsyncClient(timeout=5) as inner:
        await inner.post(f"{COMMENTS}/control/normal")

        p = f"/p/{next(ids)}"
        a, b = await c.get(p), await c.get(p + "?utm_source=x&fbclid=y", headers={"Cookie": "uid=secret"})
        check("метки в адресе и кука не создают новую копию", b.headers["x-cache"] == "HIT", b.headers["x-cache"])
        check("гость и авторизованный получают одинаковый HTML", a.text == b.text)

        rsc = await c.get(p + "?_rsc", headers={"RSC": "1"})
        wrong = await c.get(p + "?_rsc=guess", headers={"RSC": "1"})
        check("Next не принимает выдуманный _rsc", wrong.status_code == 307, wrong.status_code)
        again = await c.get(p)
        check(
            "данные RSC и HTML лежат в кэше отдельно",
            "x-component" in rsc.headers["content-type"] and "text/html" in again.headers["content-type"],
            (rsc.headers["content-type"], again.headers["content-type"]),
        )
        plain = await c.get(p, headers={"Accept-Encoding": "identity"})
        zipped = await c.get(p, headers={"Accept-Encoding": "gzip"})
        check(
            "сжатие зависит от клиента, а не от того, кто пришёл первым",
            "content-encoding" not in plain.headers and zipped.headers.get("content-encoding") == "gzip",
        )

        cold = f"/p/{next(ids)}"
        before = (await inner.get(f"{COMMENTS}/stats")).json()["requests"]
        burst = await asyncio.gather(*(c.get(cold) for _ in range(50)))
        after = (await inner.get(f"{COMMENTS}/stats")).json()["requests"]
        miss = sum(r.headers["x-cache"] == "MISS" for r in burst)
        check("50 гостей на холодной странице – один рендер", (miss, after - before) == (1, 1), (miss, after - before))

        pid = next(ids)
        alive = await c.get(f"/p/{pid}")
        await inner.delete(f"{API}/api/v1/posts/{pid}")
        gone = await c.get(f"/p/{pid}")
        check("удалённый пост пропадает сразу", (alive.status_code, gone.status_code) == (200, 404), gone.status_code)
        check("ответ 404 тоже отдаётся из кэша", gone.headers["x-cache"] == "HIT", gone.headers["x-cache"])
        fake = await c.get(p, headers={"X-Refresh-Key": "guess"})
        check("чужой ключ кэш не сбрасывает", fake.headers["x-cache"] == "HIT", fake.headers["x-cache"])

        path = f"/api/v1/posts/{next(ids)}/comments"
        outside = await c.get(path, headers={"X-Deadline-Ms": "1"})
        inside = await inner.get(f"{API}/api/v1/posts/{next(ids)}/comments", headers={"X-Deadline-Ms": "1"})
        check("X-Deadline-Ms снаружи не действует", outside.json()["status"] == "fresh", outside.json()["status"])
        check("X-Deadline-Ms внутри сети действует", inside.json()["status"] == "unavailable", inside.json()["status"])

        sub, js, form = "/api/v1/subscriptions/authors/7", {"Accept": "application/json"}, {"Accept": "text/html"}
        me = {"Cookie": "uid=check"}
        r = await c.post(sub, data={"want": "on"}, headers=js)
        check("подписка без входа из скрипта – 401", r.status_code == 401, r.status_code)
        r = await c.post(sub, data={"want": "on"}, headers=form)
        check("подписка без входа из формы – на страницу входа", r.status_code == 303 and "login" in r.headers["location"])
        for _ in range(2):
            r = await c.post(sub, data={"want": "on"}, headers=js | me)
        state = (await c.get("/api/v1/me/follows/7", headers=me)).json()["state"]
        check("повтор подписки ничего не ломает", (r.status_code, state) == (200, "on"), (r.status_code, state))
        r = await c.post(sub, data={"want": "off"}, headers=form | me)
        check("обычная форма возвращает 303 на профиль", (r.status_code, r.headers.get("location")) == (303, "/u/7"))
        r = await c.post(sub, data={"want": "on"}, headers=js | me | {"Origin": "https://evil.example"})
        check("запрос с чужого сайта отклонён", r.status_code == 403, r.status_code)
        r = await c.get("/api/v1/demo-login?next=//evil.example")
        check("вход не перенаправляет на чужой сайт", r.headers["location"] == "/", r.headers["location"])

        home = await c.get("/")
        js = re.search(r"/_next/static/[^\"\\]+\.js", home.text)
        check("главная открывается", home.status_code == 200 and js is not None, home.status_code)
        t = time.perf_counter()
        r = await c.get(js[0], headers={"Cookie": "slow_js=1"}, timeout=10)
        took = time.perf_counter() - t
        check("переключатель задерживает JS на 5 секунд", r.status_code == 200 and took >= 5, (r.status_code, took))
        r = await c.post("/api/v1/stand/comments/stuck", headers={"Origin": "https://evil.example"})
        check("чужой сайт не переключит стенд", r.status_code == 403, r.status_code)
    print("\nВсе проверки прошли" if not failed else f"\nНе прошло: {failed}")


asyncio.run(main())
sys.exit(bool(failed))
