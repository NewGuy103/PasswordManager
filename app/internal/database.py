import asyncio
import typing
import logging

import secrets

from datetime import datetime, UTC
import uuid

from sqlalchemy.pool import AsyncAdaptedQueuePool
from sqlalchemy.ext.asyncio import create_async_engine

from sqlmodel import select, SQLModel, null
from sqlmodel.ext.asyncio.session import AsyncSession


from .config import settings

from ..models.dbtables import PasswordDatabases, Users, UserSessions, PasswordGroups, PasswordEntry
from ..models.common import UserInfo
from ..models.pwdcontext import pwd_context

from ..models.pwdatabases import PwDbPublicGet
from ..models.entries import EntryPublicGet, EntryCreate, EntryUpdate
from ..models.groups import GroupPublicGet, GroupPublicChildren

if typing.TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncEngine


logger: logging.Logger = logging.getLogger("password_manager")
async_engine: "AsyncEngine" = create_async_engine(
    str(settings.SQLALCHEMY_DATABASE_URI), poolclass=AsyncAdaptedQueuePool, echo=False
)


DEFAULT_CHUNK_SIZE: int = 25 * 1024 * 1024  # 25 MiB


class MainDatabase:
    """Main database class.

    `override_engine()` is available for tests or to allow changing
    the database engine before calling `async setup()`.
    """

    def __init__(self, async_engine: "AsyncEngine"):
        self.async_engine: AsyncEngine = async_engine

    def override_engine(self, async_engine: "AsyncEngine"):
        self.async_engine: AsyncEngine = async_engine

    async def setup(self):
        """Sets up the database and runs first-run checks.

        This must be called first before using the child methods.
        """
        # Let Alembic handle creating the schema
        async with self.async_engine.begin() as conn:
            # await conn.run_sync(SQLModel.metadata.drop_all)
            await conn.run_sync(SQLModel.metadata.create_all)

        self.users = UserMethods(self)
        self.sessions = SessionMethods(self)

        self.pw_databases = PasswordDatabaseMethods(self)
        self.groups = PasswordGroupMethods(self)

        self.entries = PasswordEntryMethods(self)

        async with AsyncSession(self.async_engine) as session:
            if not await self.users.check_user_exists(session, settings.FIRST_USER_NAME):
                await self.users.add_user(session, settings.FIRST_USER_NAME, settings.FIRST_USER_PASSWORD)

    async def get_existing_user(self, session: AsyncSession, username: str) -> Users:
        result = await session.exec(select(Users).where(Users.username == username))
        return result.one()
    
    async def close(self):
        await self.async_engine.dispose()


class UserMethods:
    def __init__(self, parent: MainDatabase):
        self.parent = parent
    
    async def check_user_exists(self, session: AsyncSession, username: str) -> bool:
        result = await session.exec(select(Users).where(Users.username == username))
        user: Users | None = result.one_or_none()

        if not user:
            return False
        
        return True
    
    async def add_user(self, session: AsyncSession, username: str, password: str):
        result = await session.exec(select(Users).where(Users.username == username))
        existing_user: Users | None = result.one_or_none()

        if existing_user:
            raise ValueError("user already exists")

        hashed_pw: str = await asyncio.to_thread(pwd_context.hash, password)
        user = Users(username=username, hashed_password=hashed_pw)

        session.add(user)
        await session.commit()

    async def verify_user(self, session: AsyncSession, username: str, password: str) -> bool:
        user: Users = await self.parent.get_existing_user(session, username)
        hash_valid, new_hash = await asyncio.to_thread(pwd_context.verify_and_update, password, user.hashed_password)
        new_hash: str

        if not hash_valid:
            return False

        if new_hash:
            user.hashed_password = new_hash

        session.add(user)
        await session.commit()

        return True

    async def delete_user(self, session: AsyncSession, username: str):
        existing_user: Users = await self.parent.get_existing_user(session, username)

        if username == settings.FIRST_USER_NAME:
            raise ValueError("Cannot delete the admin user defined in the environment")

        # TODO: Make sure api layer logs user out and invalidates all tokens first before doing this
        await session.delete(existing_user)
        await session.commit()


