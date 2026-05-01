import uuid

from pydantic import BaseModel, AnyUrl, AwareDatetime


class EntryBase(BaseModel):
    title: str
    username: str

    password: str
    url: AnyUrl | None

    notes: str


class EntryCreate(EntryBase):
    pass


class EntryUpdate(EntryBase):
    pass


class EntryPublicGet(EntryBase):
    entry_id: uuid.UUID
    group_id: uuid.UUID
    database_id: uuid.UUID
    created_at: AwareDatetime
