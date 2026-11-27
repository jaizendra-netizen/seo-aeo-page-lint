import argparse, json, os, sys
from . import __version__
from .rules import lint, RULES, DEFAULTS
from .crawlers import check_robots, check_llms, AI_AGENTS


def collect(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, _, files in os.walk(p):
                for f in sorted(files):
                    if f.lower().endswith((".md", ".markdown", ".mdx")):
                        yield os.path.join(root, f)
        else:
            yield p


def cmd_page(a):
    cfg = {}
    if a.config:
        cfg = json.load(open(a.config))
    for kv in a.set or []:
        k, v = kv.split("=", 1)
        if k not in DEFAULTS:
            sys.exit(f"unknown setting {k}; known: {', '.join(DEFAULTS)}")
        cfg[k] = int(v)
    worst, report = 0, {}
    sev = {"error": 2, "warn": 1, "info": 0}
    for path in collect(a.paths):
        fs = lint(open(path, encoding="utf-8").read(), cfg, set(a.disable or []))
        report[path] = [f.__dict__ for f in fs]
        for f in fs:
            worst = max(worst, sev[f.severity])
        if a.format == "text":
            print(path if fs else f"{path}: ok")
            for f in fs:
                loc = f":{f.line}" if f.line else ""
                print(f"  {f.severity:5} {f.rule}{loc}  {f.message}")
    if a.format == "json":
        print(json.dumps(report, indent=2))
    limit = {"error": 2, "warn": 1, "never": 3}[a.fail_on]
    return 1 if worst >= limit else 0


def cmd_robots(a):
    agents = a.agent or AI_AGENTS
    rows = check_robots(open(a.file).read(), agents)
    for ag, state, src in rows:
        print(f"{ag:16} {state:8} (rules from {src})")
    return 1 if any(s == "blocked" for _, s, _ in rows) and a.fail_on_block else 0


def cmd_llms(a):
    issues = check_llms(open(a.file).read())
    for i in issues:
        print("-", i)
    print("llms.txt ok" if not issues else f"{len(issues)} issue(s)")
    return 1 if issues else 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="seo-aeo-lint", description="Lint Markdown pages and crawler files for search and AI-answer readiness.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    pg = sub.add_parser("page", help="lint Markdown files or folders")
    pg.add_argument("paths", nargs="+")
    pg.add_argument("--format", choices=["text", "json"], default="text")
    pg.add_argument("--fail-on", choices=["error", "warn", "never"], default="error")
    pg.add_argument("--disable", action="append", choices=sorted(RULES), help="skip a rule (repeatable)")
    pg.add_argument("--config", help="JSON file overriding thresholds")
    pg.add_argument("--set", action="append", metavar="KEY=N", help="override one threshold, e.g. title_max=65")
    pg.set_defaults(fn=cmd_page)
    rb = sub.add_parser("robots", help="report AI crawler access in a robots.txt file")
    rb.add_argument("file")
    rb.add_argument("--agent", action="append", help="check this user agent instead of the default list")
    rb.add_argument("--fail-on-block", action="store_true")
    rb.set_defaults(fn=cmd_robots)
    ll = sub.add_parser("llms", help="check the structure of an llms.txt file")
    ll.add_argument("file")
    ll.set_defaults(fn=cmd_llms)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
