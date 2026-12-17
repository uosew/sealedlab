"""Procedural commitment. Isolate the custodian directory from the solver."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .prereg import digest, valid_sha


class SealViolation(RuntimeError):
    pass


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise SealViolation("duplicate key")
    return result


def _invalid(_):
    raise SealViolation("non-finite value")


def _parse(data):
    try:
        value = json.loads(data, object_pairs_hook=_unique, parse_constant=_invalid)
        json.dumps(value, allow_nan=False)
    except ValueError as exc:
        raise SealViolation("invalid JSON") from exc
    if not isinstance(value, dict) or not value:
        raise SealViolation("nonempty case map required")
    return value


def seal_truth(out_dir, truth, public):
    if (
        not isinstance(truth, dict)
        or not isinstance(public, dict)
        or not truth
        or truth.keys() != public.keys()
    ):
        raise SealViolation("public and private case IDs must agree")
    if not all(isinstance(k, str) and k.strip() for k in truth):
        raise SealViolation("invalid case IDs")
    raw, manifest = [
        json.dumps(d, sort_keys=True, allow_nan=False).encode() for d in (truth, public)
    ]
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    private = out / "sealed"
    if private.exists() or (out / "public_manifest.json").exists():
        raise SealViolation("refusing to overwrite an existing panel")
    private.mkdir(mode=0o700)
    sha = digest(raw)
    (private / "truth.json").write_bytes(raw)
    (private / "truth.sha256").write_bytes(sha.encode())
    (out / "public_manifest.json").write_bytes(manifest)
    return sha


def _predictions(out, pp):
    if (
        pp.is_symlink()
        or not pp.is_file()
        or (out / "sealed").resolve() in pp.resolve().parents
    ):
        raise SealViolation("expected a separate predictions file")
    raw = pp.read_bytes()
    predictions = _parse(raw)
    if predictions.keys() != _parse((out / "public_manifest.json").read_bytes()).keys():
        raise SealViolation("prediction IDs differ from public cases")
    return predictions, digest(raw)


def commit_predictions(out_dir, predictions_path, expected_sha256):
    """Persist a single receipt before reveal. Return its externally pinnable hash."""
    out = Path(out_dir)
    if not valid_sha(expected_sha256):
        raise SealViolation("trusted truth digest required")
    _, sha = _predictions(out, Path(predictions_path))
    payload = json.dumps(
        {
            "predictions_sha256": sha,
            "truth_sha256": expected_sha256,
            "manifest_sha256": digest((out / "public_manifest.json").read_bytes()),
        },
        sort_keys=True,
    ).encode()
    try:
        with (out / "receipt.json").open("xb") as f:
            f.write(payload)
    except FileExistsError as exc:
        raise SealViolation("already committed") from exc
    return digest(payload)


def open_truth(out_dir, predictions_path, expected_sha256=None, *, receipt_sha256=None):
    """Require both external references. Decode only the exact bytes verified."""
    if not valid_sha(expected_sha256) or not valid_sha(receipt_sha256):
        raise SealViolation("pin truth and receipt before opening")
    out = Path(out_dir)
    try:
        raw = (out / "receipt.json").read_bytes()
        if digest(raw) != receipt_sha256:
            raise SealViolation("receipt changed")
        receipt = _parse(raw)
        if receipt.get("truth_sha256") != expected_sha256 or receipt.get(
            "manifest_sha256"
        ) != digest((out / "public_manifest.json").read_bytes()):
            raise SealViolation("panel changed")
        pred, sha = _predictions(out, Path(predictions_path))
        if receipt.get("predictions_sha256") != sha:
            raise SealViolation("predictions changed")
        private = out / "sealed"
        if (private / "truth.sha256").read_bytes().strip() != expected_sha256.encode():
            raise SealViolation("local checksum changed")
        data = (private / "truth.json").read_bytes()
        if digest(data) != expected_sha256:
            raise SealViolation("truth changed")
        truth = _parse(data)
        if truth.keys() != pred.keys():
            raise SealViolation("case mismatch")
        return (
            truth,
            pred,
            dict(receipt, receipt_sha256=receipt_sha256, seal_intact=True),
        )
    except OSError as exc:
        raise SealViolation("missing or unreadable panel file") from exc


def blindness_audit(
    source_paths: list[str | Path], patterns=(r"sealed", r"truth\.json")
) -> list[str]:
    """Lines in the solver sources that mention the sealed truth (comments excluded)."""
    hits = []
    for sp in source_paths:
        for i, line in enumerate(Path(sp).read_text(encoding="utf-8").splitlines(), 1):
            s = line.strip()
            if s.startswith(("#", '"""', "'''")):
                continue
            if any(re.search(p, s) for p in patterns):
                hits.append(f"{Path(sp).name}:{i}: {s}")
    return hits
