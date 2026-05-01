from fastapi import APIRouter
from pydantic import NonNegativeInt, PositiveInt
from ..deps import CheckPwDatabasePathValidDep, UserAuthDep, SessionDep
from ..internal.database import database
from ..models.common import GenericSuccess, generic_success
from ..models.pwdatabases import PwDbPublicGet, PwDbCreate

router = APIRouter(prefix="/databases", tags=["databases"])
databases_router = APIRouter(prefix="/{database_id}")


@router.get("/")
async def retrieve_databases(
    user: UserAuthDep,
    session: SessionDep,
    amount: PositiveInt = 100,
    offset: NonNegativeInt = 0,
) -> list[PwDbPublicGet]:
    return await database.pw_databases.retrieve_databases(
        session, user.username, amount=amount, offset=offset
    )


@router.post("/")
async def create_database(data: PwDbCreate, user: UserAuthDep, session: SessionDep) -> PwDbPublicGet:
    return await database.pw_databases.create_database(session, user.username, data.database_name)


@databases_router.delete("/")
async def delete_database(database_id: CheckPwDatabasePathValidDep, user: UserAuthDep, session: SessionDep) -> GenericSuccess:
    await database.pw_databases.delete_database(session, user.username, database_id)
    return generic_success()
