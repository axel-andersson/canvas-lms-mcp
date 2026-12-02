"""Index pipeline: wires sources, extractors, chunker, embedder, stores. Wiring only."""

from canvas_mcp.config import Settings


class IndexPipeline:
    def run(self, rebuild: bool = False) -> None:
        # TODO:
        # 0. if rebuild: clear data_dir; else check_manifest() against current settings
        #    (an incompatible index needs --rebuild). Write manifest when done.
        # 1. for each RawItem from the Canvas source: extract -> Document
        # 2. skip if content_hash unchanged since last run
        # 3. chunk -> embed -> vector store upsert
        # 4. resolve links -> graph edges; queue allowed external URLs
        # 5. crawl queued URLs with the web source (depth-limited), repeat 1-4
        raise NotImplementedError


def build_pipeline(settings: Settings) -> IndexPipeline:
    # TODO: construct components via make_* factories and pass them in
    return IndexPipeline()
