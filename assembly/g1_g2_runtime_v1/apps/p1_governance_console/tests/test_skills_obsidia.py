"""Les Skills Obsidia respectent le format Agent Skills et ne contiennent ni secret ni promesse d'autorité."""
from __future__ import annotations

import re
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "skills"


def _skills():
    return sorted(p for p in SKILLS.iterdir() if p.is_dir())


def _front(path: Path):
    text = (path / "SKILL.md").read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    assert match, f"{path.name}: frontmatter absent"
    meta = dict(re.findall(r"^(\w+):\s*(.+)$", match.group(1), re.M))
    return meta, text


def test_three_skills_with_valid_frontmatter():
    names = [p.name for p in _skills()]
    assert names == ["obsidia-controle-retour", "obsidia-invariants", "obsidia-mission"]
    for p in _skills():
        meta, _ = _front(p)
        assert meta["name"] == p.name and re.fullmatch(r"[a-z0-9-]{1,64}", meta["name"])
        assert 40 <= len(meta["description"]) <= 1024


def test_skills_have_no_secret_and_never_grant_authority():
    for p in _skills():
        _, text = _front(p)
        assert not re.search(r"github_pat_|ghp_|BEGIN (RSA )?PRIVATE KEY|sk-[A-Za-z0-9]{20}", text)
        assert "KX108" in text
    inv = (SKILLS / "obsidia-invariants" / "SKILL.md").read_text(encoding="utf-8")
    for invariant in ("KX108_ONLY=TRUE", "FRONTEND_AUTHORITY=NONE", "SIGMA_AUTHORITY=CONSULTATIVE_ONLY", "NO_CLIENT_REAL_EFFECT=TRUE"):
        assert invariant in inv


def test_mission_skill_format_matches_what_the_product_asks_for():
    mission = (SKILLS / "obsidia-mission" / "SKILL.md").read_text(encoding="utf-8")
    product = (Path(__file__).resolve().parents[1] / "frontend_product" / "src" / "pages" / "MissionsPage.tsx").read_text(encoding="utf-8")
    block = re.search(r"```json\n(.*?)\n```", mission, re.S).group(1)
    assert block in product, "le format du skill doit être identique à celui que le produit demande aux IA"
