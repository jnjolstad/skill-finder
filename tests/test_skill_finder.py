import json, os, sqlite3, tempfile, unittest
from unittest import mock
import skill_finder as sf


def make_index(path):
    con = sqlite3.connect(path)
    con.execute("create table items(id integer primary key, name text, kind text, description text, "
                "source text, path text, sha256 text, repo_commit text, license text, bytes int, dup_group int)")
    rows = [
        ("pdf", "skill", "PDF files: create, read, merge, fill, OCR", "anthropics_skills", "skills/pdf/SKILL.md", "no LICENSE file"),
        ("terraform-azure", "skill", "Azure infrastructure with Terraform modules", "microsoft_skills", "t/SKILL.md", "MIT"),
        ("pdf-prompt", "prompt", "pdf review prompt", "openai", "commands/p.md", None),
    ]
    con.executemany("insert into items(name,kind,description,source,path,license) values(?,?,?,?,?,?)", rows)
    con.commit(); con.close()


class Tests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.idx = os.path.join(self.dir, "library.sqlite")
        make_index(self.idx)

    def test_tokens_drop_stopwords_and_punctuation(self):
        self.assertEqual(sf.tokens("a PDF for the forms!"), ["pdf", "forms"])

    def test_local_match_ranks_name_hits_first(self):
        found = sf.local_candidates(self.idx, ["pdf"])
        names = [c["name"] for c in sf.rank(found)]
        self.assertEqual(names[0], "pdf")
        self.assertNotIn("terraform-azure", names)

    def test_prompts_are_excluded(self):
        names = [c["name"] for c in sf.local_candidates(self.idx, ["pdf"])]
        self.assertNotIn("pdf-prompt", names)

    def test_missing_index_returns_empty(self):
        self.assertEqual(sf.local_candidates("/nope/x.sqlite", ["pdf"]), [])

    def test_github_without_token_is_skipped_with_note(self):
        cands, note = sf.github_candidates(["pdf"], None)
        self.assertEqual(cands, [])
        self.assertIn("no GITHUB_TOKEN", note)

    def test_github_parses_results_and_never_fetches_files(self):
        payload = {"items": [{"path": "skills/pdf/SKILL.md", "html_url": "https://github.com/o/r/blob/x",
                              "repository": {"full_name": "o/r", "description": "pdf tools",
                                             "stargazers_count": 7, "pushed_at": "2026-01-02T00:00:00Z",
                                             "license": {"spdx_id": "MIT"}}}]}
        fake = mock.MagicMock()
        fake.__enter__.return_value.read.return_value = json.dumps(payload).encode()
        with mock.patch("urllib.request.urlopen", return_value=fake) as op:
            cands, note = sf.github_candidates(["pdf"], "tok")
        self.assertIsNone(note)
        self.assertEqual(cands[0]["source"], "github:o/r")
        self.assertEqual(cands[0]["license"], "MIT")
        self.assertEqual(len(op.call_args_list), 1)  # one search request, no clone/fetch

    def test_github_failure_is_reported_not_raised(self):
        with mock.patch("urllib.request.urlopen", side_effect=OSError("offline")):
            cands, note = sf.github_candidates(["pdf"], "tok")
        self.assertEqual(cands, [])
        self.assertIn("offline", note)

    def test_cli_is_read_only_and_says_so(self):
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = sf.main(["pdf", "--index", self.idx])
        self.assertEqual(rc, 0)
        self.assertIn("Nothing was installed", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
