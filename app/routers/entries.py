from fastapi import APIRouter
from pydantic import NonNegativeInt, PositiveInt
from ..deps import UserAuthDep, SessionDep, CheckGroupValidDep, CheckEntryValidDep
from ..internal.database import database
from ..models.common import GenericSuccess
from ..models.entries import EntryPublicGet, EntryCreate, EntryUpdate

# This router is under /groups/{group_id}
router = APIRouter(prefix='/entries')


@router.post('/')
async def create_password_entry(
    group_id: CheckGroupValidDep, data: EntryCreate, 
    user: UserAuthDep, session: SessionDep
) -> EntryPublicGet:
    entry_created: EntryPublicGet = await database.entries.create_entry(
        session, user.username, 
        group_id, data
    )
    return entry_created


@router.get('/')
async def get_group_entries(
    group_id: CheckGroupValidDep, user: UserAuthDep, 
    session: SessionDep, amount: PositiveInt = 100,
    offset: NonNegativeInt = 0
) -> list[EntryPublicGet]:
    entries_public: list[EntryPublicGet] = await database.entries.get_entries_by_group(
        session, user.username, group_id,
        amount=amount, offset=offset
    )
    
    return entries_public


@router.delete('/{entry_id}')
async def delete_password_entry(
    group_id: CheckGroupValidDep, entry_id: CheckEntryValidDep,
    user: UserAuthDep, session: SessionDep
) -> GenericSuccess:
    await database.entries.delete_entry_by_id(
        session, user.username, entry_id
    )
    return {'success': True}


@router.put('/{entry_id}')
async def change_entry_data(
    group_id: CheckGroupValidDep, 
    entry_id: CheckEntryValidDep,
    data: EntryUpdate,
    user: UserAuthDep, session: SessionDep
) -> EntryPublicGet:
    entry_modified: EntryPublicGet = await database.entries.update_entry_data(
        session, user.username,
        entry_id, data
    )
    return entry_modified
