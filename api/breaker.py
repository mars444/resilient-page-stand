import time
from collections import deque


class Breaker:
    """Предохранитель: перестаёт ходить в больной сервис, потом осторожно пробует снова.

    Состояние живёт в памяти процесса. Общий предохранитель в Redis сам стал бы точкой отказа.
    """

    def __init__(self, window=10.0, min_calls=20, failure_rate=0.5, pause=5.0, clock=time.monotonic):
        self.window, self.min_calls, self.failure_rate, self.pause = window, min_calls, failure_rate, pause
        self.clock = clock
        self.calls: deque[tuple[float, bool]] = deque()
        self.opened_at: float | None = None
        self.probing = False

    @property
    def state(self) -> str:
        if self.opened_at is None:
            return "closed"
        return "half-open" if self.clock() - self.opened_at >= self.pause else "open"

    def allows(self) -> bool:
        if self.opened_at is None:
            return True
        if self.state == "half-open" and not self.probing:
            self.probing = True  # пропускаем ровно один пробный запрос
            return True
        return False

    def success(self) -> None:
        if self.opened_at is None:
            self._record(True)
        elif self.probing:
            self._reset()
        # Иначе это запоздалый ответ на запрос, начатый до размыкания. Замыкает только проба

    def failure(self) -> None:
        if self.opened_at is not None:
            if self.probing:  # проба не удалась: ждём ещё одну паузу
                self.opened_at, self.probing = self.clock(), False
            return
        self._record(False)
        failed = sum(not ok for _, ok in self.calls)
        if len(self.calls) >= self.min_calls and failed / len(self.calls) >= self.failure_rate:
            self.opened_at, self.probing = self.clock(), False

    def _record(self, ok: bool) -> None:
        now = self.clock()
        self.calls.append((now, ok))
        while self.calls and now - self.calls[0][0] > self.window:
            self.calls.popleft()

    def _reset(self) -> None:
        self.opened_at, self.probing = None, False
        self.calls.clear()
