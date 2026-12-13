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


def serve(app: FastAPI, listener: socket.socket) -> None:
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
    server.run(sockets=[listener])
