"""Browse toolset: direct access to course structure via CourseAPI. No index needed."""

from mcp.server.mcpserver import MCPServer

from canvas_mcp.canvas import CourseAPI


def register(mcp: MCPServer, *, course: CourseAPI, **_) -> None:
    @mcp.tool()
    def list_modules() -> list[dict]:
        """List the course modules in order, with the items in each."""
        return [m.model_dump() for m in course.list_modules()]

    @mcp.tool()
    def get_page(page_id: str) -> dict:
        """Get a course page's full content."""
        return course.get_page(page_id).model_dump()

    # TODO: list_pages, list_assignments, get_assignment, list_files, read_file
