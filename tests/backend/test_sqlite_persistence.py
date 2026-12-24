"""Тесты сохранения истории, лимитов и cookie-секрета в SQLite после перезапуска сервера."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.database import AppDatabase
from app.services.llm_provider import MockLLMProvider


def test_history_limits_and_cookie_survive_server_restart(tmp_path):
    db_file = tmp_path / "briefly.db"
    settings = Settings(
        llm_provider="mock",
        database_path=str(db_file),
        session_secret="",  # Проверяем автогенерацию и сохранение секрета в app_meta
        max_requests_per_hour=20,
        max_requests_per_day=60,
    )

    # 1. Первый запуск сервера
    db1 = AppDatabase(db_file)
    app1 = create_app(settings=settings, llm_provider=MockLLMProvider(), database=db1)
    client1 = TestClient(app1)

    resp = client1.post(
        "/api/summarize",
        json={"text": "Договорились выпустить первую версию в пятницу. Аня подготовит макет."},
    )
    assert resp.status_code == 200
    saved_cookie = client1.cookies.get("briefly_uid")
    assert saved_cookie is not None
    assert resp.json()["limits"]["used_this_hour"] == 1
    assert resp.json()["limits"]["used_today"] == 1
    db1.close()

    # 2. Имитация полного перезапуска бэкенда на том же SQLite-файле
    db2 = AppDatabase(db_file)
    app2 = create_app(settings=settings, llm_provider=MockLLMProvider(), database=db2)
    client2 = TestClient(app2)
    client2.cookies.set("briefly_uid", saved_cookie)

    limits_after = client2.get("/api/limits").json()
    assert limits_after["used_this_hour"] == 1
    assert limits_after["used_today"] == 1

    history_after = client2.get("/api/history").json()["items"]
    assert len(history_after) == 1
    assert history_after[0]["status"] == "success"
    assert history_after[0]["analysis"]["summary"] == "Команда договорилась выпустить первую версию в пятницу."
    db2.close()


def test_sqlite_resists_sql_injection_payloads(tmp_path):
    db_file = tmp_path / "sqli.db"
    db = AppDatabase(db_file)
    app = create_app(
        settings=Settings(llm_provider="mock", database_path=str(db_file)),
        llm_provider=MockLLMProvider(),
        database=db,
    )
    client = TestClient(app)

    sqli_text = "'); DROP TABLE history_items; DROP TABLE rate_limit_events; --"
    resp = client.post("/api/summarize", json={"text": sqli_text})
    assert resp.status_code == 200

    # Таблицы целы, текст сохранился буквально
    items = client.get("/api/history").json()["items"]
    assert len(items) == 1
    assert items[0]["text"] == sqli_text

    # Инъекция в URL удаления записи безопасно возвращает 404
    del_resp = client.delete("/api/history/' OR '1'='1")
    assert del_resp.status_code == 404
    assert len(client.get("/api/history").json()["items"]) == 1
    db.close()
