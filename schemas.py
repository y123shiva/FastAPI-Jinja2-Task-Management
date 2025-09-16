from pydantic import BaseModel
from typing import Optional, Literal


# User-related schemas
class UserCreate(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str


# Task schemas
class TaskCreate(BaseModel):
    title: str
    description: Optional[str] = None


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[Literal["In Progress", "Failed", "Completed"]] = None


class TaskOut(TaskCreate):
    id: int
    status: Literal["In Progress", "Failed", "Completed"]

    # Use orm_mode to allow compatibility with ORM models
    class Config:
        from_attributes = True
