"""Тесты раздачи собранного фронтенда через FastAPI и защиты от path traversal."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.llm_provider import MockLLMProvider


def test_serves_built_spa_assets_and_fallback(tmp_path):
    dist = tmp_path / "dist"
    assets = dist / "assets"
    assets.mkdir(parents=True)
    (dist / "index.html").write_text("<html><body>SPA_INDEX</body></html>", encoding="utf-8")
    (assets / "app.js").write_text("console.log('ok')", encoding="utf-8")

    app = create_app(
        settings=Settings(llm_provider="mock", database_path=":memory:"),
        llm_provider=MockLLMProvider(),
        frontend_dist_dir=dist,
    )
    client = TestClient(app)

    root = client.get("/")
    assert root.status_code == 200
    assert "SPA_INDEX" in root.text

    (dist / "favicon.svg").write_text("<svg>icon</svg>", encoding="utf-8")
    favicon = client.get("/favicon.svg")
    assert favicon.status_code == 200
    assert "svg" in favicon.headers["content-type"]

    asset = client.get("/assets/app.js")
    assert asset.status_code == 200
    assert "console.log('ok')" in asset.text
    assert "javascript" in asset.headers["content-type"]

    spa_route = client.get("/some/nested/page")
    assert spa_route.status_code == 200
    assert "SPA_INDEX" in spa_route.text


def test_missing_api_route_returns_json_404(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html><body>SPA</body></html>", encoding="utf-8")

    app = create_app(
        settings=Settings(llm_provider="mock", database_path=":memory:"),
        llm_provider=MockLLMProvider(),
        frontend_dist_dir=dist,
    )
    client = TestClient(app)

    resp = client.get("/api/does-not-exist")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"


def test_blocks_path_traversal_outside_dist(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html><body>SPA_SAFE</body></html>", encoding="utf-8")
    secret = tmp_path / "secret.env"
    secret.write_text("GEMINI_API_KEY=SUPER_SECRET", encoding="utf-8")

    app = create_app(
        settings=Settings(llm_provider="mock", database_path=":memory:"),
        llm_provider=MockLLMProvider(),
        frontend_dist_dir=dist,
    )
    client = TestClient(app)

    resp = client.get("/..%2Fsecret.env")
    assert "SUPER_SECRET" not in resp.text
    assert resp.status_code in (200, 404)


def test_returns_503_when_frontend_not_built(tmp_path):
    empty_dist = tmp_path / "missing_dist"
    app = create_app(
        settings=Settings(llm_provider="mock", database_path=":memory:"),
        llm_provider=MockLLMProvider(),
        frontend_dist_dir=empty_dist,
    )
    client = TestClient(app)

    resp = client.get("/")
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "FRONTEND_NOT_BUILT"
