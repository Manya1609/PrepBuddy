from pydantic import BaseModel, EmailStr
from uuid import UUID
from typing import Optional
import datetime


class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    target_role: Optional[str] = None
    current_role: Optional[str] = None
    experience_level: Optional[str] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: UUID
    name: str
    email: str
    target_role: Optional[str]
    current_role: Optional[str]
    experience_level: Optional[str]
    partner_id: Optional[UUID]
    created_at: datetime.datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserUpdate(BaseModel):
    name: Optional[str] = None
    target_role: Optional[str] = None
    current_role: Optional[str] = None
    experience_level: Optional[str] = None
