"""Комментарии: необязательная часть страницы. Функция обязана ответить быстро и не может упасть."""

import asyncio
import json
import time
from collections import Counter
from contextlib import suppress
from typing import Literal
from uuid import UUID

import httpx
from pydantic import BaseModel, TypeAdapter
from redis.asyncio import Redis
from redis.exceptions import RedisError

from breaker import Breaker

FRESH_SECONDS = 15
KEEP_SECONDS = 24 * 60 * 60
REFRESH_SECONDS = 4  # пользователь этого не ждёт, поэтому срок может быть длинным
REFRESH_LIMIT = 5  # больше стольких фоновых запросов больному сервису не добавляем
ITEMS = TypeAdapter(list[dict])


class CommentsBlock(BaseModel):
    status: Literal["fresh", "stale", "unavailable"]
    items: list[dict] = []


class Comments:
    def __init__(self, http: httpx.AsyncClient, redis: Redis):
        self.http, self.redis = http, redis
        self.breaker = Breaker()
        self.served: Counter[str] = Counter()
        self.refreshing: dict[UUID, asyncio.Task] = {}  # заодно держит ссылки: иначе задачу соберёт GC

    async def load(self, post_id: UUID, budget: float = 0.5) -> CommentsBlock:
        block = await self._load(post_id, budget)
        self.served[block.status] += 1
        return block

    async def _load(self, post_id: UUID, budget: float) -> CommentsBlock:
        saved_at, items = await self._saved(post_id)  # одно чтение и для свежей копии, и для запасной
        if items is not None and time.time() - saved_at < FRESH_SECONDS:
            return CommentsBlock(status="fresh", items=items)

        if self.breaker.allows():
            try:
                async with asyncio.timeout(budget):  # общий срок: у httpx его нет
                    fresh = await self._fetch(post_id)
                self.breaker.success()
                await self._save(post_id, fresh)
                return CommentsBlock(status="fresh", items=fresh)
            except httpx.HTTPStatusError as e:
                code = e.response.status_code
                if code == 429 or code >= 500:
                    self.breaker.failure()
                else:
                    self.breaker.success()  # 404 и подобные: сервис жив и отвечает
            except (TimeoutError, httpx.HTTPError, ValueError):
                self.breaker.failure()  # не успел, оборвалось соединение или пришёл не список комментариев
            except asyncio.CancelledError:
                # Отменил внешний срок. Без этой ветки пробный запрос остался бы «в пути» навсегда
                self.breaker.failure()
                raise

        self._refresh_later(post_id)
        if items is not None:
            return CommentsBlock(status="stale", items=items)
        return CommentsBlock(status="unavailable")

    async def _fetch(self, post_id: UUID, **options) -> list[dict]:
        r = await self.http.get(f"/posts/{post_id}/comments", params={"limit": 20}, **options)
        r.raise_for_status()
        return ITEMS.validate_json(r.content)  # проверяем до записи: испорченная копия жила бы сутки

    def _refresh_later(self, post_id: UUID) -> None:
        """Дочитать комментарии в фоне. Без этого копия не обновится, пока сервис медленный."""
        if post_id in self.refreshing or len(self.refreshing) >= REFRESH_LIMIT:
            return
        task = asyncio.create_task(self._refresh(post_id))
        self.refreshing[post_id] = task
        task.add_done_callback(lambda _: self.refreshing.pop(post_id, None))

    async def _refresh(self, post_id: UUID) -> None:
        with suppress(TimeoutError, httpx.HTTPError, ValueError):
            async with asyncio.timeout(REFRESH_SECONDS):
                items = await self._fetch(post_id, timeout=REFRESH_SECONDS)
            await self._save(post_id, items)

    async def _saved(self, post_id: UUID) -> tuple[float, list | None]:
        try:
            raw = await self.redis.get(f"comments:{post_id}")
        except (RedisError, OSError):
            return 0, None  # Redis – только ускоритель
        if raw is None:
            return 0, None
        data = json.loads(raw)
        return data["at"], data["items"]

    async def _save(self, post_id: UUID, items: list) -> None:
        try:
            await self.redis.set(
                f"comments:{post_id}", json.dumps({"at": time.time(), "items": items}), ex=KEEP_SECONDS
            )
        except (RedisError, OSError):
            pass
