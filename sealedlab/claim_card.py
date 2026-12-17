"""A result is a claim card: closed verdict vocabulary, preregistration hash, artifacts,
and a mandatory 'does not show' section. Screening verdicts cannot promote."""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .prereg import valid_sha, verify_file
from .runtime_guard import is_promotable

CONFIRMATORY = ("CONFIRMED", "REJECTED", "INCONCLUSIVE", "NOT_TESTABLE")
SCREENING = ("PROMISING", "NOT_PROMISING", "UNCLEAR")
VERDICTS = CONFIRMATORY + SCREENING


@dataclass
class ClaimCard:
    title: str
    verdict: str
    prereg_path: str
    prereg_sha256: str
    hypothesis: str
    evidence: dict = field(default_factory=dict)  # numbers, with their artifact paths
    artifacts: list[str] = field(default_factory=list)
    does_not_show: list[str] = field(default_factory=list)
    stage: str = "confirmatory"  # or "screening"
    date: str = field(default_factory=lambda: time.strftime("%Y-%m-%d"))

    runtime_guard: dict = field(default_factory=dict)
    artifact_hashes: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        self.validate()

    def validate(self):
        if self.stage not in ("screening", "confirmatory"):
            raise ValueError("invalid stage")
        if (
            not isinstance(self.artifacts, list)
            or not isinstance(self.artifact_hashes, dict)
            or not self.artifacts
            or len(set(self.artifacts)) != len(self.artifacts)
            or set(self.artifacts) != set(self.artifact_hashes)
        ):
            raise ValueError("provide a pinned hash for each artifact")
        if not all(
            isinstance(k, str) and k.strip() and valid_sha(v)
            for k, v in self.artifact_hashes.items()
        ):
            raise ValueError("invalid artifact or digest")
        if not isinstance(self.evidence, dict) or not self.evidence:
            raise ValueError("evidence required")
        json.dumps(self.evidence, allow_nan=False)
        if not all(
            isinstance(x, str) and x.strip()
            for x in (self.title, self.hypothesis, self.prereg_path)
        ):
            raise ValueError("empty claim fields")
        if self.verdict not in VERDICTS:
            raise ValueError(f"verdict {self.verdict!r} not in {VERDICTS}")
        if self.stage == "screening" and self.verdict not in SCREENING:
            raise ValueError(
                "a screening stage can only yield PROMISING / NOT_PROMISING / UNCLEAR"
            )
        if self.stage == "confirmatory" and self.verdict not in CONFIRMATORY:
            raise ValueError(
                "a confirmatory stage yields CONFIRMED / REJECTED / INCONCLUSIVE / NOT_TESTABLE"
            )
        if (
            not isinstance(self.does_not_show, list)
            or not self.does_not_show
            or not all(isinstance(x, str) and x.strip() for x in self.does_not_show)
        ):
            raise ValueError("a claim card must say what it does NOT show")
        if not valid_sha(self.prereg_sha256):
            raise ValueError("a claim card must carry the preregistration hash")

        if self.verdict == "CONFIRMED" and not is_promotable(
            {"runtime_guard": self.runtime_guard}
        ):
            raise ValueError("confirmed card requires passing runtime guard")
        self.verify_files()

    def verify_files(self):
        if not verify_file(self.prereg_path, self.prereg_sha256):
            raise ValueError("preregistration missing or changed")
        for path, sha in self.artifact_hashes.items():
            if not verify_file(path, sha):
                raise ValueError("artifact missing or changed")

    def promotes(self) -> bool:
        try:
            self.validate()
        except (ValueError, TypeError):
            return False
        return self.stage == "confirmatory" and self.verdict == "CONFIRMED"

    def to_markdown(self) -> str:
        self.validate()
        ev = "\n".join(f"| {k} | {v} |" for k, v in self.evidence.items())
        dns = "\n".join(f"- {x}" for x in self.does_not_show)
        arts = (
            "\n".join(
                f"- `{a}` SHA-256 `{self.artifact_hashes[a]}`" for a in self.artifacts
            )
            or "- (none)"
        )
        return (
            f"# Claim card — {self.title}\n\n**Date:** {self.date}\n\n**Preregistration:** `{self.prereg_path}` sha256 `{self.prereg_sha256}`\n\n"
            f"**Stage:** {self.stage}\n\n## Verdict: **{self.verdict}**\n\n**Hypothesis.** {self.hypothesis}\n\n"
            f"| measure | value |\n|---|---|\n{ev}\n\n## Artifacts\n{arts}\n\n## What this does NOT show\n{dns}\n"
        )

    def write(self, directory: str | Path, stem: str) -> tuple[Path, Path]:
        if not stem or Path(stem).name != stem:
            raise ValueError("invalid stem")
        d = Path(directory)
        d.mkdir(parents=True, exist_ok=True)
        md = d / f"{stem}.md"
        js = d / f"{stem}.json"
        inputs = {Path(p).resolve() for p in [self.prereg_path, *self.artifacts]}
        if any(p.resolve() in inputs or p.is_symlink() for p in (js, md)):
            raise ValueError("output overlaps evidence or is a symlink")
        md.write_text(self.to_markdown(), encoding="utf-8")
        js.write_text(json.dumps(asdict(self), indent=1), encoding="utf-8")
        return md, js
