"""Runs a language model on this computer, with Ollama."""

import json
from collections.abc import Generator, Sequence
from http import HTTPStatus
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from vol_surface.use_cases.gateways import (
    LanguageModel,
    LanguageModelError,
    Message,
    ModelNotInstalledError,
    ModelNotRunningError,
)

ADDRESS = "http://127.0.0.1:11434"  # where Ollama listens, only reachable from this computer

_TIMEOUT = 180  # seconds without a word, because loading a model can take a while
_KEEP_LOADED = "2m"  # after an answer. The model takes up a lot of memory.
_OPTIONS = {
    "temperature": 0.2,  # stay close to the facts
    "num_ctx": 4096,  # tokens of conversation it can see, which also decides its memory use
    "num_predict": 400,  # tokens at most, in case it never stops by itself
}


class OllamaModel(LanguageModel):
    def __init__(self, name: str, address: str = ADDRESS) -> None:
        self._name = name
        self._address = address
        self._opener = build_opener(ProxyHandler({}))  # a proxy cannot reach this computer

    @property
    def name(self) -> str:
        return self._name

    def reply(self, messages: Sequence[Message]) -> Generator[str]:
        body = {
            "model": self._name,
            "messages": [{"role": m.role.value, "content": m.text} for m in messages],
            "think": False,  # or some models reason at length before the first word
            "keep_alive": _KEEP_LOADED,
            "options": _OPTIONS,
        }
        request = Request(
            f"{self._address}/api/chat",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            # Closing the connection, on leaving this block, makes Ollama stop writing.
            with self._opener.open(request, timeout=_TIMEOUT) as response:
                for line in response:
                    part = json.loads(line)
                    if "error" in part:  # it can fail after a good start too
                        raise LanguageModelError(part["error"])
                    yield part["message"]["content"]
                    if part["done"]:
                        return
            raise LanguageModelError("the answer broke off")
        except HTTPError as error:
            if error.code == HTTPStatus.NOT_FOUND:
                raise ModelNotInstalledError(self._name) from error
            raise LanguageModelError(str(error)) from error
        except URLError as error:
            raise ModelNotRunningError(self._address) from error
        except (OSError, HTTPException, ValueError, KeyError, TypeError) as error:
            raise LanguageModelError(str(error)) from error
