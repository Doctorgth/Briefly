"""Подсчёт токенов с помощью OpenAI tiktoken."""

from __future__ import annotations

import math
import threading
from dataclasses import dataclass
from typing import Literal

try:
    import tiktoken
except ImportError:  # pragma: no cover
    tiktoken = None  # type: ignore[assignment]


@dataclass(frozen=True)
class TokenCountResult:
    tokens: int
    encoding: str
    method: Literal["tiktoken", "fallback"]


class TokenCounter:
    """Потокобезопасный счётчик токенов на базе OpenAI tiktoken."""

    def __init__(self, encoding_name: str = "cl100k_base") -> None:
        self.encoding_name = encoding_name
        self._lock = threading.Lock()
        self._encoding = None
        self._load_attempted = False

    def _get_encoding(self):
        if not self._load_attempted:
            with self._lock:
                if not self._load_attempted:
                    self._load_attempted = True
                    if tiktoken is not None:
                        try:
                            self._encoding = tiktoken.get_encoding(self.encoding_name)
                        except Exception:
                            # Например, если нет кэша и отсутствует доступ к сети
                            self._encoding = None
        return self._encoding

    def count(self, text: str) -> TokenCountResult:
        if not text:
            return TokenCountResult(tokens=0, encoding=self.encoding_name, method="tiktoken")

        encoding = self._get_encoding()
        if encoding is not None:
            # disallowed_special=() гарантирует, что строки вроде <|endoftext|> не уронят сервер
            token_ids = encoding.encode(text, disallowed_special=())
            return TokenCountResult(
                tokens=len(token_ids),
                encoding=self.encoding_name,
                method="tiktoken",
            )

        # Консервативный оффлайн-фолбэк (активируется только если tiktoken недоступен)
        approx_tokens = max(1, math.ceil(len(text) / 3))
        return TokenCountResult(
            tokens=approx_tokens,
            encoding=self.encoding_name,
            method="fallback",
        )
