"""robots.txt and llms.txt checks for AI crawler access."""
import re

AI_AGENTS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-User", "PerplexityBot", "Google-Extended", "Bingbot", "CCBot"]


def parse_robots(text):
    """Return {agent_lower: [(directive, path), ...]} merging repeated groups."""
    groups, agents, in_rules = {}, [], False
    for raw in text.splitlines():
        ln = raw.split("#", 1)[0].strip()
        if not ln or ":" not in ln:
            continue
        k, v = [x.strip() for x in ln.split(":", 1)]
        k = k.lower()
        if k == "user-agent":
            if in_rules:
                agents, in_rules = [], False
            agents.append(v.lower())
            groups.setdefault(v.lower(), [])
        elif k in ("allow", "disallow"):
            in_rules = True
            for a in agents:
                groups.setdefault(a, []).append((k, v))
    return groups


def access(groups, agent):
    """'blocked' if the agent (or * when it has no group) is disallowed from the whole site."""
    rules = groups.get(agent.lower())
    source = agent
    if rules is None:
        rules, source = groups.get("*", []), "*"
    if not rules:
        return "allowed", source
    root = [d for d, p in rules if p in ("/", "/*")]
    allow_root = any(d == "allow" and p in ("/", "/*") for d, p in rules)
    if any(d == "disallow" for d in root) and not allow_root:
        return "blocked", source
    if any(d == "disallow" and p for d, p in rules):
        return "partial", source
    return "allowed", source


def check_robots(text, agents=AI_AGENTS):
    g = parse_robots(text)
    return [(a, *access(g, a)) for a in agents]


def check_llms(text):
    """llms.txt: an H1 title, an optional blockquote summary, then sections of Markdown links."""
    issues = []
    lines = [l for l in text.splitlines() if l.strip()]
    if not lines or not re.match(r"^#\s+\S", lines[0]):
        issues.append("first line must be an H1 with the site or project name")
    if not any(l.startswith(">") for l in lines[:5]):
        issues.append("add a one-line blockquote summary under the title")
    if not any(re.match(r"^##\s+\S", l) for l in lines):
        issues.append("add at least one H2 section listing links")
    links = re.findall(r"^\s*[-*]\s+\[[^\]]+\]\((https?://[^)]+)\)", text, re.M)
    if not links:
        issues.append("no '- [title](https://...)' link list items found")
    return issues
