"""Typed Canvas endpoints: each subclass pairs a path with the schema its response must match.

    class GetPage(GetEndpoint[PageObject]):
        path = "/courses/{course_id}/pages/{page_url}"
        schema = PageObject

    page = GetPage(http)(course_id=1, page_url="syllabus")   # -> PageObject

GetEndpoint returns one object, ListEndpoint follows pagination and returns a list.
Path placeholders are filled from keyword arguments; `params` is the query string,
merged over the endpoint's `default_params`.
"""

from typing import Any, ClassVar

from pydantic import ValidationError

from canvas_mcp.canvas.http import CanvasHTTP
from canvas_mcp.canvas.schemas.base import CanvasObject

PathParam = str | int


class CanvasSchemaError(RuntimeError):
    """Canvas returned data that does not match the endpoint's schema."""


class Endpoint[T: CanvasObject]:
    path: ClassVar[str]
    schema: type[T]
    defaults: ClassVar[dict[str, Any]] = {}

    def __init__(self, http: CanvasHTTP) -> None:
        self._http = http

    def default_params(self, path_params: dict[str, PathParam]) -> dict[str, Any]:
        """Query params sent on every call. Override when they depend on path params."""
        return dict(self.defaults)

    def _request(
        self, params: dict[str, Any] | None, path_params: dict[str, PathParam]
    ) -> tuple[str, dict]:
        try:
            path = self.path.format(**path_params)
        except KeyError as e:
            raise TypeError(f"{type(self).__name__} needs path parameter {e}") from None
        return path, {**self.default_params(path_params), **(params or {})}

    def _validate(self, data: Any) -> T:
        try:
            return self.schema.model_validate(data)
        except ValidationError as e:
            raise CanvasSchemaError(
                f"{type(self).__name__}: response does not match {self.schema.__name__}\n{e}"
            ) from e


class GetEndpoint[T: CanvasObject](Endpoint[T]):
    def fetch(self, *, params: dict[str, Any] | None = None, **path_params: PathParam) -> Any:
        """The raw JSON Canvas returned, before validation."""
        path, query = self._request(params, path_params)
        return self._http.get(path, **query)

    def parse(self, raw: Any) -> T:
        return self._validate(raw)

    def __call__(self, *, params: dict[str, Any] | None = None, **path_params: PathParam) -> T:
        return self.parse(self.fetch(params=params, **path_params))


class ListEndpoint[T: CanvasObject](Endpoint[T]):
    def fetch(self, *, params: dict[str, Any] | None = None, **path_params: PathParam) -> list[Any]:
        """The raw JSON of every page, concatenated, before validation."""
        path, query = self._request(params, path_params)
        return list(self._http.get_paginated(path, **query))

    def parse(self, raw: list[Any]) -> list[T]:
        return [self._validate(item) for item in raw]

    def __call__(
        self, *, params: dict[str, Any] | None = None, **path_params: PathParam
    ) -> list[T]:
        return self.parse(self.fetch(params=params, **path_params))
