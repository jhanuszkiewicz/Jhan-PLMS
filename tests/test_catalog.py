from pathlib import Path

import yaml

from plms.catalog import criterion_competency, load_catalog, validate_catalog

from .conftest import CATALOG


def _validate(root: Path):
    cat, load_errors = load_catalog(root)
    errors, warnings = validate_catalog(cat)
    return cat, load_errors + errors, warnings


def _edit(path: Path, fn) -> None:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    fn(data)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def test_real_catalog_is_valid():
    cat, errors, warnings = _validate(CATALOG)
    assert errors == []
    assert warnings == []
    assert len(cat.of_kind("task")) >= 5


def test_criterion_mapping_depends_on_method():
    cat, _, _ = _validate(CATALOG)
    a2 = cat.criterion("ta_diagonalize_symmetric", "A2")
    assert criterion_competency(a2, "charpoly") == "eigenspace_basis_2x2"
    assert criterion_competency(a2, "guess_verify") == "eigenvector_check"
    assert criterion_competency(a2, None) is None
    e1 = cat.criterion("te_eigenspace_b", "E1")
    assert criterion_competency(e1, None) == "eigenspace_basis_2x2"


def test_strict_cycle_is_an_error(catalog_copy: Path):
    _edit(
        catalog_copy / "concepts" / "linear_systems.yaml",
        lambda d: d.update(relations=[{
            "type": "builds_on", "target": "eigenspace", "strict": True,
            "rationale": "test", "source": "test",
        }]),
    )
    _edit(
        catalog_copy / "concepts" / "eigenspace.yaml",
        lambda d: d["relations"][0].update(strict=True),
    )
    _, errors, _ = _validate(catalog_copy)
    assert any("strict builds_on cycle" in e for e in errors)


def test_soft_cycle_is_a_warning(catalog_copy: Path):
    _edit(
        catalog_copy / "concepts" / "linear_systems.yaml",
        lambda d: d.update(relations=[{
            "type": "builds_on", "target": "eigenspace", "rationale": "test", "source": "test",
        }]),
    )
    _, errors, warnings = _validate(catalog_copy)
    assert errors == []
    assert any("builds_on cycle" in w for w in warnings)


def test_criterion_competency_must_be_required_by_method(catalog_copy: Path):
    _edit(
        catalog_copy / "tasks" / "t0_diagonalize_a.yaml",
        lambda d: d["methods"][0].update(requires=["eigenspace_basis_2x2"]),
    )
    _, errors, _ = _validate(catalog_copy)
    assert any("'assemble_pd' missing from requires" in e for e in errors)


def test_by_method_must_cover_every_method(catalog_copy: Path):
    _edit(
        catalog_copy / "tasks" / "ta_diagonalize_symmetric.yaml",
        lambda d: d["criteria"][0]["by_method"].pop("guess_verify"),
    )
    _, errors, _ = _validate(catalog_copy)
    assert any("no mapping for method 'guess_verify'" in e for e in errors)


def test_relation_needs_rationale_and_known_target(catalog_copy: Path):
    _edit(
        catalog_copy / "concepts" / "eigenspace.yaml",
        lambda d: d["relations"].append({"type": "builds_on", "target": "nope", "source": "x"}),
    )
    _, errors, _ = _validate(catalog_copy)
    assert any("unknown target 'nope'" in e for e in errors)
    assert any("missing rationale" in e for e in errors)


def test_id_must_match_file_name(catalog_copy: Path):
    _edit(catalog_copy / "concepts" / "eigenspace.yaml", lambda d: d.update(id="other"))
    _, errors, _ = _validate(catalog_copy)
    assert any("must match file name" in e for e in errors)


def test_student_view_hides_rubric_methods_and_solution(plms):
    code, out, _ = plms("show", "ta_diagonalize_symmetric", "--no-solution")
    assert code == 0
    assert "Zdiagonalizuj" in out
    for leak in ("criteria", "accept", "methods", "reference_solution", "description", "$3$"):
        assert leak not in out, leak
