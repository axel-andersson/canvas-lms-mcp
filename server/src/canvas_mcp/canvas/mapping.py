"""Canvas schemas (wire format) -> domain models. Pure functions, no network."""

from canvas_mcp.canvas import schemas as s
from canvas_mcp.canvas.models import (
    Announcement,
    Assignment,
    Attachment,
    Course,
    File,
    Kind,
    Module,
    ModuleItem,
    Page,
    Ref,
    RubricCriterion,
    RubricRating,
)

# Module item types we can open, and where their id lives.
_ITEM_KINDS = {"Page": Kind.PAGE, "File": Kind.FILE, "Assignment": Kind.ASSIGNMENT}


def clean(text: str | None) -> str | None:
    """Collapse whitespace (Canvas titles contain non-breaking spaces)."""
    return " ".join(text.split()) if text is not None else None


def _str(value: int | None) -> str | None:
    return str(value) if value is not None else None


def course(c: s.CourseObject, tabs: list[s.TabObject]) -> Course:
    return Course(
        id=str(c.id),
        name=clean(c.name) or "",
        code=clean(c.course_code),
        syllabus_html=c.syllabus_body,
        default_view=c.default_view,
        time_zone=c.time_zone,
        start_at=c.start_at,
        end_at=c.end_at,
        sections=[t.id for t in sorted(tabs, key=lambda t: t.position or 0) if not t.hidden],
    )


def module_item(i: s.ModuleItemObject) -> ModuleItem:
    kind = _ITEM_KINDS.get(i.type)
    item_id = i.page_url if kind is Kind.PAGE else _str(i.content_id)
    details = i.content_details
    return ModuleItem(
        title=clean(i.title) or "",
        type=i.type,
        target=Ref(kind=kind, id=item_id) if kind and item_id else None,
        external_url=i.external_url,
        indent=i.indent,
        due_at=details.due_at if details else None,
        locked=details.locked_for_user if details else False,
        lock_explanation=details.lock_explanation if details else None,
    )


def module(m: s.ModuleObject, items: list[s.ModuleItemObject]) -> Module:
    return Module(
        ref=Ref(kind=Kind.MODULE, id=str(m.id)),
        name=clean(m.name) or "",
        position=m.position,
        unlock_at=m.unlock_at,
        state=m.state,
        items=[module_item(i) for i in items],
    )


def page(p: s.PageObject) -> Page:
    return Page(
        ref=Ref(kind=Kind.PAGE, id=p.url),
        title=clean(p.title) or "",
        body_html=p.body,
        url=p.html_url,
        author=clean(p.last_edited_by.display_name) if p.last_edited_by else None,
        updated_at=p.updated_at,
        front_page=p.front_page,
        locked=p.locked_for_user,
        lock_explanation=p.lock_explanation,
    )


def _rubric(criteria: list[s.RubricCriterion] | None) -> list[RubricCriterion]:
    return [
        RubricCriterion(
            description=c.description,
            long_description=c.long_description,
            points=c.points,
            ratings=[
                RubricRating(
                    description=r.description, long_description=r.long_description, points=r.points
                )
                for r in c.ratings
            ],
        )
        for c in criteria or []
    ]


def assignment(a: s.AssignmentObject) -> Assignment:
    return Assignment(
        ref=Ref(kind=Kind.ASSIGNMENT, id=str(a.id)),
        title=clean(a.name) or "",
        description_html=a.description,
        due_at=a.due_at,
        unlock_at=a.unlock_at,
        lock_at=a.lock_at,
        points=a.points_possible,
        submission_types=a.submission_types,
        group_id=_str(a.assignment_group_id),
        url=a.html_url,
        updated_at=a.updated_at,
        rubric=_rubric(a.rubric),
        locked=a.locked_for_user,
        lock_explanation=a.lock_explanation,
    )


def announcement(a: s.AnnouncementObject) -> Announcement:
    return Announcement(
        ref=Ref(kind=Kind.ANNOUNCEMENT, id=str(a.id)),
        title=clean(a.title) or "",
        message_html=a.message,
        author=clean(a.author.display_name) if a.author else None,
        posted_at=a.posted_at,
        url=a.html_url,
        attachments=[
            Attachment(
                ref=Ref(kind=Kind.FILE, id=str(f.id)),
                name=f.display_name or f.filename or "",
                content_type=f.content_type,
            )
            for f in a.attachments
            if f.id is not None
        ],
        # On a discussion topic, locked usually means "closed for comments", not hidden
        # content. Only treat it as locked when Canvas withholds the message.
        locked=a.locked_for_user and a.message is None,
        lock_explanation=a.lock_explanation if a.message is None else None,
    )


def file(f: s.FileObject, html_url: str | None = None) -> File:
    return File(
        ref=Ref(kind=Kind.FILE, id=str(f.id)),
        name=clean(f.display_name) or "",
        content_type=f.content_type,
        size=f.size,
        folder_id=_str(f.folder_id),
        updated_at=f.updated_at,
        url=html_url,
        media=f.media_entry_id is not None or (f.mime_class in ("video", "audio")),
        locked=f.locked_for_user,
        lock_explanation=f.lock_explanation,
    )
