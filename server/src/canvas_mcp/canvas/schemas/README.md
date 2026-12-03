# Canvas schemas and endpoints

How this client talks to the Canvas REST API.

## Layers

| Layer | Where | Job |
|---|---|---|
| Schemas | `canvas/schemas/` | Pydantic models of the JSON Canvas sends (wire format). |
| Endpoints | `canvas/endpoints/` | One class per Canvas call: a `path`, a `schema`, optional `defaults`. Calling it returns validated schema objects. |
| Domain models | `canvas/models.py` | What our tools and index need. `CanvasCourse` (`course.py`) composes endpoints and maps schemas to these. |

Nothing outside `canvas/` imports schemas or endpoints: everything else depends on `CourseAPI`.

## Writing a schema

- Subclass `CanvasObject` (or `Lockable` for content that can be locked for the student).
- Declare only the fields we use. Unknown fields are ignored, so Canvas adding fields never breaks us; a declared required field going missing fails loudly with `CanvasSchemaError`.
- Make a field required only if Canvas always sends it (ids, names, titles). Everything else is `X | None = None`: the docs rarely say what can be null.
- Use `Field(alias=...)` for keys that aren't valid Python names (Canvas uses `content-type`).
- Name the doc page in the module docstring.
- Don't declare grade, submission or people fields (authors, participants): out of scope.
- File download URLs carry a `verifier` that grants access without auth. Keep them `repr=False` and never pass them to the LLM.

## Writing an endpoint

Subclass `GetEndpoint[Schema]` (one object) or `ListEndpoint[Schema]` (paginated list), set `path` with `{placeholders}`, `schema`, and `defaults` for query params like `include[]`. Override `default_params()` when query params depend on path params (see `ListAnnouncements`).

Students can't use every list: lists whose course tab is hidden (files, pages) raise `CanvasUnavailable`. Single-object endpoints still work, so discover ids from modules and links in HTML.

## Authoritative docs

- Canvas REST API reference: https://canvas.instructure.com/doc/api/index.html. One page per resource, `https://canvas.instructure.com/doc/api/<resource>.html`; each has an endpoint list and an "A X object looks like:" example.
- The docs are moving to https://developerdocs.instructure.com/services/canvas (old URLs redirect after July 2026). It also links an OpenAPI 3 YAML.
- Machine-readable (Swagger 1.2): https://canvas.instructure.com/doc/api/api-docs.json lists resources; each is at `/doc/api/<resource>.json` with endpoint parameters and object models. No nullability info.
- Cross-cutting pages: `file.pagination.html`, `file.throttling.html`, `file.object_ids.html`, `file.endpoint_attributes.html` (the `data-api-endpoint` attributes on links in HTML bodies), `file.oauth.html`.
- Permission and tab-gating behaviour isn't documented; it was verified against the canvas-lms source (https://github.com/instructure/canvas-lms, `app/controllers/`).
