"""Exercises the production S3 adapter against the MinIO service used by CI."""

import asyncio
import os
from uuid import uuid4

import httpx
import pytest
from botocore.exceptions import ClientError
from pydantic import SecretStr

from finpilot_ai_backend.infrastructure.config import Settings
from finpilot_ai_backend.infrastructure.storage.s3 import S3ObjectStorage


@pytest.mark.asyncio
async def test_s3_adapter_upload_promote_version_and_signed_download():
    endpoint = os.getenv("TEST_S3_ENDPOINT_URL")
    if not endpoint:
        if os.getenv("CI"):
            pytest.fail(
                "CI must configure TEST_S3_ENDPOINT_URL; S3 integration may not be skipped."
            )
        pytest.skip("Set TEST_S3_ENDPOINT_URL to run the MinIO integration test.")
    access_key = os.environ["TEST_S3_ACCESS_KEY_ID"]
    secret_key = os.environ["TEST_S3_SECRET_ACCESS_KEY"]
    bucket = os.getenv("TEST_S3_BUCKET", "finpilot-test-documents")
    settings = Settings(
        _env_file=None,
        environment="test",
        s3_endpoint_url=endpoint,
        s3_presign_endpoint_url=endpoint,
        s3_bucket=bucket,
        s3_access_key_id=SecretStr(access_key),
        s3_secret_access_key=SecretStr(secret_key),
    )
    storage = S3ObjectStorage(settings)
    for attempt in range(30):
        try:
            await asyncio.to_thread(storage._client.head_bucket, Bucket=bucket)
            break
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code")
            if code not in {"404", "NoSuchBucket", "NotFound"}:
                if attempt == 29:
                    raise
                await asyncio.sleep(1)
                continue
            await asyncio.to_thread(storage._client.create_bucket, Bucket=bucket)
            await asyncio.to_thread(
                storage._client.put_bucket_versioning,
                Bucket=bucket,
                VersioningConfiguration={"Status": "Enabled"},
            )
            break
        except Exception:
            if attempt == 29:
                raise
            await asyncio.sleep(1)
    await asyncio.to_thread(
        storage._client.put_bucket_versioning,
        Bucket=bucket,
        VersioningConfiguration={"Status": "Enabled"},
    )
    suffix = uuid4().hex
    key = f"quarantine/integration/{suffix}"
    content = b"%PDF-1.7\nminio integration fixture"
    upload = await storage.create_upload(key, "application/pdf", len(content), 300)
    async with httpx.AsyncClient() as client:
        sent = await client.post(
            upload["url"],
            data=upload["fields"],
            files={"file": ("invoice.pdf", content, "application/pdf")},
        )
        assert sent.status_code in {200, 201, 204}, sent.text
        head = await storage.head(key)
        assert head.size == len(content)
        assert await storage.read(key, head.version_id, 1024) == content
        await asyncio.to_thread(
            storage._client.put_object,
            Bucket=bucket,
            Key=key,
            Body=b"%PDF-1.7\nlate-overwrite",
            ContentType="application/pdf",
        )
        accepted_key = f"accepted/integration/{suffix}"
        accepted_version = await storage.promote(
            key, accepted_key, "application/pdf", head.version_id
        )
        assert accepted_version
        assert await storage.read(accepted_key, accepted_version, 1024) == content
        signed_url = await storage.presign_download(
            accepted_key, accepted_version, "invoice.pdf", 120, inline=True
        )
        downloaded = await client.get(signed_url)
        assert downloaded.status_code == 200
        assert downloaded.content == content
    await storage.delete(key, head.version_id)
    await storage.delete(accepted_key, accepted_version)
