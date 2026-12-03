"""Modules and module items. Never tab-gated: the reliable way to discover content. Docs: modules.html."""

from typing import Any, ClassVar

from canvas_mcp.canvas.endpoints.base import GetEndpoint, ListEndpoint
from canvas_mcp.canvas.schemas import ModuleItemObject, ModuleObject

_INCLUDE = {"include[]": ["items", "content_details"]}


class ListModules(ListEndpoint[ModuleObject]):
    path = "/courses/{course_id}/modules"
    schema = ModuleObject
    defaults: ClassVar[dict[str, Any]] = _INCLUDE


class GetModule(GetEndpoint[ModuleObject]):
    path = "/courses/{course_id}/modules/{module_id}"
    schema = ModuleObject
    defaults: ClassVar[dict[str, Any]] = _INCLUDE


class ListModuleItems(ListEndpoint[ModuleItemObject]):
    path = "/courses/{course_id}/modules/{module_id}/items"
    schema = ModuleItemObject
    defaults: ClassVar[dict[str, Any]] = {"include[]": ["content_details"]}


class GetModuleItem(GetEndpoint[ModuleItemObject]):
    path = "/courses/{course_id}/modules/{module_id}/items/{item_id}"
    schema = ModuleItemObject
    defaults: ClassVar[dict[str, Any]] = {"include[]": ["content_details"]}
