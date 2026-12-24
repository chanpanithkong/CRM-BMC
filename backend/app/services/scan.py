"""Checks an uploaded file before it is stored (SEC-22): its content, then a virus scan when a scanner is configured."""
import asyncio
import logging
import struct

from app.core.config import get_settings
from app.core.exceptions import AppException, field_error

log = logging.getLogger("crm.api")
CHUNK = 64 * 1024
# What a renamed file starts with: archives and Office files, programs, PDF, pictures.
OTHER_KINDS = (b"PK\x03\x04", b"MZ", b"\x7fELF", b"%PDF", b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"\xd0\xcf\x11\xe0", b"\x1f\x8b", b"Rar!")


class Infected(Exception):
    pass


def require_text(data: bytes) -> None:
    if data.startswith(OTHER_KINDS) or b"\x00" in data:
        raise field_error("file", "This is not a CSV text file. Save it as CSV UTF-8 and try again.", "INVALID_FILE")


async def _ask(data: bytes) -> str:
    s = get_settings()
    reader, writer = await asyncio.open_connection(s.CLAMAV_HOST, s.CLAMAV_PORT)
    try:
        writer.write(b"zINSTREAM\0")
        for i in range(0, len(data), CHUNK):
            part = data[i:i + CHUNK]
            writer.write(struct.pack(">I", len(part)) + part)
            await writer.drain()
        writer.write(struct.pack(">I", 0))
        await writer.drain()
        return (await reader.read(4096)).decode(errors="replace").strip("\0\n ")
    finally:
        writer.close()


async def scan(data: bytes) -> None:
    """Raises Infected, or a 503 when the scanner cannot answer: a file is never accepted unscanned."""
    if not get_settings().CLAMAV_HOST:
        return
    try:
        answer = await asyncio.wait_for(_ask(data), 60)
    except (OSError, asyncio.TimeoutError) as exc:
        answer = type(exc).__name__
    if answer.endswith("FOUND"):
        raise Infected(answer)
    if not answer.endswith("OK"):
        log.error("Virus scanner unavailable: %s", answer)
        raise AppException(503, "SCANNER_UNAVAILABLE", "The virus scanner is not available. Nothing was saved; try again in a few minutes.", "កម្មវិធីស្កេនមេរោគមិនដំណើរការទេ។ គ្មានអ្វីត្រូវបានរក្សាទុកទេ សូមព្យាយាមម្តងទៀតក្នុងរយៈពេលប៉ុន្មាននាទី។")
