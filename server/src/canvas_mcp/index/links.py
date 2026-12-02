"""LinkResolver: decide what an extracted link points to."""

from enum import StrEnum

from pydantic import BaseModel


class LinkKind(StrEnum):
    CANVAS = "canvas"  # maps to a Canvas item (page, assignment, file)
    EXTERNAL = "external"  # allowed external URL, may be crawled
    IGNORED = "ignored"


class ResolvedLink(BaseModel):
    kind: LinkKind
    target_id: str | None = None  # item_id for CANVAS/EXTERNAL


class LinkResolver:
    def __init__(self, canvas_base_url: str, course_id: str, allowed_domains: list[str]) -> None:
        self._canvas_base_url = canvas_base_url
        self._course_id = course_id
        self._allowed_domains = allowed_domains

    def resolve(self, href: str, base_url: str) -> ResolvedLink:
        # TODO: /courses/<id>/pages/<slug> -> page:<slug>, /files/<id> -> file:<id>,
        #       allowed domain -> web:<normalized url>, everything else ignored
        raise NotImplementedError
