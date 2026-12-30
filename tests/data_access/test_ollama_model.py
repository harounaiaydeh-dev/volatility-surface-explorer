"""Talks to a small stand-in for Ollama's server, over a real connection."""

import json
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread

import pytest

from vol_surface.data_access.ollama_model import OllamaModel
from vol_surface.use_cases.gateways import (
    LanguageModelError,
    Message,
    ModelNotInstalledError,
    ModelNotRunningError,
    Role,
)

MESSAGES = [Message(Role.SYSTEM, "Be brief."), Message(Role.USER, "Why?")]


class Server(ThreadingHTTPServer):
    daemon_threads = True
    status = 200
    lines: tuple[bytes, ...] = ()
    request: dict[str, object] = {}  # noqa: RUF012
    endless = False

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), Handler)
        self.hung_up = Event()


class Handler(BaseHTTPRequestHandler):
    server: Server

    def do_POST(self) -> None:
        length = int(self.headers["Content-Length"])
        self.server.request = {"path": self.path, **json.loads(self.rfile.read(length))}
        self.send_response(self.server.status)
        self.end_headers()
        try:
            for line in self.server.lines:
                self.wfile.write(line + b"\n")
            while self.server.endless:
                self.wfile.write(part("more ") + b"\n")
        except OSError:
            self.server.hung_up.set()

    def log_message(self, *_: object) -> None:
        pass


def part(text: str, done: bool = False) -> bytes:
    return json.dumps({"message": {"role": "assistant", "content": text}, "done": done}).encode()


@pytest.fixture
def server() -> Iterator[Server]:
    server = Server()
    Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def model(server: Server) -> OllamaModel:
    return OllamaModel("tiny", f"http://127.0.0.1:{server.server_port}")


def test_yields_the_answer_in_parts(server: Server, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")  # which must not be used
    server.lines = (
        part("Because"),
        part(" caf\xe9."),
        part("", True),
    )
    assert "".join(model(server).reply(MESSAGES)) == "Because caf\xe9."
    assert server.request["path"] == "/api/chat"
    assert server.request["model"] == "tiny"
    assert server.request["think"] is False
    assert server.request["messages"] == [
        {"role": "system", "content": "Be brief."},
        {"role": "user", "content": "Why?"},
    ]


def test_closing_it_ends_the_connection(server: Server) -> None:
    server.endless = True
    parts = model(server).reply(MESSAGES)
    assert next(parts) == "more "
    parts.close()
    assert server.hung_up.wait(5)


def test_a_missing_model_is_its_own_problem(server: Server) -> None:
    server.status, server.lines = 404, (b'{"error": "model \'tiny\' not found"}',)
    with pytest.raises(ModelNotInstalledError):
        list(model(server).reply(MESSAGES))


def test_so_is_a_server_that_is_not_running(server: Server) -> None:
    server.shutdown()
    server.server_close()
    with pytest.raises(ModelNotRunningError):
        list(model(server).reply(MESSAGES))


@pytest.mark.parametrize(
    ("status", "lines"),
    [
        (500, (b'{"error": "out of memory"}',)),
        (200, (part("It"), b'{"error": "out of memory"}')),
        (200, (part("It"),)),  # breaks off
        (200, (b"<html>",)),  # something else is listening there
        (200, (b"{}",)),
        (200, (b"[]",)),
    ],
)
def test_other_failures(server: Server, status: int, lines: tuple[bytes, ...]) -> None:
    server.status, server.lines = status, lines
    with pytest.raises(LanguageModelError):
        list(model(server).reply(MESSAGES))
