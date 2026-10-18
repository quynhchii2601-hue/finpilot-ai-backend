import io
import warnings

from fastapi import HTTPException, Request
from PIL import Image, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

SUPPORTED_IMAGES = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}


def verify_image(data: bytes, media_type: str) -> None:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as image:
                if image.format != SUPPORTED_IMAGES[media_type]:
                    raise HTTPException(415, "Image does not match its Content-Type.")
                if image.width * image.height > 20_000_000:
                    raise HTTPException(413, "Image exceeds 20 megapixels.")
                if getattr(image, "n_frames", 1) != 1:
                    raise HTTPException(422, "Animated images are not supported.")
                image.verify()
            # JPEG verify() alone does not decode pixels or catch truncated image data.
            with Image.open(io.BytesIO(data)) as image:
                image.load()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(413, "Image dimensions are too large.") from None
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise HTTPException(422, "Invalid or corrupted image.") from None


async def read_image(request: Request, max_bytes: int) -> tuple[bytes, str]:
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type not in SUPPORTED_IMAGES:
        raise HTTPException(415, "Use image/jpeg, image/png or image/webp.")
    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > max_bytes:
            raise HTTPException(413, "Image exceeds the upload size limit.")
        content.extend(chunk)
    data = bytes(content)
    await run_in_threadpool(verify_image, data, media_type)
    return data, media_type
