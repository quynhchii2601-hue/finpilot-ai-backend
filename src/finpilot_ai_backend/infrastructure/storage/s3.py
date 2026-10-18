"""Private S3-compatible object storage adapter."""

import asyncio
from urllib.parse import quote

import boto3
from botocore.config import Config

from finpilot_ai_backend.application.ports.object_storage import ObjectStorage, StoredObject
from finpilot_ai_backend.infrastructure.config import Settings


class S3ObjectStorage(ObjectStorage):
    def __init__(self, settings: Settings) -> None:
        kwargs = {
            "service_name": "s3",
            "region_name": settings.s3_region,
            "config": Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        }
        if settings.s3_endpoint_url:
            kwargs["endpoint_url"] = settings.s3_endpoint_url
        if settings.s3_access_key_id and settings.s3_secret_access_key:
            kwargs["aws_access_key_id"] = settings.s3_access_key_id.get_secret_value()
            kwargs["aws_secret_access_key"] = settings.s3_secret_access_key.get_secret_value()
        self._client = boto3.client(**kwargs)
        public_url = settings.s3_presign_endpoint_url or settings.s3_endpoint_url
        if public_url and public_url != settings.s3_endpoint_url:
            public_kwargs = dict(kwargs, endpoint_url=public_url)
            self._presign_client = boto3.client(**public_kwargs)
        else:
            self._presign_client = self._client
        self._bucket = settings.s3_bucket or "finpilot-documents"

    async def create_upload(
        self, key: str, content_type: str, exact_size: int, expires: int
    ) -> dict[str, object]:
        return await asyncio.to_thread(
            self._presign_client.generate_presigned_post,
            self._bucket,
            key,
            Fields={"Content-Type": content_type},
            Conditions=[
                {"Content-Type": content_type},
                ["content-length-range", exact_size, exact_size],
            ],
            ExpiresIn=expires,
        )

    async def head(self, key: str) -> StoredObject:
        response = await asyncio.to_thread(self._client.head_object, Bucket=self._bucket, Key=key)
        version_id = response.get("VersionId")
        return StoredObject(
            size=int(response["ContentLength"]),
            content_type=response.get("ContentType"),
            version_id=str(version_id) if version_id else None,
        )

    async def read(self, key: str, version_id: str | None, max_bytes: int) -> bytes:
        params: dict[str, object] = {"Bucket": self._bucket, "Key": key}
        if version_id:
            params["VersionId"] = version_id

        def _read() -> bytes:
            response = self._client.get_object(**params)
            body = response["Body"]
            try:
                content = body.read(max_bytes + 1)
            finally:
                body.close()
            if len(content) > max_bytes:
                raise ValueError("Stored document exceeds the configured size limit.")
            return content

        return await asyncio.to_thread(_read)

    async def promote(
        self,
        source_key: str,
        destination_key: str,
        content_type: str,
        source_version_id: str | None = None,
    ) -> str | None:
        copy_source = {"Bucket": self._bucket, "Key": source_key}
        if source_version_id:
            copy_source["VersionId"] = source_version_id
        result = await asyncio.to_thread(
            self._client.copy_object,
            Bucket=self._bucket,
            Key=destination_key,
            CopySource=copy_source,
            MetadataDirective="REPLACE",
            Metadata={"ingested": "true"},
            ContentType=content_type,
        )
        version_id = result.get("VersionId")
        return str(version_id) if version_id else None

    async def presign_download(
        self,
        key: str,
        version_id: str | None,
        filename: str,
        expires: int,
        *,
        inline: bool = False,
    ) -> str:
        params: dict[str, object] = {
            "Bucket": self._bucket,
            "Key": key,
            "ResponseContentDisposition": (
                f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{quote(filename)}"
            ),
        }
        if version_id:
            params["VersionId"] = version_id
        return await asyncio.to_thread(
            self._presign_client.generate_presigned_url,
            "get_object",
            Params=params,
            ExpiresIn=expires,
        )

    async def delete(self, key: str, version_id: str | None = None) -> None:
        params: dict[str, object] = {"Bucket": self._bucket, "Key": key}
        if version_id:
            params["VersionId"] = version_id
        await asyncio.to_thread(self._client.delete_object, **params)
