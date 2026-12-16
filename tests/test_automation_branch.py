from automation.ci.validate_branch import validate_branch
from automation.ci.validate_pr import validate_pr_body
from automation.config import REQUIRED_PR_SECTIONS


def test_branch_naming_accepts_valid():
    ok, _ = validate_branch("feat/42-add-evals")
    assert ok
    ok, _ = validate_branch("sec/bump-deps")
    assert ok


def test_branch_naming_rejects_invalid():
    ok, msg = validate_branch("Feature/Bad")
    assert not ok
    assert "must match" in msg


def test_main_exempt():
    ok, _ = validate_branch("main")
    assert ok


def test_pr_body_requires_sections():
    errors = validate_pr_body("just a body")
    assert len(errors) == len(REQUIRED_PR_SECTIONS)


def test_pr_body_ok_with_template_headings():
    body = "\n".join(REQUIRED_PR_SECTIONS)
    assert validate_pr_body(body) == []
