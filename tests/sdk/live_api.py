import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import uvicorn

from kalmetra.adapters.inbound.http_api.app import create_app
from kalmetra.adapters.inbound.http_api.server import local_listener
from kalmetra.adapters.outbound.settings.json_file import JsonSettingsFile
from kalmetra.adapters.outbound.sqlite.history_reader import SqliteHistoryReader
from kalmetra.adapters.outbound.sqlite.session_store import SqliteSessionStore
from kalmetra.domain.recording import SessionCategory
from kalmetra.application.updates import UpdateChecker
from kalmetra.domain.updates import Release
from kalmetra.i18n.translator import CORE_CATALOG, LocaleCatalogs, load_translator
from tests.fakes import FakeFolder, FakeReleases, fake_game
from tests.history_data import session

RELEASE_PAGE = "https://github.com/norisilva/kalmetra/releases/tag/v0.3.0"
UPGRADE = "python -m pip install --upgrade kalmetra"


@contextmanager
def live_api(directory: Path) -> Iterator[str]:
    """The real API on a free port of 127.0.0.1, over a history of three sessions."""
    with SqliteSessionStore(directory / "kalmetra.db", directory) as store:
        store.replace(str(directory / "a.f1pcap"), "v1", [session("aa", 0), session("bb", 30, track="miami", online=True)])
        store.replace(str(directory / "c.f1pcap"), "v1",
                      [session("cc", 60, finished=False, category=SessionCategory.QUALIFYING)])
    app = create_app(SqliteHistoryReader(directory / "kalmetra.db"), load_translator("en"), version="0.2.0",
                     locales=LocaleCatalogs((CORE_CATALOG,), "en"), dashboard_directory=None,
                     updates=UpdateChecker("0.2.0", FakeReleases(Release("0.3.0", RELEASE_PAGE, "Faster.")), UPGRADE),
                     settings=JsonSettingsFile(directory / "settings.json"), game=fake_game(), folder=FakeFolder())
    listener = local_listener(0)
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started:
            if time.monotonic() > deadline:
                raise TimeoutError("the API did not start")
            time.sleep(0.01)
        yield f"http://127.0.0.1:{listener.getsockname()[1]}"
    finally:
        server.should_exit = True
        thread.join(10)
        listener.close()
