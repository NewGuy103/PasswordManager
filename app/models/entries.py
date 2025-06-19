import uuid

from pydantic import BaseModel, AnyUrl


class EntryBase(BaseModel):
    title: str
    username: str

    password: str
    url: AnyUrl

    notes: str


class EntryCreate(EntryBase):
    pass


class EntryUpdate(EntryBase):
    pass


class EntryPublicGet(EntryBase):
    entry_id: uuid.UUID
    group_id: uuid.UUID
