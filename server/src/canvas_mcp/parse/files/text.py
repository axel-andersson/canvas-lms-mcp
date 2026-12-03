"""Plain-text files: code and scripts go in a fenced code block, prose (.md, .txt) as is."""

from canvas_mcp.parse.files.models import FileContent, Section

LANGUAGES: dict[str, str | None] = {  # None: prose, not fenced
    ".py": "python",
    ".sh": "bash",
    ".r": "r",
    ".m": "matlab",
    ".jl": "julia",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".java": "java",
    ".js": "javascript",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".csv": "csv",
    ".tex": "latex",
    ".md": None,
    ".txt": None,
}


def _fence(text: str, language: str) -> str:
    ticks = "```"
    while ticks in text:
        ticks += "`"
    return f"{ticks}{language}\n{text}\n{ticks}"


def extract(data: bytes, language: str | None = "") -> FileContent:
    if b"\x00" in data[:8192]:
        raise ValueError("binary content")
    text = data.decode("utf-8", errors="replace").replace("\r\n", "\n").strip("\n")
    if not text.strip():
        return FileContent()
    body = text if language is None else _fence(text, language)
    return FileContent(sections=[Section(text=body)])
