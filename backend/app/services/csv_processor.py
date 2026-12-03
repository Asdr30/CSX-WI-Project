from __future__ import annotations

import asyncio
import csv
import io
from dataclasses import asdict, dataclass

from pydantic import ValidationError

from app.db.database import SessionLocal
from app.schemas.ingest import IngestRequest
from app.services.pipeline import (
    lead_to_ingest_response,
    process_lead,
)


REQUIRED_CSV_HEADERS = {"source", "raw_text"}
OPTIONAL_CSV_HEADERS = {"external_id"}
MAX_CSV_ROWS = 50
MAX_CONCURRENT_ROWS = 3
MIN_SECONDS_BETWEEN_STARTS = 0.5


@dataclass
class CsvRowResult:
    row_number: int
    success: bool
    lead_id: str | None = None
    status: str | None = None
    is_duplicate: bool = False
    error: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


class AsyncRateLimiter:
    """Starts at most one new row every configured interval."""

    def __init__(self, minimum_interval: float) -> None:
        self.minimum_interval = minimum_interval
        self._lock = asyncio.Lock()
        self._next_allowed_time = 0.0

    async def wait_for_turn(self) -> None:
        loop = asyncio.get_running_loop()

        async with self._lock:
            now = loop.time()
            wait_seconds = max(0.0, self._next_allowed_time - now)
            self._next_allowed_time = max(
                now,
                self._next_allowed_time,
            ) + self.minimum_interval

        if wait_seconds > 0:
            await asyncio.sleep(wait_seconds)


def parse_csv_rows(file_content: bytes) -> list[dict[str, str]]:
    """Decode and validate a CSV file before any lead processing starts."""

    try:
        text = file_content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError(
            "CSV must be UTF-8 encoded."
        ) from error

    reader = csv.DictReader(io.StringIO(text))

    if not reader.fieldnames:
        raise ValueError("CSV is missing a header row.")

    headers = {header.strip() for header in reader.fieldnames if header}

    missing_headers = REQUIRED_CSV_HEADERS - headers
    unsupported_headers = headers - (
        REQUIRED_CSV_HEADERS | OPTIONAL_CSV_HEADERS
    )

    if missing_headers:
        raise ValueError(
            f"CSV is missing required headers: {sorted(missing_headers)}"
        )

    if unsupported_headers:
        raise ValueError(
            f"CSV contains unsupported headers: {sorted(unsupported_headers)}"
        )

    rows = list(reader)

    if not rows:
        raise ValueError("CSV contains no lead rows.")

    if len(rows) > MAX_CSV_ROWS:
        raise ValueError(
            f"CSV exceeds the maximum of {MAX_CSV_ROWS} rows."
        )

    return rows


async def _process_csv_row(
    row_number: int,
    row: dict[str, str],
    semaphore: asyncio.Semaphore,
    rate_limiter: AsyncRateLimiter,
) -> CsvRowResult:
    """Process one row without allowing its failure to stop the batch."""

    async with semaphore:
        try:
            request = IngestRequest(
                source=(row.get("source") or "").strip(),
                raw_text=(row.get("raw_text") or "").strip(),
                external_id=(row.get("external_id") or "").strip() or None,
            )

        except ValidationError as error:
            return CsvRowResult(
                row_number=row_number,
                success=False,
                error=str(error),
            )

        await rate_limiter.wait_for_turn()

        db = SessionLocal()

        try:
            lead = await process_lead(db, request)
            response = lead_to_ingest_response(lead)

            return CsvRowResult(
                row_number=row_number,
                success=True,
                lead_id=str(response.lead_id),
                status=response.status.value,
                is_duplicate=lead.is_duplicate,
            )

        except Exception as error:
            db.rollback()

            return CsvRowResult(
                row_number=row_number,
                success=False,
                error=str(error),
            )

        finally:
            db.close()


async def process_csv_batch(file_content: bytes) -> list[dict]:
    """
    Process a validated CSV with controlled concurrency and rate limiting.

    A failed row is returned as a failed result; it never stops other rows.
    """

    rows = parse_csv_rows(file_content)

    semaphore = asyncio.Semaphore(MAX_CONCURRENT_ROWS)
    rate_limiter = AsyncRateLimiter(MIN_SECONDS_BETWEEN_STARTS)

    tasks = [
        _process_csv_row(
            row_number=index,
            row=row,
            semaphore=semaphore,
            rate_limiter=rate_limiter,
        )
        for index, row in enumerate(rows, start=2)
    ]

    results = await asyncio.gather(*tasks)

    return [result.to_dict() for result in results]
