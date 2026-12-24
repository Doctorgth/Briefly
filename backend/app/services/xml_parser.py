"""Безопасный парсер XML-ответа языковой модели."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from app.schemas import MeetingAnalysis, ParticipantItem, TaskItem

_MARKDOWN_FENCE_RE = re.compile(r"```(?:xml)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)
_ROOT_TAG_RE = re.compile(
    r"(<meeting_analysis\b[^>]*>.*?</meeting_analysis>)",
    re.DOTALL | re.IGNORECASE,
)
_UNSAFE_DECLARATION_RE = re.compile(r"<!\s*(DOCTYPE|ENTITY)\b", re.IGNORECASE)
_UNESCAPED_AMP_RE = re.compile(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)")

_EMPTY_MARKERS = {
    "",
    "-",
    "—",
    "–",
    "none",
    "null",
    "n/a",
    "нет",
    "не указан",
    "не указана",
    "не указано",
    "не указаны",
    "не уточнён",
    "не уточнен",
    "не уточнена",
    "не уточнено",
    "не задан",
    "не задана",
    "не задано",
    "пусто",
    "отсутствует",
}


class XMLParseError(ValueError):
    """Ошибка разбора XML-ответа модели."""


def _normalize_optional(raw: str | None) -> str | None:
    if raw is None:
        return None
    cleaned = " ".join(raw.split()).strip()
    if cleaned.lower() in _EMPTY_MARKERS:
        return None
    return cleaned


def _normalize_text(raw: str | None) -> str:
    if raw is None:
        return ""
    return " ".join(raw.split()).strip()


def _extract_xml_fragment(raw_response: str) -> str:
    if not raw_response or not raw_response.strip():
        raise XMLParseError("Модель вернула пустой ответ.")

    candidate = raw_response.strip()

    fence_match = _MARKDOWN_FENCE_RE.search(candidate)
    if fence_match:
        candidate = fence_match.group(1).strip()

    root_match = _ROOT_TAG_RE.search(candidate)
    if root_match:
        return root_match.group(1).strip()

    return candidate


def _sanitize_xml(xml_text: str) -> str:
    # Полная защита от XXE и entity expansion бомб
    if _UNSAFE_DECLARATION_RE.search(xml_text):
        raise XMLParseError("Ответ модели содержит запрещённые XML-декларации.")

    # Если модель забыла экранировать одиночный '&' (например "R&D") — чиним аккуратно
    return _UNESCAPED_AMP_RE.sub("&amp;", xml_text)


def _child_text(parent: ET.Element, tag_name: str) -> str | None:
    child = parent.find(tag_name)
    if child is None:
        return None
    return "".join(child.itertext())


def parse_meeting_xml(raw_response: str) -> MeetingAnalysis:
    """Парсит XML в строгую схему MeetingAnalysis."""
    if not raw_response or not raw_response.strip():
        raise XMLParseError("Модель вернула пустой ответ.")

    # Проверяем опасные декларации (XXE) на ПОЛНОМ ответе до вырезания корневого тега
    if _UNSAFE_DECLARATION_RE.search(raw_response):
        raise XMLParseError("Ответ модели содержит запрещённые XML-декларации.")

    fragment = _extract_xml_fragment(raw_response)
    sanitized = _sanitize_xml(fragment)

    try:
        root = ET.fromstring(sanitized)
    except (ET.ParseError, RecursionError) as exc:
        raise XMLParseError("Не удалось разобрать XML-ответ модели.") from exc

    if root.tag.lower() != "meeting_analysis":
        raise XMLParseError(f"Неожиданный корневой XML-тег: <{root.tag}>.")

    summary = _normalize_text(_child_text(root, "summary"))
    if not summary:
        raise XMLParseError("В ответе модели отсутствует блок <summary>.")

    participants: list[ParticipantItem] = []
    participants_el = root.find("participants")
    if participants_el is not None:
        for item_el in participants_el.findall("participant"):
            name = _normalize_text(_child_text(item_el, "name"))
            if not name:
                continue
            role = _normalize_optional(_child_text(item_el, "role"))
            participants.append(ParticipantItem(name=name, role=role))

    tasks: list[TaskItem] = []
    tasks_el = root.find("tasks")
    if tasks_el is not None:
        for task_el in tasks_el.findall("task"):
            title = _normalize_text(_child_text(task_el, "title"))
            if not title:
                continue
            assignee = _normalize_optional(_child_text(task_el, "assignee"))
            deadline = _normalize_optional(_child_text(task_el, "deadline"))
            tasks.append(TaskItem(title=title, assignee=assignee, deadline=deadline))

    agreements: list[str] = []
    agreements_el = root.find("agreements")
    if agreements_el is not None:
        for agr_el in agreements_el.findall("agreement"):
            text = _normalize_text("".join(agr_el.itertext()))
            if text:
                agreements.append(text)

    return MeetingAnalysis(
        summary=summary,
        participants=participants,
        tasks=tasks,
        agreements=agreements,
    )
