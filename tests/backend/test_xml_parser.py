"""Тесты безопасного XML-парсера ответов модели."""

import pytest

from app.services.xml_parser import XMLParseError, parse_meeting_xml


def test_parse_valid_example_with_no_task_deadlines():
    raw = """
    <meeting_analysis>
      <summary>Команда договорилась выпустить первую версию в пятницу.</summary>
      <participants>
        <participant><name>Аня</name><role>не указана</role></participant>
        <participant><name>Борис</name><role></role></participant>
      </participants>
      <tasks>
        <task>
          <title>Подготовить макет</title>
          <assignee>Аня</assignee>
          <deadline></deadline>
        </task>
        <task>
          <title>Проверить форму</title>
          <assignee>Борис</assignee>
          <deadline>не указан</deadline>
        </task>
      </tasks>
      <agreements>
        <agreement>Выпустить первую версию в пятницу</agreement>
      </agreements>
    </meeting_analysis>
    """
    parsed = parse_meeting_xml(raw)
    assert parsed.summary == "Команда договорилась выпустить первую версию в пятницу."
    assert len(parsed.participants) == 2
    assert parsed.participants[0].role is None
    assert len(parsed.tasks) == 2
    assert parsed.tasks[0].assignee == "Аня"
    assert parsed.tasks[0].deadline is None
    assert parsed.tasks[1].assignee == "Борис"
    assert parsed.tasks[1].deadline is None
    assert parsed.agreements == ["Выпустить первую версию в пятницу"]


def test_parse_wrapped_in_markdown_fence_and_extra_text():
    raw = (
        "Вот результат:\n```xml\n"
        "<meeting_analysis>"
        "<summary>Обсудили квартал и R&D бюджет.</summary>"
        "<tasks></tasks>"
        "</meeting_analysis>\n```"
    )
    parsed = parse_meeting_xml(raw)
    assert parsed.summary == "Обсудили квартал и R&D бюджет."
    assert parsed.tasks == []
    assert parsed.participants == []
    assert parsed.agreements == []


def test_parse_rejects_xxe_doctype():
    malicious = """
    <!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>
    <meeting_analysis>
      <summary>&xxe;</summary>
      <tasks></tasks>
    </meeting_analysis>
    """
    with pytest.raises(XMLParseError):
        parse_meeting_xml(malicious)


def test_parse_rejects_broken_xml():
    with pytest.raises(XMLParseError):
        parse_meeting_xml("<meeting_analysis><summary>не закрыт")


def test_parse_rejects_empty_response():
    with pytest.raises(XMLParseError):
        parse_meeting_xml("   \n\t  ")


def test_parse_rejects_missing_summary():
    with pytest.raises(XMLParseError):
        parse_meeting_xml("<meeting_analysis><summary>  </summary><tasks></tasks></meeting_analysis>")


def test_parse_rejects_wrong_root_tag():
    with pytest.raises(XMLParseError):
        parse_meeting_xml("<result><summary>Ок</summary></result>")
