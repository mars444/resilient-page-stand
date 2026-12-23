"""Чем бы ни ответил сервис комментариев, load() возвращает блок и не портит сохранённую копию."""

import asyncio
from uuid import UUID

import httpx
import pytest

from comments import Comments

POST = UUID(int=1)
GOOD = [{"id": 1, "author": "Анна", "text": "Привет"}]


class FakeRedis:
    def __init__(self):
        self.data = {}

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value, ex=None):
        self.data[key] = value


def load(answer, *, old_copy=False):
    async def run():
        redis = FakeRedis()
        if old_copy:
            redis.data[f"comments:{POST}"] = '{"at": 0, "items": [{"id": 7}]}'
        before = dict(redis.data)
        async with httpx.AsyncClient(base_url="http://c", transport=httpx.MockTransport(answer)) as http:
            comments = Comments(http, redis)
            block = await comments.load(POST, budget=0.05)
            for task in list(comments.refreshing.values()):
                task.cancel()
            return block, redis.data != before

    return asyncio.run(run())


async def hang(request):
    await asyncio.sleep(1)


def refuse(request):
    raise httpx.ConnectError("нет соединения")


BROKEN = {
    "страница ошибки с кодом 200": lambda r: httpx.Response(200, text="<html>"),
    "не список": lambda r: httpx.Response(200, json={"error": "x"}),
    "код 503": lambda r: httpx.Response(503),
    "соединение не установилось": refuse,
    "не ответил в срок": hang,
}


@pytest.mark.parametrize("answer", BROKEN.values(), ids=BROKEN.keys())
def test_broken_answer(answer):
    block, saved = load(answer)
    assert (block.status, block.items, saved) == ("unavailable", [], False)
    block, saved = load(answer, old_copy=True)
    assert (block.status, block.items, saved) == ("stale", [{"id": 7}], False)


def test_good_answer_is_saved():
    block, saved = load(lambda r: httpx.Response(200, json=GOOD))
    assert (block.status, block.items, saved) == ("fresh", GOOD, True)
