from __future__ import annotations

from typing import Any, Dict, Optional
from pydantic import BaseModel


class SettingsResponse(BaseModel):
    user_profile: Dict[str, Any]
    application_preferences: Dict[str, Any]
    model_configuration: Dict[str, Any]
    storage_info: Dict[str, Any]
    about: Dict[str, Any]


class SettingsUpdateRequest(BaseModel):
    user_profile: Optional[Dict[str, Any]] = None
    application_preferences: Optional[Dict[str, Any]] = None
    model_configuration: Optional[Dict[str, Any]] = None
