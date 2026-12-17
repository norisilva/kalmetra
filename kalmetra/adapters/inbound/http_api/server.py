import socket

import uvicorn
from fastapi import FastAPI

LOOPBACK = "127.0.0.1"


def local_listener(port: int) -> socket.socket:
    """Bound before serving, so a port in use is reported in the user's language."""
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        listener.bind((LOOPBACK, port))
    except OSError:
        listener.close()
        raise
    return listener


def server_config(app: FastAPI) -> uvicorn.Config:
    # A page that follows a stream never ends its request: closing must not wait for it.
    return uvicorn.Config(app, log_level="warning", access_log=False, timeout_graceful_shutdown=1)


def serve(app: FastAPI, listener: socket.socket) -> None:
    try:
        uvicorn.Server(server_config(app)).run(sockets=[listener])
    except KeyboardInterrupt:  # passed on by uvicorn once everything is closed
        pass
