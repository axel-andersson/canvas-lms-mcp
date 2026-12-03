"""`canvas-mcp check`: call every endpoint for the configured course and report what works.

Read-only. Verifies the token, shows which lists this user may use (students often can't
list files or pages), and catches schema mismatches against a real Canvas instance.
Ids for single-object endpoints come from modules first, then from lists, the same way
an agent would discover them.
"""

from dataclasses import dataclass, field
from typing import Any

import httpx

from canvas_mcp.canvas import endpoints as ep
from canvas_mcp.canvas.auth import CanvasAuthError, make_auth
from canvas_mcp.canvas.http import CanvasHTTP, CanvasUnavailable
from canvas_mcp.config import Settings


@dataclass
class Result:
    name: str
    status: str  # ok | unavailable | missing | schema | error | skipped
    detail: str
    raw: Any = None  # JSON as Canvas sent it, when the request succeeded
    schema: type | None = field(default=None, repr=False)


def _describe(out: Any) -> str:
    if isinstance(out, list):
        return f"{len(out)} items"
    for attr in ("title", "name", "display_name"):
        if value := getattr(out, attr, None):
            return f"{value!r}"
    return "ok"


def _first(xs: list, attr: str, **match: str) -> Any:
    for x in xs:
        if all(getattr(x, k, None) == v for k, v in match.items()):
            return getattr(x, attr)
    return None


class Checker:
    def __init__(self, http: CanvasHTTP, course_id: str) -> None:
        self._http = http
        self._course_id = course_id
        self.results: list[Result] = []

    def probe(self, endpoint: type[ep.GetEndpoint] | type[ep.ListEndpoint], **path: Any) -> Any:
        name = endpoint.__name__
        if any(v is None for v in path.values()):
            self.results.append(Result(name, "skipped", "no id found to try"))
            return None
        instance = endpoint(self._http)
        raw = None
        try:
            raw = instance.fetch(course_id=self._course_id, **path)
            out = instance.parse(raw)
        except CanvasUnavailable as e:
            self.results.append(Result(name, "unavailable", str(e)))
        except ep.CanvasSchemaError as e:
            self.results.append(Result(name, "schema", str(e), raw, endpoint.schema))
        except httpx.HTTPStatusError as e:
            body = e.response.text[:120].replace("\n", " ")
            status = "missing" if e.response.status_code == 404 else "error"
            self.results.append(Result(name, status, f"{e.response.status_code} {body}"))
        else:
            self.results.append(Result(name, "ok", _describe(out), raw, endpoint.schema))
            return out
        return None

    def probe_download(self, file: Any) -> None:
        if file is None or not file.url:
            reason = "no file found" if file is None else "file is locked"
            self.results.append(Result("download", "skipped", reason))
            return
        try:
            size = len(self._http.download(file.url))  # never print file.url: it has a verifier
        except (CanvasUnavailable, httpx.HTTPStatusError) as e:
            self.results.append(Result("download", "error", type(e).__name__))
        else:
            self.results.append(Result("download", "ok", f"{size} bytes of {file.display_name!r}"))

    def run(self) -> None:
        self.probe(ep.GetCourse)
        tabs = self.probe(ep.ListTabs) or []
        if tabs:
            self.results[-1].detail = "visible: " + ", ".join(t.id for t in tabs)

        modules = self.probe(ep.ListModules) or []
        items = [i for m in modules for i in (m.items or [])]
        module_id = modules[0].id if modules else None
        self.probe(ep.GetModule, module_id=module_id)
        module_items = self.probe(ep.ListModuleItems, module_id=module_id)
        item_id = module_items[0].id if module_items else None
        self.probe(ep.GetModuleItem, module_id=module_id, item_id=item_id)

        pages = self.probe(ep.ListPages) or []
        self.probe(ep.GetFrontPage)
        slug = _first(items, "page_url", type="Page") or (pages[0].url if pages else None)
        self.probe(ep.GetPage, page_url=slug)

        files = self.probe(ep.ListFiles) or []
        folders = self.probe(ep.ListFolders) or []
        file_id = _first(items, "content_id", type="File") or (files[0].id if files else None)
        file = self.probe(ep.GetFile, file_id=file_id)
        self.probe(ep.GetFileAnyContext, file_id=file_id)
        self.probe(ep.GetFolder, folder_id=folders[0].id if folders else None)
        self.probe_download(file)

        assignments = self.probe(ep.ListAssignments) or []
        assignment_id = _first(items, "content_id", type="Assignment") or (
            assignments[0].id if assignments else None
        )
        self.probe(ep.GetAssignment, assignment_id=assignment_id)
        self.probe(ep.ListAssignmentGroups)

        announcements = self.probe(ep.ListAnnouncements) or []
        self.probe(
            ep.GetAnnouncement, announcement_id=announcements[0].id if announcements else None
        )


def run_check(settings: Settings, dump: bool = False) -> int:
    """Print one line per endpoint. Returns 1 if anything failed unexpectedly, else 0.

    With dump, also write raw responses to <data_dir>/dump/<course_id>/ (see dump.py).
    """
    checker = Checker(CanvasHTTP(settings.base_url, make_auth(settings)), settings.course_id)
    try:
        checker.run()
    except CanvasAuthError as e:
        print(f"auth failed: {e}")
        return 1
    width = max(len(r.name) for r in checker.results)
    for r in checker.results:
        first, *rest = r.detail.splitlines() or [""]
        print(f"{r.status:<12} {r.name:<{width}}  {first}")
        for line in rest:
            print(f"{'':<12} {'':<{width}}  {line}")
    if dump:
        from canvas_mcp.canvas.dump import write_dump

        course = checker.results[0].detail if checker.results[0].status == "ok" else ""
        out = settings.data_dir / "dump" / settings.course_id
        print(
            f"\nwrote {write_dump(checker.results, out, f'Course {settings.course_id} {course}')}"
        )
    failed = [r for r in checker.results if r.status in ("schema", "error")]
    return 1 if failed else 0
