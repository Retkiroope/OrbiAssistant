"""remote_server_sse.py — Thread-safe SSE event broadcaster for Orbi Phone Remote.
Streams live engine events (state, messages, steps, timers, info, queue, confirms)
to connected Orbi Android apps and mobile browser clients with instant push delivery.
"""
from __future__ import annotations

import json
import queue
import threading
from typing import Any, Callable


class RemoteEventBus:
    """Thread-safe Server-Sent Events hub for connected Android / LAN clients."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._clients: list[queue.Queue[str | None]] = []

    @property
    def client_count(self) -> int:
        with self._lock:
            return len(self._clients)

    def subscribe(self) -> queue.Queue[str | None]:
        q: queue.Queue[str | None] = queue.Queue(maxsize=128)
        with self._lock:
            self._clients.append(q)
        return q

    def unsubscribe(self, q: queue.Queue[str | None]) -> None:
        with self._lock:
            if q in self._clients:
                self._clients.remove(q)

    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        safe_type = "".join(ch for ch in str(event_type or "message") if ch.isalnum() or ch in ("_", "-", ":"))
        frame = f"event: {safe_type}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
        with self._lock:
            for q in list(self._clients):
                try:
                    q.put_nowait(frame)
                except queue.Full:
                    # Drop oldest unread frame so live updates never stall
                    try:
                        q.get_nowait()
                        q.put_nowait(frame)
                    except Exception:
                        pass

    def close_all(self) -> None:
        """Signal all active SSE connections to terminate cleanly (e.g. server stop or PIN reset)."""
        with self._lock:
            clients = list(self._clients)
        for q in clients:
            try:
                q.put_nowait(None)
            except queue.Full:
                try:
                    q.get_nowait()
                    q.put_nowait(None)
                except Exception:
                    pass


def stream_sse_handler(
    handler,
    bus: RemoteEventBus,
    initial_payload: dict[str, Any] | None = None,
    on_change: Callable[[], None] | None = None,
) -> None:
    """Stream SSE frames until client disconnects or bus.close_all() is called."""
    handler.send_response(200)
    handler.send_header("Content-Type", "text/event-stream; charset=utf-8")
    handler.send_header("Cache-Control", "no-cache, no-store")
    handler.send_header("Connection", "keep-alive")
    handler.send_header("X-Accel-Buffering", "no")
    handler.end_headers()

    q = bus.subscribe()
    if callable(on_change):
        try:
            on_change()
        except Exception:
            pass
    try:
        handler.wfile.write(b": connected\n\n")
        if initial_payload is not None:
            init_frame = f"event: snapshot\ndata: {json.dumps(initial_payload, ensure_ascii=False)}\n\n"
            handler.wfile.write(init_frame.encode("utf-8"))
        handler.wfile.flush()
        while True:
            try:
                frame = q.get(timeout=15.0)
                if frame is None:
                    break
                handler.wfile.write(frame.encode("utf-8"))
                handler.wfile.flush()
            except queue.Empty:
                handler.wfile.write(b": heartbeat\n\n")
                handler.wfile.flush()
    except (BrokenPipeError, ConnectionResetError, OSError):
        pass
    finally:
        bus.unsubscribe(q)
        if callable(on_change):
            try:
                on_change()
            except Exception:
                pass
