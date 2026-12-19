"""Rebuild the Neo4j graph from MySQL: python -m app.db.rebuild_projection

Safe to run at any time. Use it after the first deployment, after restoring a MySQL backup,
or when outbox events have permanently failed. Recommendations are incomplete while it runs.
"""

import logging
import sys

from app.core.database import SessionLocal
from app.core.graph_client import GraphUnavailable
from app.services.cache_service import CacheService
from app.services.projection_service import rebuild_projection


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    try:
        with SessionLocal() as db:
            people = rebuild_projection(db)
    except GraphUnavailable as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    CacheService.invalidate_all_recommendations()
    print(f"Graph rebuilt from MySQL for {people} people")
    return 0


if __name__ == "__main__":
    sys.exit(main())
