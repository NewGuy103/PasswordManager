from fastapi import APIRouter, HTTPException

from ..deps import CheckPwDatabaseQueryValidDep, UserAuthDep, SessionDep, CheckGroupValidDep
from ..internal.database import database
from ..models.common import GenericSuccess, generic_success
from ..models.groups import GroupCreate, GroupPublicChildren, GroupPublicGet, GroupRename, GroupMove

router = APIRouter(prefix="/groups", tags=["groups"])
group_router = APIRouter(prefix="/{group_id}")



@router.get("/")
async def retrieve_top_level_groups(user: UserAuthDep, session: SessionDep, database_id: CheckPwDatabaseQueryValidDep) -> list[GroupPublicChildren]:
    return await database.groups.get_children_of_root(session, user.username, database_id)


@router.get("/info")
async def retrieve_root_group_info(user: UserAuthDep, session: SessionDep, database_id: CheckPwDatabaseQueryValidDep) -> GroupPublicGet:
    return await database.groups.get_root_info(session, user.username, database_id)


@router.post("/")
async def create_group(data: GroupCreate, database_id: CheckPwDatabaseQueryValidDep, user: UserAuthDep, session: SessionDep) -> GroupPublicGet:
    if not await database.groups.check_group_exists(session, user.username, data.parent_id, database_id):
        raise HTTPException(status_code=400, detail="Parent group not found")

    group_created: GroupPublicGet = await database.groups.create_group(
        session, user.username, data.group_name, database_id,
        parent_id=data.parent_id
    )
    return group_created


@group_router.delete("/")
async def delete_group(
    group_id: CheckGroupValidDep, database_id: CheckPwDatabaseQueryValidDep,
    user: UserAuthDep, session: SessionDep
) -> GenericSuccess:
    if await database.groups.check_group_is_root(session, user.username, database_id, group_id):
        raise HTTPException(status_code=400, detail="Cannot delete top-level group")

    await database.groups.delete_group(session, user.username, database_id, group_id)
    return generic_success()


@group_router.put("/")
async def rename_group(
    group_id: CheckGroupValidDep, database_id: CheckPwDatabaseQueryValidDep,
    data: GroupRename, user: UserAuthDep, session: SessionDep
) -> GroupPublicGet:
    return await database.groups.rename_group(session, user.username, database_id, group_id, data.new_name)


@group_router.get("/info")
async def retrieve_group_info(
    group_id: CheckGroupValidDep, database_id: CheckPwDatabaseQueryValidDep,
    user: UserAuthDep, session: SessionDep
) -> GroupPublicGet:
    return await database.groups.get_group_info(session, user.username, database_id, group_id)


@group_router.get("/children")
async def get_group_children(
    group_id: CheckGroupValidDep, database_id: CheckPwDatabaseQueryValidDep,
    user: UserAuthDep, session: SessionDep
) -> list[GroupPublicChildren]:
    return await database.groups.get_children_of_group(session, user.username, database_id, group_id)


@group_router.post("/move")
async def move_to_new_parent(
    group_id: CheckGroupValidDep, database_id: CheckPwDatabaseQueryValidDep,
    data: GroupMove, user: UserAuthDep, session: SessionDep
) -> GroupPublicGet:
    """Moves the current group to a new parent."""
    if await database.groups.check_group_is_root(session, user.username, database_id, group_id):
        raise HTTPException(status_code=400, detail="Cannot move the top-level group")

    if not await database.groups.check_group_exists(session, user.username, database_id, data.new_parent_id):
        raise HTTPException(status_code=404, detail="Parent group not found")
    
    group_moved: GroupPublicGet = await database.groups.move_to_new_parent(
        session, user.username, database_id,
        group_id, data.new_parent_id
    )

    return group_moved
