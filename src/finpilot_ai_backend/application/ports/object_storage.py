"""Port for private document object storage."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class StoredObject:
    size: int
    content_type: str | None
    version_id: str | None


class ObjectStorage(Protocol):
    async def create_upload(self, key: str, content_type: str, exact_size: int, expires: int): ...

    async def read(self, key: str, version_id: str | None, max_bytes: int) -> bytes: ...

    async def head(self, key: str) -> StoredObject: ...

    async def promote(
        self,
        source_key: str,
        destination_key: str,
        content_type: str,
        source_version_id: str | None = None,
    ) -> str | None: ...

    async def presign_download(
        self,
        key: str,
        version_id: str | None,
        filename: str,
        expires: int,
        *,
        inline: bool = False,
    ) -> str: ...

    async def delete(self, key: str, version_id: str | None = None) -> None: ...
