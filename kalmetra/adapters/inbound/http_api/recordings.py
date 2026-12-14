from typing import Annotated

from fastapi import APIRouter, Header

from kalmetra.adapters.inbound.http_api.errors import ApiProblem
from kalmetra.adapters.inbound.http_api.schemas import FolderPath
from kalmetra.application.ports import RecordingsFolder

ASKED = "open-folder"


def recordings_router(folder: RecordingsFolder) -> APIRouter:
    router = APIRouter(prefix="/v1/recordings/folder")

    @router.get("")
    def recordings_folder() -> FolderPath:
        return FolderPath(path=str(folder.path))

    @router.post("/open")
    def open_recordings_folder(x_kalmetra_request: Annotated[str | None, Header()] = None) -> FolderPath:
        """Shows the recordings folder in the file manager of this computer, creating it if it does not exist yet."""
        # A web page cannot send that header here without a CORS preflight, which this API refuses.
        if x_kalmetra_request != ASKED:
            raise ApiProblem(403, "folder-open-not-asked")
        try:
            folder.open()
        except OSError:
            raise ApiProblem(500, "folder-not-opened") from None
        return FolderPath(path=str(folder.path))

    return router
