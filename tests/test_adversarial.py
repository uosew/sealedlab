import csv
from pathlib import Path

import pytest

import sealedlab as sl
from benchmarks.audit import SCENARIOS, accepted
from examples import mlx_case


@pytest.mark.parametrize("kind", SCENARIOS)
@pytest.mark.parametrize("bad", [True, False])
def test_contract(kind, bad):
    assert accepted(kind, 332, bad) is not bad


def test_readme(tmp_path, monkeypatch, capsys):
    readme = Path("README.md").read_text()
    monkeypatch.chdir(tmp_path)
    exec(readme.split("```python\n")[1].split("```")[0], {})  # noqa: S102 - test the documented snippet verbatim
    assert capsys.readouterr().out == readme.split("```text\n")[1].split("```")[0]


@pytest.mark.parametrize(
    "bad", ["", "0" * 63, "f" * 65, "z" * 64, None, 42, "f" * 64 + "\n"]
)
def test_digest(tmp_path, bad):
    p = tmp_path / "a"
    p.write_text("value")
    assert not sl.verify_file(p, bad)


@pytest.mark.parametrize(
    "edit", ["delete", "truncate", "swap", "garbage", "tail", "missing_previous"]
)
def test_log(tmp_path, edit):
    p = tmp_path / "log"
    log = sl.Ledger(p)
    log.append("a", "first")
    first = log.checkpoint()
    log.append("b", "next", expected_head=first)
    pin = log.checkpoint()
    with pytest.raises(ValueError):
        log.append("c", "stale", expected_head=first)
    a, b = p.read_bytes().splitlines(keepends=True)
    p.write_bytes(
        {
            "delete": b"",
            "truncate": a,
            "swap": b + a,
            "garbage": b"{",
            "tail": a + b.replace(b"next", b"edited"),
            "missing_previous": b"{}\n",
        }[edit]
    )
    assert not log.verify_chain(pin)


@pytest.mark.parametrize(
    "raw", ["{}", '{"b":1}', '{"a":1,"a":2}', "[]", "NaN", '{"a":1e999}', ""]
)
def test_bad_submission(tmp_path, raw):
    pin = sl.seal_truth(tmp_path, {"a": 0}, {"a": {}})
    p = tmp_path / "pred"
    p.write_text(raw)
    with pytest.raises(sl.SealViolation):
        sl.commit_predictions(tmp_path, p, pin)
    assert not (tmp_path / "receipt.json").exists()


@pytest.mark.parametrize(
    "file",
    [
        "public_manifest.json",
        "receipt.json",
        "sealed/truth.json",
        "sealed/truth.sha256",
        "pred",
    ],
)
def test_commitment(tmp_path, file):
    pin = sl.seal_truth(tmp_path, {"a": 0}, {"a": {}})
    p = tmp_path / "pred"
    p.write_text('{"a":0}')
    with pytest.raises(sl.SealViolation):
        sl.open_truth(tmp_path, p, pin)
    receipt = sl.commit_predictions(tmp_path, p, pin)
    with pytest.raises(sl.SealViolation):
        sl.commit_predictions(tmp_path, p, pin)
    with pytest.raises(sl.SealViolation):
        sl.seal_truth(tmp_path, {"a": 1}, {"a": {}})
    (tmp_path / file).write_text("{}")
    with pytest.raises(sl.SealViolation):
        sl.open_truth(tmp_path, p, pin, receipt_sha256=receipt)


def test_prediction_mismatch_precedes_reveal(tmp_path, monkeypatch):
    pin = sl.seal_truth(tmp_path, {"a": 0}, {"a": {}})
    p = tmp_path / "pred"
    p.write_text('{"a":0}')
    receipt = sl.commit_predictions(tmp_path, p, pin)
    p.write_text('{"a":9}')
    read = Path.read_bytes

    def guard(path):
        assert path.name != "truth.json"
        return read(path)

    monkeypatch.setattr(Path, "read_bytes", guard)
    with pytest.raises(sl.SealViolation, match="predictions changed"):
        sl.open_truth(tmp_path, p, pin, receipt_sha256=receipt)


def test_mutations_isolated():
    baseline = [1]
    suite = sl.MutationSuite(len, baseline)

    def mutate(x):
        x.append(2)
        return x

    suite.add("a", mutate, expect=2).add("b", mutate, expect=2)
    assert suite.verdict([1]) == 1 and baseline == [1]
    with pytest.raises(ValueError):
        suite.add(" a ", mutate, expect=2)


@pytest.mark.parametrize(
    "check",
    [
        {},
        None,
        {"fired": 0},
        {"available": True},
        {"available": False},
        {"mutation": True},
    ],
)
def test_fail_closed(check):
    probes = {"probe": lambda: check}
    with pytest.raises(RuntimeError):
        sl.enforce(canaries=probes)
    report = sl.environment_report(probes)
    report["status"] = "PASS"
    assert sl.evaluate_envelope({"runtime_guard": report}) != "RUN_VALID"


