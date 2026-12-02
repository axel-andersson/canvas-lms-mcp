"""Open one item by ref as parsed text: the step shared by the walker and the browse tools.

Files are downloaded and their contents extracted when skip_reason allows it (not locked,
not audio/video, a supported type, under the size limit). Everything else is get + parse.
"""

from canvas_mcp.canvas import CourseAPI, NotAvailable, get_item
from canvas_mcp.canvas.models import File, Ref
from canvas_mcp.parse import ParseContext, Parsed, parse
from canvas_mcp.parse.files import parse_file, skip_reason

MB = 1024 * 1024


def open_item(course: CourseAPI, ref: Ref, ctx: ParseContext, max_file_bytes: int) -> Parsed:
    """Raises NotAvailable / NotFound like get_item."""
    item = get_item(course, ref)
    if not isinstance(item, File):
        return parse(item, ctx)
    reason = skip_reason(item, max_file_bytes)
    if reason:
        return parse_file(item, None, ctx, skipped=reason)
    try:
        data = course.read_file(item.ref.id)
    except NotAvailable as e:
        return parse_file(item, None, ctx, skipped=f"download failed ({e})")
    return parse_file(item, data, ctx)
