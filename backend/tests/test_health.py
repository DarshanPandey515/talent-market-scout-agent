from django.test import Client


def test_healthz_returns_ok():
    response = Client().get("/healthz/")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_healthz_rejects_post():
    response = Client().post("/healthz/")

    assert response.status_code == 405
