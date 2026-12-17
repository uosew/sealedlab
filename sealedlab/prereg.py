"""Integrity checks relative to digests retained by an independent custodian."""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def valid_sha(value) -> bool:
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def seal_file(path: str | Path) -> str:
    return digest(Path(path).read_bytes())


def verify_file(path: str | Path, expected_sha256: str) -> bool:
    try:
        return valid_sha(expected_sha256) and seal_file(path) == expected_sha256
    except (OSError, ValueError):
        return False


def _encoded(row):
    return json.dumps(row, sort_keys=True, allow_nan=False).encode()


class Ledger:
    """Single-writer log. Keep checkpoint() outside the writer's directory."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def rows(self):
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_bytes().splitlines()]

    @staticmethod
    def _head(rows):
        prev = None
        for row in rows:
            if (
                not isinstance(row, dict)
                or "prev_sha256" not in row
                or row["prev_sha256"] != prev
            ):
                raise ValueError("broken ledger chain")
            if not all(
                isinstance(row.get(k), str) and row[k].strip()
                for k in ("event", "justification", "ts")
            ):
                raise ValueError("invalid ledger row")
            prev = digest(_encoded(row))
        return prev

    def append(self, event, justification, *, expected_head=None, **fields):
        if not all(isinstance(s, str) and s.strip() for s in (event, justification)):
            raise ValueError("event and justification required")
        if {"ts", "prev_sha256"} & fields.keys():
            raise ValueError("reserved field")
        head = self._head(self.rows())
        if expected_head is not None and (
            not valid_sha(expected_head) or head != expected_head
        ):
            raise ValueError("checkpoint mismatch")
        row = dict(
            ts=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            event=event,
            justification=justification.strip(),
            prev_sha256=head,
            **fields,
        )
        data = _encoded(row)
        with self.path.open("a+b") as f:
            if f.tell():
                f.seek(-1, 2)
                if f.read(1) != b"\n":
                    raise ValueError("incomplete ledger line")
            f.write(data + b"\n")
        return row

    def checkpoint(self):
        head = self._head(self.rows())
        if head is None:
            raise ValueError("empty ledger")
        return head

    def verify_chain(self, expected_head):
        try:
            return valid_sha(expected_head) and self.checkpoint() == expected_head
        except (ValueError, OSError, TypeError):
            return False
