import os, unittest
from seo_aeo_lint.rules import lint, parse, words
from seo_aeo_lint.crawlers import check_robots, check_llms, parse_robots
from seo_aeo_lint.__main__ import main

H = os.path.dirname(os.path.abspath(__file__))
EX = os.path.join(H, "..", "examples")
rd = lambda n: open(os.path.join(EX, n)).read()
ids = lambda fs: {f.rule for f in fs}


class PageTests(unittest.TestCase):
    def test_good_page_has_no_errors_or_warnings(self):
        fs = lint(rd("good.md"))
        self.assertEqual([f for f in fs if f.severity != "info"], [], fs)

    def test_bad_page_trips_expected_rules(self):
        r = ids(lint(rd("bad.md")))
        for want in ("title", "description", "single-h1", "heading-order", "answer-first", "image-alt", "link-text"):
            self.assertIn(want, r)

    def test_front_matter_parsed_and_line_offsets(self):
        d = parse(rd("bad.md"))
        self.assertEqual(d.meta["title"], "Home")
        lvl, text, ln = d.headings()[0]
        self.assertEqual((lvl, text), (1, "Welcome"))
        self.assertEqual(rd("bad.md").splitlines()[ln - 1], "# Welcome")

    def test_headings_in_code_fence_ignored(self):
        t = "# A\n\n```\n# not a heading\n```\n"
        self.assertEqual(len(parse(t).headings()), 1)

    def test_disable_and_thresholds(self):
        self.assertNotIn("title", ids(lint(rd("bad.md"), disable={"title"})))
        long_title = "---\ntitle: " + "x" * 70 + "\n---\n# H\n\nshort"
        self.assertIn("title", ids(lint(long_title)))
        self.assertNotIn("title", ids(lint(long_title, {"title_max": 80})))

    def test_no_h1(self):
        self.assertIn("single-h1", ids(lint("## only h2\n\ntext")))

    def test_words(self):
        self.assertEqual(words("one two-three, four"), 3)

    def test_long_paragraph_info(self):
        t = "# H\n\n" + " ".join(["word"] * 130) + "\n"
        self.assertIn("paragraph-length", ids(lint(t)))


class CrawlerTests(unittest.TestCase):
    def test_robots(self):
        rows = {a: s for a, s, _ in check_robots(rd("robots.txt"))}
        self.assertEqual(rows["GPTBot"], "blocked")
        self.assertEqual(rows["ClaudeBot"], "allowed")
        self.assertEqual(rows["PerplexityBot"], "partial")  # falls back to the * group with /admin/ disallowed

    def test_robots_star_block(self):
        rows = {a: s for a, s, _ in check_robots("User-agent: *\nDisallow: /\n")}
        self.assertEqual(set(rows.values()), {"blocked"})

    def test_robots_empty_is_allowed(self):
        self.assertEqual({s for _, s, _ in check_robots("")}, {"allowed"})

    def test_llms(self):
        self.assertEqual(check_llms(rd("llms.txt")), [])
        self.assertGreaterEqual(len(check_llms("hello")), 3)


class CliTests(unittest.TestCase):
    def test_exit_codes(self):
        self.assertEqual(main(["page", os.path.join(EX, "good.md")]), 0)
        self.assertEqual(main(["page", os.path.join(EX, "bad.md"), "--format", "json"]), 1)
        self.assertEqual(main(["page", os.path.join(EX, "bad.md"), "--fail-on", "never"]), 0)
        self.assertEqual(main(["llms", os.path.join(EX, "llms.txt")]), 0)
        self.assertEqual(main(["robots", os.path.join(EX, "robots.txt"), "--fail-on-block"]), 1)


if __name__ == "__main__":
    unittest.main()