class SessionMethods:
    def __init__(self, parent: MainDatabase):
        self.parent = parent

    async def create_session_token(self, session: AsyncSession, username: str, expiry_date: datetime) -> str:
        date_today: datetime = datetime.now(UTC)
        if date_today > expiry_date:
            raise ValueError("datetime provided has already expired")

        session_token: str = secrets.token_urlsafe(32)
        user: Users = await self.parent.get_existing_user(session, username)

        new_session: UserSessions = UserSessions(
            session_token=session_token, user_id=user.user_id, expiry_date=expiry_date
        )
        session.add(new_session)

        await session.commit()
        return session_token

    async def get_token_info(self, session: AsyncSession, token: str) -> UserInfo:
        result = await session.exec(select(UserSessions).where(UserSessions.session_token == token))
        user_session: UserSessions = result.one()

        userinfo = UserInfo(username=user_session.user.username)
        return userinfo

    async def check_session_validity(self, session: AsyncSession, token: str) -> bool:
        result = await session.exec(select(UserSessions).where(UserSessions.session_token == token))

        user_session: UserSessions | None = result.one_or_none()
        if not user_session:
            return False

        expiry_date: datetime = user_session.expiry_date
        current_date: datetime = datetime.now(UTC)

        is_not_expired: bool = expiry_date > current_date
        return is_not_expired

    async def revoke_session(self, session: AsyncSession, token: str):
        result = await session.exec(select(UserSessions).where(UserSessions.session_token == token))
        user_session: UserSessions = result.one()

        await session.delete(user_session)
        await session.commit()


class PasswordDatabaseMethods:
    def __init__(self, parent: MainDatabase):
        self.parent = parent

    async def create_database(self, session: AsyncSession, username: str, database_name: str) -> PwDbPublicGet:
        user: Users = await self.parent.get_existing_user(session, username)
        new_database: PasswordDatabases = PasswordDatabases(
            database_name=database_name,
            user_id=user.user_id
        )

        session.add(new_database)
        pwdb_id = new_database.database_id
        new_pwdb = PwDbPublicGet(database_name=database_name, database_id=pwdb_id)

        await session.commit()
        await session.reset()

        # Auto-create top-level group
        await self.parent.groups.create_group(session, username, "Root", pwdb_id, parent_id=None)
        return new_pwdb
    
    async def delete_database(self, session: AsyncSession, username: str, database_id: uuid.UUID):
        user: Users = await self.parent.get_existing_user(session, username)

        result = await session.exec(
            select(PasswordDatabases).where(PasswordDatabases.user_id == user.user_id, PasswordDatabases.database_id == database_id)
        )
        pwdatabase = result.one()

        await session.delete(pwdatabase)
        await session.commit()

    async def retrieve_databases(
        self, session: AsyncSession, username: str, amount: int = 100, offset: int = 0
    ) -> list[PwDbPublicGet]:
        user: Users = await self.parent.get_existing_user(session, username)
        result = await session.exec(
            select(PasswordDatabases)
            .where(PasswordDatabases.user_id == user.user_id)
            .limit(amount)
            .offset(offset)
        )

        pwdatabases = result.all()

        pwdb_public_list: list[PwDbPublicGet] = []
        for pw_database in pwdatabases:
            pwdb_public = PwDbPublicGet(
                database_name=pw_database.database_name,
                database_id=pw_database.database_id
            )
            pwdb_public_list.append(pwdb_public)

        return pwdb_public_list

    async def check_database_exists(self, session: AsyncSession, username: str, database_id: uuid.UUID) -> bool:
        user: Users = await self.parent.get_existing_user(session, username)
        result = await session.exec(
            select(PasswordDatabases).where(PasswordDatabases.user_id == user.user_id, PasswordDatabases.database_id == database_id)
        )

        pw_database = result.one_or_none()
        if not pw_database:
            return False

        return True


