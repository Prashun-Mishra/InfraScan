from typing import Any
from pydantic import BaseModel


class UserPreferencePayload(BaseModel):
    preferences: dict[str, Any]


class UserPreferenceResponse(BaseModel):
    preferences: dict[str, Any]