"""Пульт стенда: переключает режимы прямо из браузера. К самому решению не относится."""

import asyncio
import os
import random
from typing import Literal

import httpx
from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse

COMMENTS_URL = os.environ.get("COMMENTS_URL", "http://comments:8000")
WEB_URL = os.environ.get("WEB_URL", "http://web:3000")
SLOW_JS_SECONDS = 5

router = APIRouter()


def home() -> RedirectResponse:
    return RedirectResponse("/", status_code=303)


@router.get("/api/v1/stand/state")
async def state(request: Request):
    comments = request.app.state.comments
    try:
        async with httpx.AsyncClient(timeout=1) as http:
            mode = (await http.get(f"{COMMENTS_URL}/stats")).json()["mode"]
    except httpx.HTTPError:
        mode = "off"
    return JSONResponse({"comments": mode, "breaker": comments.breaker.state}, headers={"Cache-Control": "no-store"})


@router.post("/api/v1/stand/comments/{mode}")
async def set_comments(mode: Literal["normal", "slow", "stuck"]):
    async with httpx.AsyncClient(timeout=2) as http:
        await http.post(f"{COMMENTS_URL}/control/{mode}")
    return home()


@router.post("/api/v1/stand/js/{mode}")
async def set_js(mode: Literal["normal", "slow"]):
    response = home()
    if mode == "slow":
        response.set_cookie("slow_js", "1", samesite="lax")
        # Заодно входим: иначе первое нажатие увело бы гостя на страницу входа
        response.set_cookie("uid", "demo", httponly=True, samesite="lax")
        response.set_cookie("signed", "1", samesite="lax")
    else:
        response.delete_cookie("slow_js")
    return response


@router.post("/api/v1/stand/logout")
async def logout():
    response = home()
    response.delete_cookie("uid")
    response.delete_cookie("signed")
    return response


@router.get("/api/v1/stand/new-post")
async def new_post(unsafe: bool = False):
    """Случайный пост: скорее всего, его ещё нет ни в одном кэше."""
    page = "naive" if unsafe else "p"
    return RedirectResponse(f"/{page}/00000000-0000-0000-0000-{random.randint(200, 5000):012x}", status_code=303)


@router.get("/_next/static/{path:path}")
async def slow_static(path: str):
    """Сюда nginx отправляет JS, когда включена медленная загрузка."""
    await asyncio.sleep(SLOW_JS_SECONDS)
    async with httpx.AsyncClient(timeout=5) as http:
        r = await http.get(f"{WEB_URL}/_next/static/{path}")
    return Response(r.content, r.status_code, media_type=r.headers.get("content-type"))
