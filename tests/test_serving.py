"""stt/serving.py 테스트: 업로드 크기 제한, 요청 수 제한, 접속 주소, 어댑터 고르기, 시연 전 경고 (모델 없이 돈다)."""
import asyncio
import os

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from serving import RateLimit, UploadLimit, client_ip, health_warnings, pick_adapter, wanted_adapter

TOO_BIG = {"success": False, "error": {"code": "AUDIO_TOO_LONG"}}
TOO_MANY = {"success": False, "error": {"code": "TOO_MANY_REQUESTS"}}


class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def make_app(max_bytes=100, rate=0, clock=None):
    """/api/v1/stt 에만 두 제한을 건 작은 앱. 본문은 multipart 없이 그대로 읽는다 (CI 에 python-multipart 가 없다)"""
    app = FastAPI()

    @app.post("/api/v1/stt")
    async def stt(request: Request):
        return {"got": len(await request.body())}

    @app.post("/api/v1/resolve")
    async def resolve(request: Request):
        return {"got": len(await request.body())}

    app.add_middleware(UploadLimit, paths=["/api/v1/stt"], max_bytes=max_bytes, body=TOO_BIG)
    app.add_middleware(RateLimit, paths=["/api/v1/stt"], limit=rate, body=TOO_MANY, **({"clock": clock} if clock else {}))
    return app


def run_asgi(app, scope_extra, body=b"x"):
    """미들웨어를 ASGI 로 직접 불러 상태 코드만 돌려준다 (접속 주소·헤더를 마음대로 정하려고)"""
    scope = {"type": "http", "method": "POST", "path": "/api/v1/stt", "headers": [], **scope_extra}
    sent = []

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message):
        sent.append(message)

    asyncio.run(app(scope, receive, send))
    return next(m["status"] for m in sent if m["type"] == "http.response.start")


async def always_ok(scope, receive, send):
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"{}"})


# ------------------------------------------------------------------ 업로드 크기
def test_upload_within_limit_passes():
    r = TestClient(make_app()).post("/api/v1/stt", content=b"x" * 100)
    assert r.status_code == 200 and r.json() == {"got": 100}


def test_upload_over_limit_is_refused_by_content_length():
    r = TestClient(make_app()).post("/api/v1/stt", content=b"x" * 101)
    assert r.status_code == 413 and r.json() == TOO_BIG


def test_upload_without_content_length_is_cut_while_reading():
    def chunks():          # 생성기를 주면 Content-Length 없이(chunked) 보낸다
        for _ in range(10):
            yield b"x" * 50

    r = TestClient(make_app()).post("/api/v1/stt", content=chunks())
    assert r.status_code == 413 and r.json() == TOO_BIG


def test_upload_limit_applies_only_to_given_path():
    assert TestClient(make_app()).post("/api/v1/resolve", content=b"x" * 500).status_code == 200


# ------------------------------------------------------------------ 요청 수
def test_rate_limit_counts_per_window():
    clock = FakeClock()
    c = TestClient(make_app(max_bytes=10_000, rate=3, clock=clock))
    for _ in range(3):
        assert c.post("/api/v1/stt", content=b"x").status_code == 200
    r = c.post("/api/v1/stt", content=b"x")
    assert r.status_code == 429 and r.json() == TOO_MANY and int(r.headers["retry-after"]) >= 1
    assert c.post("/api/v1/resolve", content=b"x").status_code == 200      # 다른 경로는 세지 않는다
    clock.t += 61
    assert c.post("/api/v1/stt", content=b"x").status_code == 200


def test_rate_limit_zero_means_off():
    c = TestClient(make_app(max_bytes=10_000, rate=0))
    assert all(c.post("/api/v1/stt", content=b"x").status_code == 200 for _ in range(50))


def test_rate_limit_skips_local_calls_and_counts_forwarded_clients_apart():
    app = RateLimit(always_ok, paths=["/api/v1/stt"], limit=1, body=TOO_MANY, clock=FakeClock())
    local = {"client": ("127.0.0.1", 5000)}
    assert [run_asgi(app, local) for _ in range(3)] == [200, 200, 200]         # 같은 PC 의 평가 스크립트
    via_proxy = {"client": ("127.0.0.1", 5000), "headers": [(b"x-forwarded-for", b"203.0.113.7")]}
    assert [run_asgi(app, via_proxy) for _ in range(2)] == [200, 429]          # Caddy 를 거친 바깥 접속
    other = {"client": ("127.0.0.1", 5000), "headers": [(b"x-forwarded-for", b"198.51.100.9")]}
    assert run_asgi(app, other) == 200                                         # 다른 주소는 따로 센다


def test_rate_limit_keeps_a_bounded_number_of_clients():
    clock = FakeClock()
    app = RateLimit(always_ok, paths=["/api/v1/stt"], limit=5, body=TOO_MANY, clock=clock, max_clients=3)
    for i in range(10):
        run_asgi(app, {"client": (f"203.0.113.{i}", 1)})
    assert len(app.hits) <= 3


def test_client_ip_trusts_forwarded_header_only_from_this_pc():
    assert client_ip({"client": ("127.0.0.1", 1), "headers": []}) is None
    assert client_ip({"client": ("::1", 1), "headers": []}) is None
    fwd = [(b"x-forwarded-for", b"10.0.0.1, 203.0.113.7")]
    assert client_ip({"client": ("127.0.0.1", 1), "headers": fwd}) == "203.0.113.7"      # 프록시가 덧붙인 맨 뒤 값
    assert client_ip({"client": ("198.51.100.2", 1), "headers": fwd}) == "198.51.100.2"  # 밖에서 온 헤더는 믿지 않는다
    assert client_ip({"headers": []}) == "unknown"


# ------------------------------------------------------------------ 어댑터·경고
def test_wanted_adapter():
    assert wanted_adapter(None, "~/adapters/a") == os.path.expanduser("~/adapters/a")
    assert wanted_adapter("~/adapters/b", "~/adapters/a") == os.path.expanduser("~/adapters/b")
    assert wanted_adapter("none", "~/adapters/a") == ""
    assert wanted_adapter("", "~/adapters/a") == ""
    assert wanted_adapter(None, None) == ""


def test_pick_adapter_falls_back_when_folder_is_missing(tmp_path):
    assert pick_adapter(None, str(tmp_path / "missing")) == ""
    good = tmp_path / "lora"
    good.mkdir()
    (good / "adapter_config.json").write_text("{}", encoding="utf-8")
    assert pick_adapter(None, str(good)) == str(good)


def test_health_warnings():
    assert health_warnings(loaded=False, adapter_missing=True, device="cpu", ffmpeg=False) == []   # 아직 올리는 중
    assert health_warnings(loaded=True, adapter_missing=False, device="cuda", ffmpeg=True) == []
    got = health_warnings(loaded=True, adapter_missing=True, device="cpu", ffmpeg=False)
    assert len(got) == 3
    assert "어댑터" in got[0] and "CPU" in got[1] and "ffmpeg" in got[2]
