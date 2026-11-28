"""Send process-local notifications from actual LangGraph update events."""

import asyncio
import json
from collections import defaultdict
from collections.abc import AsyncIterator

from agent.workflows import WorkflowKind

RunKey = tuple[WorkflowKind, str]


class RunEvents:
    def __init__(self) -> None:
        self._listeners: dict[RunKey, set[asyncio.Queue[str]]] = defaultdict(set)

    def notify(self, key: RunKey, node: str) -> None:
        for queue in self._listeners.get(key, ()):
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(node)

    async def stream(self, key: RunKey) -> AsyncIterator[str]:
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=1)
        self._listeners[key].add(queue)
        try:
            yield ": connected\n\n"
            while True:
                try:
                    node = await asyncio.wait_for(queue.get(), timeout=12)
                    yield f"event: checkpoint\ndata: {json.dumps({'node': node})}\n\n"
                except TimeoutError:
                    yield ": heartbeat\n\n"
        finally:
            listeners = self._listeners[key]
            listeners.remove(queue)
            if not listeners:
                del self._listeners[key]
