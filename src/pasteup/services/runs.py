"""Long jobs run in the background, so the page can show how far they have got.

A batch can take half an hour: upscaling 4x takes a second or two an image,
and preview videos add their encoding for each bundle. Started here, a job runs
on a thread of its own while the page asks after it every second. The
endpoints that answer only once everything is done stay as they are, for API
users.

One run at a time: two would share the CPU, and could write to the same
folders. Runs live in memory only, so a restarted Pasteup has forgotten them;
the page reads that as a run that stopped part way, not as one still going.
"""

from __future__ import annotations

import logging
import secrets
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Callable, Literal

from fastapi import HTTPException
from pydantic import BaseModel

logger = logging.getLogger(__name__)

RunKind = Literal["sheets", "cover", "upscale", "print"]
RunState = Literal["running", "done", "failed"]

# Finished runs kept for the page to collect, the newest last.
KEPT_RUNS = 10


class Progress:
    """Where a job has got to. This one ignores it, for the endpoints that
    answer only at the end; a ``Run`` records it."""

    def bundle(self, number: int, name: str) -> None:
        """Bundle ``number`` (from 1) is starting; the ones before it are done."""

    def step(self, label: str, done: int | None = None, total: int | None = None) -> None:
        """What the current bundle is doing, and how many of its items are done."""


NO_PROGRESS = Progress()


class RunAlreadyGoing(Exception):
    def __init__(self, run: Run) -> None:
        super().__init__(run.run_id)
        self.run = run


@dataclass(eq=False)
class Run(Progress):
    kind: RunKind
    batch: bool
    bundles_total: int
    run_id: str = field(default_factory=lambda: secrets.token_urlsafe(9))
    state: RunState = "running"
    bundles_done: int = 0
    bundle_number: int | None = None
    bundle_name: str | None = None
    step_label: str | None = None
    step_done: int | None = None
    step_total: int | None = None
    result: dict[str, Any] | None = None
    error: str | None = None
    started_at: float = field(default_factory=time.monotonic)
    finished_at: float | None = None
    # The work's thread writes while a request's thread reads.
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def bundle(self, number: int, name: str) -> None:
        with self._lock:
            self.bundles_done = number - 1
            self.bundle_number = number
            self.bundle_name = name
            self.step_label = self.step_done = self.step_total = None

    def step(self, label: str, done: int | None = None, total: int | None = None) -> None:
        with self._lock:
            self.step_label, self.step_done, self.step_total = label, done, total

    def finish(self, result: BaseModel) -> None:
        with self._lock:
            self.result = result.model_dump(mode="json")
            self.bundles_done = self.bundles_total
            self._end("done")

    def fail(self, message: str) -> None:
        with self._lock:
            self.error = message
            self._end("failed")

    def _end(self, state: RunState) -> None:
        self.state = state
        self.finished_at = time.monotonic()
        self.bundle_number = self.bundle_name = None
        self.step_label = self.step_done = self.step_total = None

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "run_id": self.run_id,
                "kind": self.kind,
                "batch": self.batch,
                "status": self.state,
                "bundles_total": self.bundles_total,
                "bundles_done": self.bundles_done,
                "bundle_number": self.bundle_number,
                "bundle_name": self.bundle_name,
                "step": self.step_label,
                "step_done": self.step_done,
                "step_total": self.step_total,
                "elapsed_seconds": round((self.finished_at or time.monotonic()) - self.started_at, 1),
                "result": self.result,
                "error": self.error,
            }


class RunRegistry:
    def __init__(self, *, keep: int = KEPT_RUNS) -> None:
        self._keep = keep
        self._lock = threading.Lock()
        self._runs: OrderedDict[str, Run] = OrderedDict()

    def start(
        self,
        *,
        kind: RunKind,
        batch: bool,
        bundles_total: int,
        work: Callable[[Progress], BaseModel],
    ) -> Run:
        """Start ``work`` on a thread of its own, unless a run is still going."""
        with self._lock:
            going = next((run for run in self._runs.values() if run.state == "running"), None)
            if going is not None:
                raise RunAlreadyGoing(going)
            run = Run(kind=kind, batch=batch, bundles_total=bundles_total)
            self._runs[run.run_id] = run
            while len(self._runs) > self._keep:
                self._runs.popitem(last=False)

        # A daemon, so stopping Pasteup isn't held up by a batch half done.
        threading.Thread(target=_execute, args=(run, work), name=f"pasteup-run-{run.run_id}", daemon=True).start()
        return run

    def get(self, run_id: str) -> Run | None:
        with self._lock:
            return self._runs.get(run_id)

    def latest(self) -> Run | None:
        with self._lock:
            return next(reversed(self._runs.values()), None)


def _execute(run: Run, work: Callable[[Progress], BaseModel]) -> None:
    try:
        run.finish(work(run))
    except HTTPException as exc:
        run.fail(str(exc.detail))
    except Exception as exc:  # A run must end, or the page waits on it forever.
        logger.exception("Run %s stopped with an error", run.run_id)
        run.fail(f"Something went wrong part way through: {exc}")


runs = RunRegistry()
