"""Тесты скользящего окна лимитов (20/час и 60/день по умолчанию)."""

from app.config import LimitsConfig
from app.services.rate_limiter import RateLimiter
from tests.backend.conftest import FakeClock


def test_hourly_limit_blocks_21st_request_and_resets_after_hour():
    clock = FakeClock()
    limiter = RateLimiter(
        LimitsConfig(max_tokens_per_request=30000, max_requests_per_hour=20, max_requests_per_day=60),
        clock=clock,
    )

    for i in range(20):
        decision = limiter.consume("client-a")
        assert decision.allowed is True, f"Request #{i + 1} should be allowed"

    blocked = limiter.consume("client-a")
    assert blocked.allowed is False
    assert blocked.limit_type == "hour"
    assert blocked.retry_after_seconds > 0
    assert blocked.snapshot.remaining_this_hour == 0

    # Через час и 1 секунду часовой слот снова освобождается
    clock.advance(3601)
    after_wait = limiter.consume("client-a")
    assert after_wait.allowed is True
    assert after_wait.snapshot.used_today == 21


def test_daily_limit_blocks_61st_request_even_across_hours():
    clock = FakeClock()
    limiter = RateLimiter(
        LimitsConfig(max_tokens_per_request=30000, max_requests_per_hour=20, max_requests_per_day=60),
        clock=clock,
    )

    for batch in range(3):
        for _ in range(20):
            assert limiter.consume("client-b").allowed is True
        if batch < 2:
            clock.advance(3601)

    # 60 запросов сделано за 3 часа — дневной лимит исчерпан
    clock.advance(3601)
    blocked = limiter.consume("client-b")
    assert blocked.allowed is False
    assert blocked.limit_type == "day"
    assert blocked.snapshot.remaining_today == 0

    # Через сутки лимит сбрасывается
    clock.advance(86401)
    assert limiter.consume("client-b").allowed is True


def test_clients_have_isolated_quotas():
    clock = FakeClock()
    limiter = RateLimiter(
        LimitsConfig(max_tokens_per_request=30000, max_requests_per_hour=1, max_requests_per_day=5),
        clock=clock,
    )
    assert limiter.consume("10.0.0.1").allowed is True
    assert limiter.consume("10.0.0.1").allowed is False
    assert limiter.consume("10.0.0.2").allowed is True
