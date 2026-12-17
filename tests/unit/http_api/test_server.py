import uvicorn
from fastapi import FastAPI

from kalmetra.adapters.inbound.http_api.server import local_listener, serve


def test_stopping_with_ctrl_c_is_a_clean_end(monkeypatch):
    def interrupted(self, sockets):
        raise KeyboardInterrupt  # uvicorn closes everything, then passes the key press on

    monkeypatch.setattr(uvicorn.Server, "run", interrupted)
    with local_listener(0) as listener:
        serve(FastAPI(), listener)
