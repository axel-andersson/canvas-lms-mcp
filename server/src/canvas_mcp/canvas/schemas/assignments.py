"""Assignments and assignment groups (no submissions or grades). Docs: assignments.html, assignment_groups.html."""

from datetime import datetime

from pydantic import Field

from canvas_mcp.canvas.schemas.base import CanvasObject, Lockable


class RubricRating(CanvasObject):
    id: str | None = None
    description: str | None = None
    long_description: str | None = None
    points: float | None = None


class RubricCriterion(CanvasObject):
    id: str
    description: str | None = None
    long_description: str | None = None
    points: float | None = None
    ratings: list[RubricRating] = Field(default_factory=list)


class AssignmentObject(Lockable):
    id: int
    name: str
    description: str | None = None  # HTML
    due_at: datetime | None = None  # already reflects the caller's overrides
    updated_at: datetime | None = None
    unlock_at: datetime | None = None
    lock_at: datetime | None = None
    points_possible: float | None = None
    submission_types: list[str] = Field(default_factory=list)
    assignment_group_id: int | None = None
    position: int | None = None
    html_url: str | None = None
    quiz_id: int | None = None
    is_quiz_assignment: bool | None = None
    rubric: list[RubricCriterion] | None = None


class AssignmentGroupObject(CanvasObject):
    id: int
    name: str
    position: int | None = None
    group_weight: float | None = None
    assignments: list[AssignmentObject] | None = None  # only with include[]=assignments
