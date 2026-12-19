"""Admits no more requests than there are database connections."""

import asyncio


class OneRequestPerConnection:
    """Without this, a burst stalls the whole process until the pool times out.

    Endpoints run on a fixed set of threads. Requests that are waiting for a connection can
    occupy every thread, while the requests that own the connections need a thread to finish
    and give them back. Waiting here instead costs neither a thread nor a connection.
    """

    def __init__(self, app, connections: int):
        self.app = app
        self.slots = asyncio.Semaphore(connections)

    async def __call__(self, scope, receive, send):
        # Liveness must answer even when every connection is busy.
        if scope["type"] != "http" or scope["path"] == "/health/live":
            return await self.app(scope, receive, send)
        async with self.slots:
            await self.app(scope, receive, send)
