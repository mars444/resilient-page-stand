"""Backend для публичных страниц. Посты и авторы вымышленные, вместо базы – пауза в 20 мс."""

import asyncio
import os
from contextlib import asynccontextmanager, suppress
from typing import Annotated, Literal
from urllib.parse import quote, urlsplit
from uuid import UUID

import httpx
from fastapi import APIRouter, Cookie, Depends, FastAPI, Form, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from redis.asyncio import Redis
from redis.exceptions import RedisError

import stand
from comments import Comments, CommentsBlock

POSTS = 5000
COMMENTS_URL = os.environ.get("COMMENTS_URL", "http://comments:8000")


@asynccontextmanager
async def lifespan(app: FastAPI):
    redis = Redis.from_url(
        os.environ.get("REDIS_URL", "redis://redis:6379"),
        socket_timeout=0.05,
        socket_connect_timeout=0.05,
        decode_responses=True,
    )
    async with (
        httpx.AsyncClient(
            base_url=COMMENTS_URL,
            timeout=httpx.Timeout(connect=0.1, read=0.4, write=0.1, pool=0.05),
            limits=httpx.Limits(max_connections=50),  # отдельный пул: комментарии не займут чужие соединения
        ) as http,
        # Только для сравнения: так ходят в соседний сервис, когда о сроках не подумали
        httpx.AsyncClient(base_url=COMMENTS_URL, timeout=None, limits=httpx.Limits(max_connections=50)) as naive,
    ):
        app.state.redis, app.state.comments, app.state.naive_http = redis, Comments(http, redis), naive
        app.state.deleted = set()
        yield
    await redis.aclose()


app = FastAPI(lifespan=lifespan)
router = APIRouter(prefix="/api/v1")


def budget(own_ms: int):
    """Срок эндпоинта: меньшее из своего лимита и остатка, который прислал Next."""

    async def dependency(x_deadline_ms: Annotated[int | None, Header(ge=0)] = None) -> float:
        return min(own_ms, own_ms if x_deadline_ms is None else x_deadline_ms) / 1000

    return Depends(dependency)


async def fake_query(seconds: float = 0.02) -> None:
    await asyncio.sleep(seconds)


@app.exception_handler(TimeoutError)
async def on_timeout(request: Request, exc: TimeoutError):
    return JSONResponse({"detail": "Не уложились в срок"}, status_code=503)


@router.get("/posts/{post_id}")
async def get_post(post_id: UUID, request: Request, seconds: Annotated[float, budget(600)]):
    async with asyncio.timeout(seconds):
        await fake_query()
    if not 1 <= post_id.int <= POSTS or post_id in request.app.state.deleted:
        raise HTTPException(404)
    return {
        "id": post_id,
        "title": f"Пост {post_id.int}",
        "body": "Текст поста. " * 40,
        "author_name": f"Автор {post_id.int % 100}",
    }


@router.get("/posts/{post_id}/author")
async def get_post_author(post_id: UUID, seconds: Annotated[float, budget(400)]):
    async with asyncio.timeout(seconds):
        await fake_query()
    author_id = post_id.int % 100
    return {"id": author_id, "name": f"Автор {author_id}", "followers": 1000 + author_id}


@router.get("/posts/{post_id}/comments")
async def get_comments(
    post_id: UUID, request: Request, response: Response, seconds: Annotated[float, budget(600)]
) -> CommentsBlock:
    try:
        async with asyncio.timeout(seconds):
            block = await request.app.state.comments.load(post_id)
    except TimeoutError:
        block = CommentsBlock(status="unavailable")  # код 200: комментарии необязательны
    # Пустой ответ nginx держит 2 секунды вместо 10: повтор из браузера должен застать свежую копию
    response.headers["Cache-Control"] = f"max-age={2 if block.status == 'unavailable' else 10}"
    return block


