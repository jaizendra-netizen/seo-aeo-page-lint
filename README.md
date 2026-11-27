# seo-aeo-page-lint

A small linter for pages that should be found in search and quoted in AI answers. It reads **Markdown files** and checks the things
that are cheap to fix before publishing: title and description length, one H1, heading order, a short direct answer under the H1,
question-style headings, image alt text, vague link text and very long paragraphs. Two extra commands check **robots.txt** for AI
crawler access and the **structure of an llms.txt** file. Python 3.8+, standard library only.

SEO, answer engine optimization (AEO) and generative engine optimization (GEO) overlap: the same page has to be crawlable, readable
by a person and easy to quote. This tool only checks what a script can check. It cannot tell you whether the answer is correct, or
whether an assistant will cite you; measure that separately by asking the real questions on a schedule.
How the three disciplines differ is laid out on the [SEO, AEO and GEO service page](https://www.onegtmlab.dev/services/seo-aeo-geo).

## Use

```bash
python -m seo_aeo_lint page content/            # a folder, recursively (.md, .markdown, .mdx)
python -m seo_aeo_lint page post.md --format json --fail-on warn
python -m seo_aeo_lint page post.md --disable schema --set title_max=65
python -m seo_aeo_lint robots public/robots.txt --fail-on-block
python -m seo_aeo_lint llms public/llms.txt
```

Front matter keys `title` and `description` are read when the file starts with a `---` block; without a title the first H1 is used.

### Rules

| Rule | Severity | What it checks |
|---|---|---|
| `title` | warn / error | length between `title_min` and `title_max` (default 20-60 characters); missing title is an error |
| `description` | warn | front-matter description length (default 70-160) |
| `single-h1` | error | exactly one H1 |
| `heading-order` | warn | no skipped heading levels (H2 straight to H4) |
| `answer-first` | warn | first paragraph under the H1 is 15-60 words |
| `question-headings` | info | at least 2 H2+ headings written as questions |
| `image-alt` | error | every image has alt text |
| `link-text` | warn / error | no "click here" or "read more"; no empty link targets |
| `paragraph-length` | info | paragraphs over 120 words |
| `schema` | info | a JSON-LD block is present |

Thresholds can be changed with `--set KEY=N` or a JSON file passed to `--config` (`{"title_max": 65}`). Exit code is 1 when a finding
at or above `--fail-on` (default `error`) exists, so it can gate a build.

### Crawler files

`robots` reports, per user agent (GPTBot, OAI-SearchBot, ChatGPT-User, ClaudeBot, Claude-User, PerplexityBot, Google-Extended,
Bingbot, CCBot by default, or your own `--agent`), whether the site is `allowed`, `partial` (some paths blocked) or `blocked`, using
the agent's own group or the `*` group. It does not fetch anything and it does not know what each operator does with the file;
read each operator's documentation before deciding what to allow. `llms` checks the layout of an llms.txt file (H1, blockquote
summary, H2 sections, link list).

## Test

```bash
python -m unittest discover -s tests -v
```

MIT licensed.
