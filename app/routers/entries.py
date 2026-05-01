from fastapi import APIRouter
from pydantic import NonNegativeInt, PositiveInt

from ..deps import CheckPwDatabaseQueryValidDep, UserAuthDep, SessionDep, CheckGroupValidDep, CheckEntryValidDep
from ..internal.database import database
from ..models.common import GenericSuccess, generic_success
from ..models.entries import EntryPublicGet, EntryCreate, EntryUpdate

# This router is under /groups/{group_id}
router = APIRouter(prefix="/entries")


@router.post("/")
async def create_password_entry(
    group_id: CheckGroupValidDep,
    database_id: CheckPwDatabaseQueryValidDep,
    data: EntryCreate,
    user: UserAuthDep,
    session: SessionDep,
) -> EntryPublicGet:
    return await database.entries.create_entry(session, user.username, database_id, group_id, data)


@router.get("/")
async def get_group_entries(
    group_id: CheckGroupValidDep,
    database_id: CheckPwDatabaseQueryValidDep,
    user: UserAuthDep,
    session: SessionDep,
    amount: PositiveInt = 100,
    offset: NonNegativeInt = 0,
) -> list[EntryPublicGet]:
    return await database.entries.get_entries_by_group(
        session, user.username, database_id, group_id, amount=amount, offset=offset
    )


@router.delete("/{entry_id}")
async def delete_password_entry(
    group_id: CheckGroupValidDep,
    database_id: CheckPwDatabaseQueryValidDep,
    entry_id: CheckEntryValidDep,
    user: UserAuthDep,
    session: SessionDep,
) -> GenericSuccess:
    await database.entries.delete_entry_by_id(session, user.username, database_id, group_id, entry_id)
    return generic_success()


@router.put("/{entry_id}")
async def change_entry_data(
    group_id: CheckGroupValidDep,
    database_id: CheckPwDatabaseQueryValidDep,
    entry_id: CheckEntryValidDep,
    data: EntryUpdate,
    user: UserAuthDep,
    session: SessionDep,
) -> EntryPublicGet:
    return await database.entries.update_entry_data(session, user.username, database_id, group_id, entry_id, data)
