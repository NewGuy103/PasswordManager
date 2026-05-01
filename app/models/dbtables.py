from typing import Optional
import uuid
import secrets

from datetime import datetime, timedelta, UTC
from sqlmodel import Column, SQLModel, Field, DateTime, Relationship, TypeDecorator


class TZDateTime(TypeDecorator):
    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None:
            if not value.tzinfo or value.tzinfo.utcoffset(value) is None:
                raise TypeError("tzinfo is required")
            value = value.astimezone(UTC).replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        if value is not None:
            value = value.replace(tzinfo=UTC)
        return value


class UserBase(SQLModel):
    user_id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    username: str = Field(max_length=30, nullable=False, unique=True, index=True, min_length=1)
    hashed_password: str = Field(max_length=100, nullable=False)


class Users(UserBase, table=True):
    sessions: list["UserSessions"] = Relationship(
        back_populates="user", sa_relationship_kwargs={"lazy": "selectin"}, passive_deletes="all"
    )
    databases: list["PasswordDatabases"] = Relationship(
        back_populates="user", sa_relationship_kwargs={"lazy": "selectin"}, passive_deletes="all"
    )


class UserSessions(SQLModel, table=True):
    session_token: str = Field(primary_key=True, max_length=45, default_factory=lambda: secrets.token_urlsafe(32))
    expiry_date: datetime = Field(
        default_factory=lambda: datetime.now(UTC) + timedelta(15), sa_column=Column(TZDateTime, index=True)
    )

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_column=Column(TZDateTime))
    user_id: uuid.UUID = Field(foreign_key="users.user_id", ondelete="CASCADE")
    user: Users = Relationship(back_populates="sessions", sa_relationship_kwargs={"lazy": "selectin"})


class PasswordDatabases(SQLModel, table=True):
    database_id: uuid.UUID = Field(primary_key=True, default_factory=uuid.uuid4)

    database_name: str = Field(min_length=1, nullable=False)
    user_id: uuid.UUID = Field(foreign_key="users.user_id", ondelete="CASCADE")

    user: Users = Relationship(back_populates="databases", sa_relationship_kwargs={"lazy": "selectin"})
    groups: list["PasswordGroups"] = Relationship(
        back_populates="database", sa_relationship_kwargs={"lazy": "selectin"}, passive_deletes="all"
    )


# Self referential model (https://docs.sqlalchemy.org/en/latest/orm/self_referential.html)
class PasswordGroups(SQLModel, table=True):
    group_id: uuid.UUID = Field(primary_key=True, default_factory=uuid.uuid4)
    group_name: str = Field(min_length=1, nullable=False, index=True)

    database_id: uuid.UUID = Field(foreign_key="passworddatabases.database_id", ondelete="CASCADE")
    parent_id: uuid.UUID | None = Field(foreign_key="passwordgroups.group_id", ondelete="CASCADE")

    # Self-referential relationships
    parent_group: Optional["PasswordGroups"] = Relationship(
        back_populates="child_groups",
        sa_relationship_kwargs={"lazy": "selectin", "remote_side": "PasswordGroups.group_id"},
    )
    child_groups: list["PasswordGroups"] = Relationship(
        back_populates="parent_group", sa_relationship_kwargs={"lazy": "selectin"}, passive_deletes="all"
    )

    # Relationships
    entries: list["PasswordEntry"] = Relationship(
        back_populates="group", sa_relationship_kwargs={"lazy": "selectin"}, passive_deletes="all"
    )
    database: PasswordDatabases = Relationship(back_populates="groups", sa_relationship_kwargs={"lazy": "selectin"})


# TODO: Add metadata and encryption
class PasswordEntry(SQLModel, table=True):
    entry_id: uuid.UUID = Field(primary_key=True, default_factory=uuid.uuid4)
    title: str = Field(nullable=False, index=True)

    username: str = Field(nullable=False, index=True)
    password: str = Field(nullable=False)

    url: str | None = Field(nullable=True)
    notes: str = Field(nullable=False)

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_column=Column(TZDateTime))

    group_id: uuid.UUID = Field(foreign_key="passwordgroups.group_id", ondelete="CASCADE")
    group: PasswordGroups = Relationship(back_populates="entries", sa_relationship_kwargs={"lazy": "selectin"})