@router.get("/naive/posts/{post_id}/comments")
async def get_comments_naive(post_id: UUID, request: Request) -> CommentsBlock:
    """Без сроков, предохранителя и запасной копии. Нужен только для сравнения в замерах."""
    r = await request.app.state.naive_http.get(f"/posts/{post_id}/comments")
    r.raise_for_status()
    return CommentsBlock(status="fresh", items=r.json())


@router.delete("/posts/{post_id}", status_code=204)
async def delete_post(post_id: UUID, request: Request):
    """Удалить пост и сразу перезаписать копию страницы в nginx."""
    request.app.state.deleted.add(post_id)
    async with httpx.AsyncClient(timeout=2) as http:
        await http.get(
            f"{os.environ['EDGE_URL']}/p/{post_id}",
            # Host публичный: он входит в ключ кэша, иначе перезапишем не ту копию
            headers={"X-Refresh-Key": os.environ["REFRESH_KEY"], "Host": os.environ["PUBLIC_HOST"]},
        )


# --- Профиль и подписка ---


@router.get("/authors/{author_id}")
async def get_author(author_id: int, seconds: Annotated[float, budget(400)]):
    async with asyncio.timeout(seconds):
        await fake_query()
    if not 0 <= author_id < 100:
        raise HTTPException(404)
    return {"id": author_id, "name": f"Автор {author_id}", "followers": 1000 + author_id}


def same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).netloc != request.headers.get("host"):
        raise HTTPException(403, "Чужой источник")


@router.post("/subscriptions/authors/{author_id}", dependencies=[Depends(same_origin)])
async def set_subscription(
    author_id: int,
    want: Annotated[Literal["on", "off"], Form()],
    request: Request,
    uid: Annotated[str | None, Cookie()] = None,
):
    """Желаемое состояние, а не «переключить»: повтор запроса ничего не меняет.

    В стенде подписка хранится в Redis. В решении это Postgres и outbox в одной транзакции.
    """
    wants_json = "application/json" in request.headers.get("accept", "")
    if uid is None:
        if wants_json:
            raise HTTPException(401)
        return RedirectResponse(f"/api/v1/demo-login?next={quote(f'/u/{author_id}')}", status_code=303)
    redis = request.app.state.redis
    await (redis.sadd if want == "on" else redis.srem)(f"follows:{uid}", author_id)
    if wants_json:
        return {"state": want}
    return RedirectResponse(f"/u/{author_id}", status_code=303)


@router.get("/me/follows/{author_id}")
async def is_following(author_id: int, request: Request, uid: Annotated[str | None, Cookie()] = None):
    on = False
    if uid:
        with suppress(RedisError, OSError):
            on = bool(await request.app.state.redis.sismember(f"follows:{uid}", author_id))
    return JSONResponse({"state": "on" if on else "off"}, headers={"Cache-Control": "private, no-store"})


@router.get("/demo-login")
async def demo_login(next: str = "/"):
    """Вход для стенда: просто ставит куку. Адрес возврата – только внутри сайта."""
    target = next if next.startswith("/") and not next.startswith(("//", "/\\")) else "/"
    response = RedirectResponse(target, status_code=303)
    response.set_cookie("uid", "demo", httponly=True, samesite="lax")
    response.set_cookie("signed", "1", samesite="lax")  # признак для первого кадра, прав не даёт
    return response


app.include_router(router)
app.include_router(stand.router, dependencies=[Depends(same_origin)])


@app.get("/stats")
async def stats(request: Request):
    c = request.app.state.comments
    return {"served": c.served, "breaker": c.breaker.state}


@app.post("/control/reset")
async def reset(request: Request):
    """Вернуть удалённые посты, сбросить кэш комментариев, счётчики и предохранитель."""
    old: Comments = request.app.state.comments
    request.app.state.comments = Comments(old.http, old.redis)
    await old.redis.flushdb()
    request.app.state.deleted.clear()
    return {"ok": True}
