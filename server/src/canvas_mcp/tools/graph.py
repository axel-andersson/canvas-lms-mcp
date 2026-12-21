"""MCP tool for looking up course links on demand."""

import json
import logging
import sqlite3
from contextlib import closing
from typing import Literal

from mcp.server.mcpserver import MCPServer

from canvas_mcp.canvas.models import Ref
from canvas_mcp.config import Settings
from canvas_mcp.index.store import db_path
from canvas_mcp.index.store.store import ChunkStore
from canvas_mcp.tools.session import Session

log = logging.getLogger(__name__)


def register(mcp: MCPServer, *, session: Session, settings: Settings) -> None:
    path = db_path(settings.data_dir)

    @mcp.tool(structured_output=False)
    def graph_links(chunk_id: str, direction: Literal["incoming", "outgoing"]) -> str:
        """List links for a chunk_id from search.

        Outgoing lists objects linked from that chunk. Incoming lists the passages
        linking to the object containing that chunk. Results give ref and optional
        pages for use with open when available.
        """
        if not path.is_file():
            return "Link graph is not available. Run canvas-mcp index."

        try:
            with closing(ChunkStore.reader(path, snapshot=True)) as store:
                chunk = store.get(chunk_id)
                if chunk is None or chunk.course_id != settings.course_id:
                    return "Unknown chunk in this course. Run search to get a current chunk_id."

                if direction == "outgoing":
                    links = [
                        {"ref": edge.target}
                        for edge in store.outgoing_edges(chunk.course_id, chunk_id)
                    ]
                else:
                    ref = str(chunk.ref) if chunk.ref else "course"
                    links = _incoming_links(store, chunk.course_id, ref)
        except sqlite3.Error:
            log.exception("Link graph lookup failed")
            return "Link graph could not be read. Run canvas-mcp index."

        for link in links:
            if link["ref"].startswith("web:"):
                session.remember_ref(Ref.parse(link["ref"]))
        return json.dumps(links, ensure_ascii=False)


def _incoming_links(store: ChunkStore, course_id: str, ref: str) -> list[dict[str, str]]:
    links = []
    for edge in store.incoming_edges(course_id, ref):
        source = store.get(edge.source)
        if source is None or source.course_id != course_id:
            continue
        link = {"ref": str(source.ref) if source.ref else "course"}
        if source.parts:
            link["pages"] = source.parts
        links.append(link)
    return links
