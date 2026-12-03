"""Base for schemas that mirror Canvas JSON objects.

Schemas declare only the fields we use. Unknown fields are ignored so Canvas
adding fields never breaks us; a declared field going missing fails validation.
Each schema's docstring links the Canvas doc page it was written from.
"""

from pydantic import BaseModel, ConfigDict


class CanvasObject(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class Lockable(CanvasObject):
    """Fields Canvas adds to content a student may not be able to open yet."""

    locked_for_user: bool = False
    lock_explanation: str | None = None  # human-readable, show this instead of the body


class UserDisplay(CanvasObject):
    """Who posted or edited content (the teacher, usually). Only the display name is kept."""

    display_name: str | None = None