class PasswordGroupMethods:
    def __init__(self, parent: MainDatabase):
        self.parent = parent

    async def _ensure_pwdatabase_exists(self, session: AsyncSession, username: str, database_id: uuid.UUID):
        user: Users = await self.parent.get_existing_user(session, username)
        result = await session.exec(
            select(PasswordDatabases).where(
                PasswordDatabases.database_id == database_id, PasswordDatabases.user_id == user.user_id
            )
        )
        result.one()  # check if it exists
    
    async def create_group(
        self, session: AsyncSession, username: str, group_name: str,
        database_id: uuid.UUID, parent_id: uuid.UUID | None = None
    ) -> GroupPublicGet:
        # So the 'Root' group can be created without a parent
        if parent_id:
            await self._ensure_pwdatabase_exists(session, username, database_id)

            result2 = await session.exec(
                select(PasswordGroups).where(
                    PasswordGroups.database_id == database_id, PasswordGroups.group_id == parent_id
                )
            )
            parent_model = result2.one()
            existing_parent_id = parent_model.group_id
        else:
            await self._ensure_pwdatabase_exists(session, username, database_id)

            existing_parent_id = None
            result4 = await session.exec(
                select(PasswordGroups).where(
                    PasswordGroups.database_id == database_id, PasswordGroups.parent_id == null()
                )
            )

            root_model = result4.one_or_none()
            if root_model:
                raise RuntimeError(f"Attempted to recreate top-level group for database {database_id}")

        new_group = PasswordGroups(
            group_name=group_name,
            database_id=database_id,
            parent_id=existing_parent_id
        )
        session.add(new_group)

        group_public = GroupPublicGet(
            group_name=group_name,
            parent_id=parent_id,
            group_id=new_group.group_id,
            database_id=database_id
        )

        await session.commit()
        return group_public

    async def get_root_info(self, session: AsyncSession, username: str, database_id: uuid.UUID) -> GroupPublicGet:
        await self._ensure_pwdatabase_exists(session, username, database_id)

        result = await session.exec(
            select(PasswordGroups).where(PasswordGroups.database_id == database_id, PasswordGroups.parent_id == null())
        )
        root_group = result.one()

        model = GroupPublicGet(
            group_name=root_group.group_name,
            parent_id=None,
            group_id=root_group.group_id,
            database_id=database_id
        )
        return model

    async def get_group_info(self, session: AsyncSession, username: str, group_id: uuid.UUID, database_id: uuid.UUID) -> GroupPublicGet:
        await self._ensure_pwdatabase_exists(session, username, database_id)

        result = await session.exec(
            select(PasswordGroups).where(PasswordGroups.database_id == database.database_id, PasswordGroups.group_id == group_id)
        )
        group = result.one()

        if group.parent_id is None:
            # TODO: Evaluate if its a good idea to make it so root cannot be referenced through group id
            return await self.get_root_info(session, username)

        model = GroupPublicGet(
            group_name=group.group_name,
            parent_id=group.parent_id,
            group_id=group.group_id,
            database_id=database_id
        )
        return model
    
    async def get_children_of_root(self, session: AsyncSession, username: str, database_id: uuid.UUID) -> list[GroupPublicChildren]:
        await self._ensure_pwdatabase_exists(session, username, database_id)

        result = await session.exec(
            select(PasswordGroups).where(PasswordGroups.database_id == database_id, PasswordGroups.parent_id == null())
        )
        root_group = result.one()
        child_models: list[GroupPublicChildren] = []

        await session.refresh(root_group)
        for child in root_group.child_groups:
            child_model = GroupPublicChildren(
                group_name=child.group_name, parent_id=child.parent_id,
                group_id=child.group_id, database_id=child.database_id
            )
            child_models.append(child_model)

        return child_models

    async def get_children_of_group(
        self, session: AsyncSession, username: str,
        group_id: uuid.UUID, database_id: uuid.UUID
    ) -> list[GroupPublicChildren]:
        await self._ensure_pwdatabase_exists(session, username, database_id)

        result = await session.exec(
            select(PasswordGroups).where(PasswordGroups.database_id == database_id, PasswordGroups.group_id == group_id)
        )
        group = result.one()

        if group.parent_id is None:
            # TODO: Evaluate if its a good idea to make it so root cannot be referenced through group id
            # Make it so that getting children of /groups/{root_id} is an alias of /groups/
            return await self.get_children_of_root(session, username)

        child_models: list[GroupPublicChildren] = []
        await session.refresh(group)

        for child in group.child_groups:
            child_model = GroupPublicChildren(
                group_name=child.group_name, parent_id=child.parent_id,
                group_id=child.group_id, database_id=child.database_id
            )
            child_models.append(child_model)

        return child_models

    async def delete_group(self, session: AsyncSession, username: str, database_id: uuid.UUID, group_id: uuid.UUID):
        await self._ensure_pwdatabase_exists(session, username, database_id)

        result = await session.exec(
            select(PasswordGroups).where(PasswordGroups.database_id == database_id, PasswordGroups.group_id == group_id)
        )
        group = result.one()

        if group.parent_id is None:
            raise ValueError(f"Cannot delete root group for database {database_id}")

        await session.delete(group)
        await session.commit()

    async def rename_group(
        self, session: AsyncSession, username: str, database_id: uuid.UUID, group_id: uuid.UUID, new_name: str
    ) -> GroupPublicGet:
        await self._ensure_pwdatabase_exists(session, username, database_id)

        result = await session.exec(
            select(PasswordGroups).where(PasswordGroups.database_id == database_id, PasswordGroups.group_id == group_id)
        )
        group = result.one()

        group.group_name = new_name
        session.add(group)

        group_public = GroupPublicGet(
            group_name=new_name, parent_id=group.parent_id,
            group_id=group.group_id, database_id=database_id
        )

        await session.commit()
        return group_public

    async def move_to_new_parent(
        self, session: AsyncSession, username: str, database_id: uuid.UUID,
        group_id: uuid.UUID, new_parent_id: uuid.UUID
    ) -> GroupPublicGet:
        await self._ensure_pwdatabase_exists(session, username, database_id)

        result = await session.exec(
            select(PasswordGroups).where(PasswordGroups.database_id == database_id, PasswordGroups.group_id == group_id)
        )
        group = result.one()

        if group.parent_id is None:
            raise ValueError("group is top-level Root")

        result = await session.exec(
            select(PasswordGroups).where(
                PasswordGroups.database_id == database_id, PasswordGroups.group_id == new_parent_id
            )
        )
        parent_model = result.one()

        group.parent_id = parent_model.group_id
        session.add(group)

        group_public = GroupPublicGet(
            group_name=group.group_name, parent_id=parent_model.group_id,
            group_id=group.group_id, database_id=database_id
        )

        await session.commit()
        return group_public

    async def check_group_exists(self, session: AsyncSession, username: str, database_id: uuid.UUID, group_id: uuid.UUID) -> bool:
        await self._ensure_pwdatabase_exists(session, username, database_id)

        result = await session.exec(
            select(PasswordGroups).where(PasswordGroups.database_id == database_id, PasswordGroups.group_id == group_id)
        )
        group = result.one_or_none()
        if not group:
            return False

        return True

    async def check_group_is_root(self, session: AsyncSession, username: str, database_id: uuid.UUID, group_id: uuid.UUID) -> bool:
        await self._ensure_pwdatabase_exists(session, username, database_id)

        result = await session.exec(
            select(PasswordGroups).where(PasswordGroups.database_id == database_id, PasswordGroups.group_id == group_id)
        )
        group = result.one()  # expect group_id to be valid

        if group.parent_id is not None:
            return False

        return True


