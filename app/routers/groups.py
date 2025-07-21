from fastapi import APIRouter, HTTPException

from ..deps import UserAuthDep, SessionDep, CheckGroupValidDep
from ..internal.database import database
from ..models.common import GenericSuccess
from ..models.groups import GroupCreate, GroupPublicChildren, GroupPublicGet, GroupRename, GroupMove

router = APIRouter(prefix="/groups", tags=["groups"])
group_router = APIRouter(prefix="/{group_id}")



@router.get("/")
async def retrieve_top_level_groups(user: UserAuthDep, session: SessionDep) -> list[GroupPublicChildren]:
    groups: list[GroupPublicChildren] = await database.groups.get_children_of_root(session, user.username)
    return groups


@router.get("/info")
async def retrieve_root_group_info(user: UserAuthDep, session: SessionDep) -> GroupPublicGet:
    return await database.groups.get_root_info(session, user.username)


@router.post("/")
async def create_group(data: GroupCreate, user: UserAuthDep, session: SessionDep) -> GroupPublicGet:
    if not await database.groups.check_group_exists(session, user.username, data.parent_id):
        raise HTTPException(status_code=400, detail="Parent group not found")

    group_created: GroupPublicGet = await database.groups.create_group(
        session, user.username, data.group_name, parent_id=data.parent_id
    )
    return group_created


@group_router.delete("/")
async def delete_group(group_id: CheckGroupValidDep, user: UserAuthDep, session: SessionDep) -> GenericSuccess:
    group_deleted: bool = await database.groups.delete_group(session, user.username, group_id)
    if not group_deleted:
        raise HTTPException(status_code=400, detail="Cannot delete top-level group")

    return {"success": True}


@group_router.put("/")
async def rename_group(
    group_id: CheckGroupValidDep, data: GroupRename, user: UserAuthDep, session: SessionDep
) -> GroupPublicGet:
    group_renamed: GroupPublicGet = await database.groups.rename_group(session, user.username, group_id, data.new_name)
    return group_renamed


@group_router.get("/info")
async def retrieve_group_info(group_id: CheckGroupValidDep, user: UserAuthDep, session: SessionDep) -> GroupPublicGet:
    return await database.groups.get_group_info(session, user.username, group_id)


@group_router.get("/children")
async def get_group_children(
    group_id: CheckGroupValidDep, user: UserAuthDep, session: SessionDep
) -> list[GroupPublicChildren]:
    groups: list[GroupPublicChildren] = await database.groups.get_children_of_group(session, user.username, group_id)
    return groups


@group_router.post("/move")
async def move_to_new_parent(
    group_id: CheckGroupValidDep, data: GroupMove, user: UserAuthDep, session: SessionDep
) -> GroupPublicGet:
    """Moves the current group to a new parent."""
    if await database.groups.check_group_is_root(session, user.username, group_id):
        raise HTTPException(status_code=400, detail="Cannot move the top-level group")

    group_moved: GroupPublicGet | bool = await database.groups.move_to_new_parent(
        session, user.username, group_id, data.new_parent_id
    )
    if not group_moved:
        raise HTTPException(status_code=404, detail="Parent group not found")

    return group_moved
