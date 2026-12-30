import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_readme_badge_matches_the_version():
    """The badge is hand-written, so it is the one copy that can go stale."""
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    badge = re.search(r"badge/version-([\d.]+)-", (ROOT / "README.md").read_text())
    assert badge, "README has no version badge"
    assert badge.group(1) == version