class PasswordEntryMethods:
    def __init__(self, parent: MainDatabase):
        self.parent = parent

    async def _get_existing_group(
        self, session: AsyncSession, username: str,
        database_id: uuid.UUID, group_id: uuid.UUID
    ) -> PasswordGroups:
        user: Users = await self.parent.get_existing_user(session, username)
        result = await session.exec(
            select(PasswordGroups)
            .join(PasswordDatabases)
            .where(
                PasswordDatabases.database_id == database_id,
                PasswordDatabases.user_id == user.user_id,
                PasswordGroups.group_id == group_id
            )
        )
        return result.one()
    
    async def _get_entry_from_database(
        self, session: AsyncSession, username: str, database_id: uuid.UUID,
        group_id: uuid.UUID, entry_id: uuid.UUID
    ) -> PasswordEntry:
        user: Users = await self.parent.get_existing_user(session, username)
        stmt = (
            select(PasswordEntry)
            .join(PasswordGroups)
            .join(PasswordDatabases)
            .where(
                PasswordEntry.entry_id == entry_id,
                PasswordEntry.group_id == group_id,
                PasswordGroups.database_id == database_id,
                PasswordDatabases.user_id == user.user_id
            )
        )

        result = await session.exec(stmt)
        return result.one()

    async def create_entry(
        self, session: AsyncSession, username: str, database_id: uuid.UUID, group_id: uuid.UUID, data: EntryCreate
    ) -> EntryPublicGet:
        group: PasswordGroups = await self._get_existing_group(session, username, database_id, group_id)

        url_or_none = str(data.url) if data.url else None
        # TODO: Encrypt password entries so its safer in the database
        new_entry = PasswordEntry(
            title=data.title,
            username=data.username,
            password=data.password,
            url=url_or_none,
            notes=data.notes,
            group_id=group.group_id,
        )
        session.add(new_entry)

        entry_public = EntryPublicGet(
            entry_id=new_entry.entry_id,
            title=data.title,
            username=data.username,
            password=data.password,
            notes=data.notes,
            url=data.url,
            group_id=group_id,
            database_id=database_id,
            created_at=new_entry.created_at,
        )

        await session.commit()
        return entry_public

    async def get_entries_by_group(
        self, session: AsyncSession, username: str, database_id: uuid.UUID,
        group_id: uuid.UUID, amount: int = 100, offset: int = 0
    ) -> list[EntryPublicGet]:
        existing_group: PasswordGroups = await self._get_existing_group(session, username, database_id, group_id)

        result = await session.exec(
            select(PasswordEntry, PasswordGroups)
            .join(PasswordGroups)
            .where(PasswordEntry.group_id == existing_group.group_id)
            .limit(amount)
            .offset(offset)
        )
        entries = result.all()

        entries_public: list[EntryPublicGet] = []
        for entry, group in entries:
            entry_public = EntryPublicGet(
                title=entry.title,
                username=entry.username,
                password=entry.password,
                url=entry.url,
                notes=entry.notes,
                entry_id=entry.entry_id,
                group_id=group.group_id,
                database_id=database_id,
                created_at=entry.created_at,
            )
            entries_public.append(entry_public)

        return entries_public

    async def delete_entry_by_id(
        self, session: AsyncSession, username: str, database_id: uuid.UUID,
        group_id: uuid.UUID, entry_id: uuid.UUID
    ):
        entry = await self._get_entry_from_database(session, username, database_id, group_id, entry_id)

        await session.delete(entry)
        await session.commit()

    async def update_entry_data(
        self, session: AsyncSession, username: str, database_id: uuid.UUID,
        group_id: uuid.UUID, entry_id: uuid.UUID, data: EntryUpdate
    ) -> EntryPublicGet:
        entry = await self._get_entry_from_database(session, username, database_id, group_id, entry_id)
        url_or_none = str(data.url) if data.url else None

        entry.title = data.title
        entry.username = data.username

        entry.password = data.password
        entry.url = url_or_none

        entry.notes = data.notes
        session.add(entry)

        entry_public = EntryPublicGet(
            entry_id=entry.entry_id,
            title=data.title,
            username=data.username,
            password=data.password,
            url=data.url,
            notes=data.notes,
            group_id=entry.group.group_id,
            database_id=database_id,
            created_at=entry.created_at,
        )
        await session.commit()
        return entry_public

    async def check_entry_id_valid(
        self, session: AsyncSession, username: str, database_id: uuid.UUID,
        group_id: uuid.UUID, entry_id: uuid.UUID
    ) -> bool:
        user: Users = await self.parent.get_existing_user(session, username)
        stmt = (
            select(PasswordEntry)
            .join(PasswordGroups)
            .join(PasswordDatabases)
            .where(
                PasswordEntry.entry_id == entry_id,
                PasswordEntry.group_id == group_id,
                PasswordGroups.database_id == database_id,
                PasswordDatabases.user_id == user.user_id
            )
        )

        result = await session.exec(stmt)
        entry = result.one_or_none()

        if not entry:
            return False

        return True


database: MainDatabase = MainDatabase(async_engine)
