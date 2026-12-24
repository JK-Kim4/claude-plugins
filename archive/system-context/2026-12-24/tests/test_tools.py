"""python3 -m unittest discover -s tests  (이 스킬 폴더에서)"""
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
SOURCES_MD = """# 원천
## 읽는 법
`code` 저장소. `docs` 문서.
## 함정
없음
## 하지 않는 호출
없음
## 믿는 순서
코드, 문서
"""


def call(script, *args):
    p = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                    "-c", "init.defaultBranch=main", *args], cwd=cwd, check=True, capture_output=True)


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.repos = self.dir / "repos"
        self.repos.mkdir()
        self.profile_dir = self.dir / "acme-context"
        self.profile_dir.mkdir()
        self.profile = {
            "format": 1, "name": "acme", "output": "docs/context.md",
            "repos": {"roots": [str(self.repos)], "extra": [], "github_orgs": []},
            "sources": [
                {"id": "code", "name": "코드", "when": "always", "checked": date.today().isoformat()},
                {"id": "docs", "name": "문서", "when": "정책이 걸릴 때", "checked": None},
            ],
        }
        self.save()

    def save(self, notes=SOURCES_MD):
        (self.profile_dir / "profile.json").write_text(json.dumps(self.profile, ensure_ascii=False), encoding="utf-8")
        (self.profile_dir / "sources.md").write_text(notes, encoding="utf-8")


class ProfileTest(Base):
    def check(self):
        return call("context_tool.py", "check-profile", self.profile_dir)

    def test_valid_profile_warns_about_untested_source(self):
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("docs: 읽기를 시험한 적 없음", out)

    def test_unknown_format_version(self):
        self.profile["format"] = 2
        self.save()
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("format이 2", out)

    def test_source_without_reading_instructions(self):
        self.save(SOURCES_MD.replace("`docs` 문서.", ""))
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("`docs` 읽는 법이 없음", out)

    def test_missing_heading_and_missing_folder(self):
        self.profile["repos"]["roots"].append(str(self.dir / "nope"))
        self.save(SOURCES_MD.replace("## 믿는 순서", "## 기타"))
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("믿는 순서", out)
        self.assertIn("nope 폴더 없음", out)

    def test_english_headings(self):
        notes = SOURCES_MD
        for ko, en in (("읽는 법", "How to read"), ("함정", "Traps"), ("하지 않는 호출", "Never call"), ("믿는 순서", "Order of trust")):
            notes = notes.replace(f"## {ko}", f"## {en}")
        self.save(notes)
        self.assertEqual(self.check()[0], 0)

    def test_table_lists_every_source(self):
        code, out = call("context_tool.py", "table", self.profile_dir)
        self.assertEqual(code, 0)
        self.assertEqual(len(out.strip().splitlines()), 2)


class ContextTest(Base):
    GOOD = """# 작업
## 확인한 사실
| 번호 | 사실 | 근거 | 직접 한 일 |
|---|---|---|---|
| F1 | 만료는 `POST /x/<id>`가 처리 | api@v1 a.py:3 | 코드를 읽음 |
## 미확인
| 무엇 | 왜 못 봤나 | 확인하는 방법이나 물어볼 사람 | 틀리면 |
|---|---|---|---|
| 건수 | 권한 없음 | 담당자에게 묻기 | 범위 |
## 찾아본 범위
| 원천 | 판정 | 검색어 | 읽은 주체 |
|---|---|---|---|
| 코드 | 읽음 | `a\\|b` | 메인 |
| 문서 | 해당 없음 | 정책과 무관 | |
"""

    def check(self, text):
        path = self.dir / "context.md"
        path.write_text(text, encoding="utf-8")
        return call("context_tool.py", "check-context", self.profile_dir, path)

    def test_good(self):
        code, out = self.check(self.GOOD)
        self.assertEqual(code, 0, out)

    def test_skipped_source_is_an_error(self):
        code, out = self.check(self.GOOD.replace("| 문서 | 해당 없음 | 정책과 무관 | |\n", ""))
        self.assertEqual(code, 1)
        self.assertIn("「문서」 행이 없음", out)

    def test_verdict_without_reason(self):
        code, out = self.check(self.GOOD.replace("정책과 무관", ""))
        self.assertEqual(code, 1)
        self.assertIn("이유가 비어 있음", out)

    def test_fact_without_evidence(self):
        code, out = self.check(self.GOOD.replace("api@v1 a.py:3", ""))
        self.assertEqual(code, 1)
        self.assertIn("사실 F1", out)

    def test_untouched_template_fails(self):
        template = (SCRIPTS.parent / "assets/context.md").read_text(encoding="utf-8")
        code, out = self.check(template)
        self.assertEqual(code, 1)
        self.assertIn("템플릿 빈칸이 남음", out)