def test_invalid_reports():
    assert sl.environment_report({})["status"] == "UNAVAILABLE"
    assert sl.environment_report({"bad": lambda: 1 / 0})["status"] == "FAIL"
    assert sl.evaluate_envelope({"runtime_guard": {"status": "PASS"}}) != "RUN_VALID"
    assert (
        sl.environment_report({"a": lambda: {"fired": False}}, support_matrix=[])[
            "status"
        ]
        == "FAIL"
    )


@pytest.fixture
def card_args(tmp_path):
    p = tmp_path / "p"
    a = tmp_path / "a"
    p.write_text("rule")
    a.write_text("data")
    return {
        "title": "result",
        "hypothesis": "question",
        "prereg_path": str(p),
        "prereg_sha256": sl.seal_file(p),
        "verdict": "CONFIRMED",
        "artifacts": [str(a)],
        "artifact_hashes": {str(a): sl.seal_file(a)},
        "does_not_show": ["transfer"],
        "evidence": {"score": 3},
        "runtime_guard": sl.enforce(canaries={"p": lambda: {"fired": False}}),
    }


@pytest.mark.parametrize(
    "change",
    [
        {"stage": "typo"},
        {"evidence": {}},
        {"artifacts": []},
        {"artifact_hashes": {}},
        {"does_not_show": [" "]},
        {"prereg_sha256": "z" * 64},
    ],
)
def test_bad_card(card_args, change):
    with pytest.raises(ValueError):
        sl.ClaimCard(**(card_args | change))


def test_changed_card(card_args, tmp_path):
    card = sl.ClaimCard(**card_args)
    assert card.promotes()
    Path(card.artifacts[0]).unlink()
    assert not card.promotes()
    with pytest.raises(ValueError):
        card.write(tmp_path, "invalid")


def test_no_guard(card_args, tmp_path):
    with pytest.raises(ValueError):
        sl.ClaimCard(**(card_args | {"runtime_guard": {}}))
    card = sl.ClaimCard(**card_args)
    card.runtime_guard.clear()
    assert not card.promotes()
    with pytest.raises(ValueError):
        card.write(tmp_path, "invalid")


def test_pinned_registry(card_args, tmp_path):
    _, p = sl.ClaimCard(**card_args).write(tmp_path, "card")
    reg = sl.Registry(tmp_path / "registry")
    record = sl.Record(
        "H",
        "VALIDATED",
        "READY",
        "COMPLETE",
        claim_card=str(p),
        claim_sha256=sl.seal_file(p),
    )
    record.activate()
    reg.save(record)
    assert reg.active_policies() == [record]
    Path(card_args["artifacts"][0]).write_text("substituted")
    with pytest.raises(sl.PolicyNotAuthorized):
        reg.active_policies()
    p.write_text("{}")
    with pytest.raises(sl.PolicyNotAuthorized):
        reg.load("H")


def test_screening_card_cannot_activate(card_args, tmp_path):
    card = sl.ClaimCard(**(card_args | {"verdict": "PROMISING", "stage": "screening"}))
    _, p = card.write(tmp_path, "card")
    r = sl.Record(
        "H",
        "VALIDATED",
        "READY",
        "COMPLETE",
        claim_card=str(p),
        claim_sha256=sl.seal_file(p),
    )
    with pytest.raises(sl.PolicyNotAuthorized):
        r.activate()
    assert r.policy_status == "INACTIVE"


def test_real_case():
    with open(mlx_case.SOURCE) as f:
        rows = list(csv.DictReader(f))
    changes = mlx_case.analyze(rows)
    assert [sum(v > 0 for v in group) for group in changes.values()] == [6, 1]
    assert mlx_case.judge(changes) == "NOT_PROMISING"
    for altered in (
        rows[:-1],
        rows + [rows[0]],
        rows[:-1] + [rows[-1] | {"score": "nan"}],
    ):
        with pytest.raises(ValueError):
            mlx_case.analyze(altered)


def test_unstable_verdict():
    it = iter(["CONFIRMED", "REJECTED"])
    with pytest.raises(sl.GateDoesNotBite):
        sl.MutationSuite(lambda _: next(it), {}).add(
            "a", dict, expect="REJECTED"
        ).verdict({})


def test_pinned_case_detects_rewrite(tmp_path, monkeypatch):
    path = tmp_path / "altered.csv"
    path.write_bytes(Path(mlx_case.SOURCE).read_bytes() + b"\n")
    monkeypatch.setattr(mlx_case, "SOURCE", str(path))
    with pytest.raises(ValueError, match="unrecognized"):
        mlx_case.run()


def test_positive_digest_and_declared_failure(tmp_path):
    p = tmp_path / "p"
    p.write_text("unchanged")
    assert sl.verify_file(p, sl.seal_file(p))
    with pytest.raises(sl.GateDoesNotBite):
        sl.MutationSuite(lambda _: "CONFIRMED", {}).add(
            "a", dict, expect_not="REJECTED"
        ).verdict({})
