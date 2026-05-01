from functools import lru_cache
from typing import Literal
from pydantic import BaseModel


class UserInfo(BaseModel):
    username: str


class GenericSuccess(BaseModel):
    success: Literal[True]


@lru_cache
def generic_success():
    return GenericSuccess(success=True)