class RepoScanTest(Base):
    def make_repo(self, name):
        """원격이 로컬보다 한 커밋 앞선 저장소."""
        origin, seed, clone = self.dir / f"{name}.git", self.dir / f"{name}-seed", self.repos / name
        git(self.dir, "init", "-q", "--bare", str(origin))
        git(self.dir, "init", "-q", str(seed))
        (seed / "old.py").write_text("cancel\n")
        git(seed, "add", "."); git(seed, "commit", "-qm", "1")
        git(seed, "remote", "add", "origin", str(origin)); git(seed, "push", "-q", "origin", "main")
        git(self.dir, "clone", "-q", str(origin), str(clone))
        (seed / "취소.py").write_text("cancel = 1\ncancel()\n")
        git(seed, "add", "."); git(seed, "commit", "-qm", "2"); git(seed, "push", "-q", "origin", "main")
        return clone

    def scan(self, *args):
        return call("repo_scan.py", "--profile", self.profile_dir, *args)

    def test_reads_remote_branch_not_working_tree(self):
        clone = self.make_repo("api")
        self.assertFalse((clone / "취소.py").exists())
        code, out = self.scan("cancel")
        self.assertEqual(code, 0, out)
        self.assertIn("취소.py", out)
        self.assertIn("파일 2  줄 3", out)

    def test_empty_repo_is_reported_not_hidden(self):
        self.make_repo("api")
        git(self.dir, "init", "-q", str(self.repos / "empty"))
        code, out = self.scan("cancel")
        self.assertEqual(code, 0)
        self.assertIn("## 검색 못 함", out)
        self.assertIn("empty: 커밋이 없음", out)

    def test_repo_without_remote_uses_head_with_warning(self):
        repo = self.repos / "local"
        git(self.dir, "init", "-q", str(repo))
        (repo / "a.py").write_text("cancel\n")
        git(repo, "add", "."); git(repo, "commit", "-qm", "1")
        code, out = self.scan("cancel")
        self.assertEqual(code, 0, out)
        self.assertIn("a.py", out)
        self.assertIn("로컬 HEAD를 검색", out)

    def test_open_branch_is_found_only_with_option(self):
        self.make_repo("api")
        seed = self.dir / "api-seed"
        git(seed, "checkout", "-qb", "feat/refund")
        (seed / "refund.py").write_text("cancel_refund\n")
        git(seed, "add", "."); git(seed, "commit", "-qm", "3"); git(seed, "push", "-q", "origin", "feat/refund")
        self.assertNotIn("refund.py", self.scan("cancel")[1])
        code, out = self.scan("--open", "cancel")
        self.assertEqual(code, 0, out)
        self.assertIn("origin/feat/refund", out)
        line = next(l for l in out.splitlines() if "origin/feat/refund" in l)
        self.assertIn("파일 1: refund.py", line)
        self.assertIn("열린 PR을 읽지 못해", out)

    def test_exclude_from_profile(self):
        self.make_repo("api")
        self.profile["repos"]["exclude"] = ["old.py"]
        self.save()
        self.assertNotIn("old.py", self.scan("cancel")[1])

    def test_bad_pattern_fails(self):
        self.make_repo("api")
        code, out = self.scan("(")
        self.assertEqual(code, 1)
        self.assertIn("검색 실패", out)

    def test_root_can_be_a_single_repo(self):
        clone = self.make_repo("api")
        self.profile["repos"]["roots"] = [str(clone)]
        self.save()
        self.assertIn("취소.py", self.scan("cancel")[1])


if __name__ == "__main__":
    unittest.main()
