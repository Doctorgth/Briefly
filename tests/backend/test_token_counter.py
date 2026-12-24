"""Тесты подсчёта токенов и защиты от спецтокенов."""

from app.services.token_counter import TokenCounter


def test_empty_text_is_zero_tokens():
    counter = TokenCounter("cl100k_base")
    result = counter.count("")
    assert result.tokens == 0


def test_counts_russian_text_positively():
    counter = TokenCounter("cl100k_base")
    result = counter.count("Договорились выпустить первую версию в пятницу.")
    assert result.tokens > 5
    assert result.encoding == "cl100k_base"


def test_special_token_injection_does_not_crash():
    counter = TokenCounter("cl100k_base")
    # Пользователь пытается уронить tiktoken спецтокеном OpenAI
    payload = "Привет <|endoftext|> <|fim_prefix|> мир"
    result = counter.count(payload)
    assert result.tokens > 0
