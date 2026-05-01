import uuid
from typing import Annotated
from pydantic import BaseModel, Field


DatabaseName = Annotated[str, Field(min_length=1)]


class PwDbBase(BaseModel):
    database_name: DatabaseName


class PwDbCreate(PwDbBase):
    pass


class PwDbPublic(PwDbBase):
    database_id: uuid.UUID


class PwDbPublicGet(PwDbPublic):
    pass

