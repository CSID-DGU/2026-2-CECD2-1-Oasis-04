"""STT 서버를 인터넷에 열어 둘 때 필요한 보조 기능. 모델·torch 없이 import 되므로 CI 에서 시험한다.

- UploadLimit   POST /api/v1/stt 본문을 다 받기 전에 크기로 거른다 (Content-Length 가 크면 바로, 없으면 받는 동안 센다)
- RateLimit     한 접속 주소가 정해진 시간 안에 너무 자주 부르면 잠시 막는다 (GPU 를 쓰는 /stt 용)
- client_ip     앞단 프록시(Caddy, cloudflared)를 거쳐 온 요청의 실제 접속 주소
- wanted_adapter / pick_adapter   쓸 LoRA 어댑터 폴더
- health_warnings                 /health 에 실을 경고 문장 (시연 전 점검용)
"""
import collections
import json
import os
import time

LOOPBACK = {"127.0.0.1", "::1", "localhost"}


def _header(scope, name: bytes):
    for key, value in scope.get("headers") or []:
        if key == name:
            return value.decode("latin-1")
    return None


async def send_json(send, status: int, body: dict, headers=()):
    raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(raw)).encode()), *headers]})
    await send({"type": "http.response.body", "body": raw})


def client_ip(scope):
    """요청을 보낸 곳의 주소. 같은 PC 에서 직접 부른 요청(시험·평가 스크립트, vite 개발 서버)이면 None.

    앞단 프록시는 같은 PC(127.0.0.1)에서 X-Forwarded-For 를 붙여 넘긴다. Caddy 는 밖에서 온 이 헤더를 지우고 새로 쓰고,
    cloudflared 는 실제 주소를 맨 뒤에 덧붙이므로 맨 뒤 값을 쓴다. 밖에서 바로 들어온 요청의 헤더는 믿지 않는다."""
    peer = (scope.get("client") or (None, None))[0]
    if peer in LOOPBACK:
        fwd = _header(scope, b"x-forwarded-for")
        if not fwd:
            return None
        return fwd.split(",")[-1].strip() or None
    return peer or "unknown"


class UploadLimit:
    """정해진 경로의 POST 본문이 max_bytes 를 넘으면 다 받기 전에 413 으로 끊는다.

    FastAPI 의 UploadFile 은 본문을 끝까지 받은 뒤에야 엔드포인트가 돌기 때문에, 엔드포인트 안의 크기 검사로는
    큰 파일을 막지 못한다. Content-Length 가 있으면 그것만 보고 바로 거절하고, 없으면(chunked) 받는 동안 센다."""

    def __init__(self, app, paths, max_bytes: int, body: dict):
        self.app, self.paths, self.max_bytes, self.body = app, set(paths), int(max_bytes), body

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") != "POST" or scope.get("path") not in self.paths:
            await self.app(scope, receive, send)
            return
        length = _header(scope, b"content-length")
        if length is not None and length.strip().isdigit() and int(length) > self.max_bytes:
            await send_json(send, 413, self.body)
            return
        seen, over, started = 0, False, False

        async def limited_receive():
            nonlocal seen, over
            if over:
                return {"type": "http.disconnect"}
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > self.max_bytes:
                    over = True             # 더 읽지 않는다. 앱은 연결이 끊긴 것으로 보고 본문 해석을 그만둔다
                    return {"type": "http.disconnect"}
            return message

        async def guarded_send(message):
            nonlocal started
            if over and not started:
                return                      # 끊긴 본문에 대한 앱의 오류 응답 대신 아래에서 413 을 보낸다
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, limited_receive, guarded_send)
        except Exception:
            if not over:
                raise
        if over and not started:
            await send_json(send, 413, self.body)


class RateLimit:
    """정해진 경로의 POST 를 한 접속 주소당 window_s 초 동안 limit 번까지만 받는다 (넘으면 429 + Retry-After).

    같은 PC 에서 직접 부른 요청(client_ip 가 None)과 limit 0 은 막지 않는다. 기록은 메모리에만 두고 주소 수를 제한한다."""

    def __init__(self, app, paths, limit: int, body: dict, window_s: float = 60.0, clock=time.monotonic,
                 max_clients: int = 10000):
        self.app, self.paths, self.limit, self.body = app, set(paths), int(limit), body
        self.window, self.clock, self.max_clients = float(window_s), clock, int(max_clients)
        self.hits: dict = {}

    async def __call__(self, scope, receive, send):
        if (self.limit <= 0 or scope["type"] != "http" or scope.get("method") != "POST"
                or scope.get("path") not in self.paths):
            await self.app(scope, receive, send)
            return
        ip = client_ip(scope)
        if ip is None:
            await self.app(scope, receive, send)
            return
        now = self.clock()
        q = self.hits.get(ip)
        if q is None:
            if len(self.hits) >= self.max_clients:
                self._prune(now)
            q = self.hits[ip] = collections.deque()
        while q and now - q[0] >= self.window:
            q.popleft()
        if len(q) >= self.limit:
            retry = max(1, int(self.window - (now - q[0])) + 1)
            await send_json(send, 429, self.body, headers=[(b"retry-after", str(retry).encode())])
            return
        q.append(now)
        await self.app(scope, receive, send)

    def _prune(self, now):
        for ip in [ip for ip, q in self.hits.items() if not q or now - q[-1] >= self.window]:
            del self.hits[ip]
        while len(self.hits) >= self.max_clients:      # 모두 최근이면 가장 먼저 온 주소부터 지운다
            del self.hits[next(iter(self.hits))]


def wanted_adapter(env_value, cfg_value) -> str:
    """쓰려는 LoRA 어댑터 폴더. 기본 모델로 띄우라고 했으면 ''.

    환경변수 STT_ADAPTER 가 있으면 그것을, 없으면 설정 파일의 models.adapter 를 쓴다.
    STT_ADAPTER 를 'none' 이나 빈 값으로 주면 설정 파일에 적혀 있어도 기본 모델이다."""
    chosen = cfg_value if env_value is None else env_value
    chosen = (chosen or "").strip()
    if chosen.lower() in ("", "none", "base"):
        return ""
    return os.path.expanduser(chosen)


def pick_adapter(env_value, cfg_value) -> str:
    """실제로 얹을 어댑터 폴더. 없으면 '' (기본 모델).
    어댑터 파일은 깃에 없어서 받지 않은 PC도 있으므로, 폴더가 없으면 멈추지 않고 알린 뒤 기본 모델로 뜬다
    (이때는 /health 의 warnings 에도 남는다)."""
    path = wanted_adapter(env_value, cfg_value)
    if path and not os.path.isfile(os.path.join(path, "adapter_config.json")):
        print(f"[stt] 어댑터를 찾지 못해 기본 모델로 뜹니다: {path}", flush=True)
        return ""
    return path


def health_warnings(*, loaded: bool, adapter_missing: bool, device: str, ffmpeg: bool) -> list[str]:
    """시연 전에 알아야 할 문제. 모델을 올리는 중이면 아직 판단하지 않는다."""
    if not loaded:
        return []
    out = []
    if adapter_missing:
        out.append("학습한 어댑터를 찾지 못해 기본 모델로 떠 있습니다")
    if device != "cuda":
        out.append("GPU 를 쓰지 못해 CPU 로 돌고 있습니다 (인식이 많이 느립니다)")
    if not ffmpeg:
        out.append("ffmpeg 가 없어 브라우저 녹음(webm)을 읽지 못합니다")
    return out
