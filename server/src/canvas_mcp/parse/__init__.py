"""Parsing: fetched course models -> formatted text, metadata and links. No network.

parsed = parse(item, ctx)       # one parser per model type (documents.py)
for_agent(parsed)               # Markdown + Links section, for browse tools
for_embedding(parsed)           # Markdown with links reduced to anchor text
"""

from canvas_mcp.parse.documents import parse
from canvas_mcp.parse.models import Link, ParseContext, Parsed
from canvas_mcp.parse.render import for_agent, for_embedding

__all__ = ["Link", "ParseContext", "Parsed", "for_agent", "for_embedding", "parse"]
