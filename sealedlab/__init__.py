"""sealedlab — discipline as code for computational experiments.

Six small, independent pieces, each of which exists because a specific failure
happened in a real research repository and was caught (or not) by it:

- prereg:        hash a preregistration BEFORE any run; verify it before scoring.
- sealed_panel:  seal ground truth with a hash, hash predictions before opening it,
                 scan the solver source for references to the sealed file.
- mutation:      a verdict is not trusted until every gate has been broken on purpose
                 and the verdict changed. A gate that does not bite is not a gate.
- claim_card:    a result is a card with a Verdict from a closed vocabulary, the
                 preregistration hash, the artifacts, and a mandatory
                 'what this does NOT show' section.
- registry:      four independent status axes; a policy cannot be ACTIVE unless the
                 claim is VALIDATED, the evidence COMPLETE and the implementation READY.
- runtime_guard: run canaries for known interpreter/library defects and refuse to
                 produce evidence on an unverified environment (fail closed).
"""

from .claim_card import VERDICTS, ClaimCard
from .mutation import GateDoesNotBite, MutationSuite
from .prereg import Ledger, seal_file, verify_file
from .registry import PolicyNotAuthorized, Record, Registry
from .runtime_guard import (
    enforce,
    environment_report,
    evaluate_envelope,
    numpy_elision_canary,
)
from .sealed_panel import (
    SealViolation,
    blindness_audit,
    commit_predictions,
    open_truth,
    seal_truth,
)

__version__ = "0.2.0"
__all__ = [
    "VERDICTS",
    "ClaimCard",
    "GateDoesNotBite",
    "Ledger",
    "MutationSuite",
    "PolicyNotAuthorized",
    "Record",
    "Registry",
    "SealViolation",
    "blindness_audit",
    "commit_predictions",
    "enforce",
    "environment_report",
    "evaluate_envelope",
    "numpy_elision_canary",
    "open_truth",
    "seal_file",
    "seal_truth",
    "verify_file",
]
