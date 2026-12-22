from breaker import Breaker


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def broken(clock):
    b = Breaker(clock=clock)
    for _ in range(20):
        assert b.allows()
        b.failure()
    return b


def test_opens_only_after_min_calls():
    b = Breaker(clock=Clock())
    for _ in range(19):
        b.failure()
    assert b.allows()
    b.failure()
    assert not b.allows()


def test_single_probe_then_closes():
    clock = Clock()
    b = broken(clock)
    clock.now = 5
    assert [b.allows(), b.allows()] == [True, False]
    b.success()
    assert b.state == "closed" and b.allows()


def test_failed_probe_waits_again():
    clock = Clock()
    b = broken(clock)
    clock.now = 5
    assert b.allows()
    b.failure()
    assert b.state == "open" and not b.allows()
    clock.now = 10
    assert b.allows()


def test_old_failures_leave_window():
    clock = Clock()
    b = Breaker(clock=clock)
    for _ in range(19):
        b.failure()
    clock.now = 11
    b.failure()
    assert b.allows()


def test_late_success_does_not_close():
    """Запрос начался до размыкания, а ответил после: сервис всё ещё болен."""
    clock = Clock()
    b = broken(clock)
    clock.now = 0.3
    b.success()
    assert b.state == "open" and not b.allows()
