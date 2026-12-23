import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.access import Branch
from app.models.platform import DocumentSequence


def local_today() -> date:
    return datetime.now(ZoneInfo(get_settings().TZ)).date()


async def next_number(db: AsyncSession, doc_type: str, branch: Branch) -> str:
    """Appendix G: TYPE-BRANCH-YEAR-000001, allocated per workspace, branch, type and local year."""
    year = local_today().year
    match = (DocumentSequence.branch_id == branch.id, DocumentSequence.doc_type == doc_type, DocumentSequence.year == year)

    async def bump() -> int | None:
        stmt = update(DocumentSequence).where(*match).values(last_number=DocumentSequence.last_number + 1).returning(DocumentSequence.last_number)
        return (await db.execute(stmt, execution_options={"synchronize_session": False})).scalar_one_or_none()

    number = await bump()
    if number is None:
        try:
            async with db.begin_nested():
                db.add(DocumentSequence(branch_id=branch.id, doc_type=doc_type, year=year, last_number=0))
        except IntegrityError:
            pass  # another request created the first row of the year
        number = await bump()
    return f"{doc_type}-{branch.branch_code}-{year}-{number:06d}"
