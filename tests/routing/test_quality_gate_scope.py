"""Keep the reconciled historical scope exact and reject unrelated paths."""

from quality_gate import paths_outside_scope


def test_fabdem_and_declaration_paths_are_allowed():
    paths = [
        "data/elevation/FABDEM_license.txt",
        "data/elevation/FABDEM_readme.txt",
        "data/elevation/binh_thanh_fabdem.meta.json",
        "data/elevation/binh_thanh_fabdem.tif",
        "docs/reports/AI_Declaration.md",
        "requirements-elevation-download.txt",
    ]
    assert paths_outside_scope(paths) == []


def test_unrelated_and_near_match_paths_are_rejected():
    paths = [
        "src/other_team/foo.py",
        "data/elevation/unreviewed.tif",
        "data/elevation/binh_thanh_fabdem.tif.backup",
        "docs/reports/AI_Declaration.md/extra",
        "requirements-elevation-download.txt.extra",
    ]
    assert paths_outside_scope(paths) == paths
