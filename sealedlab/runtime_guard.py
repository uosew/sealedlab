"""Fail-closed runtime guard.

A canary is a tiny test for a KNOWN defect of the interpreter/library combination.
If a canary fires, no evidence may be produced on that environment: `enforce()` raises,
and any evidence envelope that lacks a guard report or carries a failed one is
evaluated RUN_INVALID_ENVIRONMENT / EVIDENCE_INCOMPLETE and can never be promoted.

Built-in canary: numpy temporary-elision operand mutation on CPython 3.14 with
numpy < 2.3 (numpy issues #28681, #30435; fixed in numpy 2.3.0). Kept as a
regression canary: the point is the policy, not this one bug.
"""

from __future__ import annotations

import platform
import sys
from collections.abc import Callable

RUN_VALID = "RUN_VALID"
EVIDENCE_INCOMPLETE = "EVIDENCE_INCOMPLETE"
RUN_INVALID_ENVIRONMENT = "RUN_INVALID_ENVIRONMENT"


def _probe_infix(np, n, op):
    """Statements on SEPARATE lines on purpose: numpy's elision heuristic inspects the
    caller's bytecode, and a one-line `a = ...; _ = a ** 2` did not trigger the defect
    (found by this package's own test on a defective interpreter, 2026-09-03)."""
    a = np.full(n, 2.0)
    b = np.full(n, 3.0)
    if op == "**":
        _ = a**2
    elif op == "*":
        _ = a * b
    elif op == "+":
        _ = a + b
    elif op == "-":
        _ = a - b
    elif op == "/":
        _ = a / b
    return bool(a[0] != 2.0)


def _probe_plain(np, n):
    a = np.full(n, 2.0)
    _ = a**2
    return bool(a[0] != 2.0)


def numpy_elision_canary(size_bytes: int = 256 * 1024) -> dict:
    """True in any op field means the operand was MUTATED by an infix operation.
    Two probe layouts are run (module-level function with `n` as argument, and a
    dispatcher); a mutation in either counts."""
    try:
        import numpy as np
    except ImportError:
        return {"available": False}
    n = size_bytes // 8
    res = {"available": True, "numpy": np.__version__}
    for op in ("**", "*", "+", "-", "/"):
        res[op] = _probe_infix(np, n, op)
    res["plain"] = _probe_plain(np, n)
    res["mutation"] = any(res[k] for k in ("**", "*", "+", "-", "/", "plain"))
    return res


DEFAULT_CANARIES: dict[str, Callable[[], dict]] = {
    "numpy_elision": numpy_elision_canary
}


def _state(results):
    failed, missing = [], []
    for name, r in results.items():
        if (
            not isinstance(r, dict)
            or any(
                k in r and type(r[k]) is not bool
                for k in ("mutation", "fired", "available")
            )
            or r.get("mutation")
            or r.get("fired")
        ):
            failed.append(name)
        elif r.get("available") is False:
            missing.append(name)
        elif not ("mutation" in r or "fired" in r):
            failed.append(name)
    return failed, missing


def environment_report(canaries=None, support_matrix=None):
    checks = DEFAULT_CANARIES if canaries is None else canaries
    results = {}
    for name, fn in checks.items():
        try:
            results[name] = fn()
        except Exception as exc:  # noqa: BLE001 - any failed probe must block the run
            results[name] = {"error": type(exc).__name__}
    fired, missing = _state(results)
    rep = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "canaries": results,
        "fired": fired,
        "unavailable": missing,
    }
    if support_matrix is not None:
        py = ".".join(map(str, sys.version_info[:2]))
        npv = results.get("numpy_elision") or {}
        version = npv.get("numpy", "") if isinstance(npv, dict) else ""
        rep["in_support_matrix"] = any(
            py == p
            and isinstance(version, str)
            and (version == nv or version.startswith(nv + "."))
            for p, nv in support_matrix
        )
    rep["status"] = (
        "FAIL"
        if fired or rep.get("in_support_matrix") is False
        else "UNAVAILABLE"
        if missing or not results
        else "PASS"
    )
    return rep


def enforce(strict=True, **kw):
    rep = environment_report(**kw)
    if rep["status"] != "PASS":
        msg = f"runtime guard {rep['status']}: fired={rep['fired']} unavailable={rep['unavailable']}"
        if strict:
            raise RuntimeError(msg)
        print(msg, file=sys.stderr)
    return rep


def evaluate_envelope(envelope):
    g = envelope.get("runtime_guard") if isinstance(envelope, dict) else None
    if not isinstance(g, dict) or "status" not in g or g["status"] == "UNAVAILABLE":
        return EVIDENCE_INCOMPLETE
    if g["status"] != "PASS" or g.get("in_support_matrix", True) is not True:
        return RUN_INVALID_ENVIRONMENT
    checks = g.get("canaries")
    if (
        not isinstance(checks, dict)
        or not checks
        or g.get("fired") != []
        or g.get("unavailable") != []
    ):
        return EVIDENCE_INCOMPLETE
    if _state(checks) != ([], []):
        return RUN_INVALID_ENVIRONMENT
    return RUN_VALID


def is_promotable(envelope):
    return evaluate_envelope(envelope) == RUN_VALID
