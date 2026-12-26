"""robots.txt, read the way RFC 9309 says, and the same way on every Python.

Python's own parser changed between versions. Up to 3.12 it took the first rule that matched, not the most specific one,
and read "*" and "$" as plain characters: "Allow: /" followed by "Disallow: /private/" let /private/ through, and
"Disallow: /newsearch.php?*rss=*" kept nothing out. 3.13 changed both. The scheduled build ran on 3.12 and the tests on
3.13, so a rule a test showed as honored was not honored in the build (Dec 26, 2026). Slomp now matches the rules
itself.

  * A group is one or more "User-agent" lines and the rules after them. Blank lines and comments mean nothing.
  * The groups that name the reader apply, all of them together. If none does, the groups for "*" apply.
  * A rule matches from the start of the path and query. "*" stands for any run of characters, and "$" at the end of a
    rule for the end of the address.
  * Of the rules that match, the longest decides; where an Allow and a Disallow are as long, the Allow does.
  * No rule matches: allowed. /robots.txt is always allowed.

Which groups name a reader is decided as Python's parser decided it: a group applies when its name is part of the
reader's ("User-agent: Claude" covers ClaudeBot). So a site that named an AI assistant's agent before still does.
"""
from __future__ import annotations

from urllib.parse import urlsplit

_UNRESERVED = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")
_HEX = frozenset("0123456789abcdefABCDEF")


def _norm(text: str) -> str:
    """One spelling for a path, so "/caf%c3%a9", "/caf%C3%A9" and "/café" compare equal: escapes in capitals, an
    escaped letter, digit, "-", ".", "_" or "~" unescaped, and anything outside printable ASCII escaped."""
    out = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == "%" and i + 2 < n and text[i + 1] in _HEX and text[i + 2] in _HEX:
            plain = chr(int(text[i + 1:i + 3], 16))
            out.append(plain if plain in _UNRESERVED else "%" + text[i + 1:i + 3].upper())
            i += 3
            continue
        out.append(ch if "!" <= ch <= "~" else "".join(f"%{b:02X}" for b in ch.encode("utf-8", "replace")))
        i += 1
    return "".join(out)


def _matches(pattern: str, target: str) -> bool:
    """Whether `pattern` (a rule's path, with "*" and a closing "$") matches `target` from its start."""
    to_the_end = pattern.endswith("$")
    parts = (pattern[:-1] if to_the_end else pattern).split("*")
    if not target.startswith(parts[0]):
        return False
    at = len(parts[0])
    if len(parts) == 1:
        return at == len(target) or not to_the_end
    for part in parts[1:-1]:
        found = target.find(part, at)
        if found < 0:
            return False
        at = found + len(part)
    last = parts[-1]
    if to_the_end:
        return len(target) - len(last) >= at and target.endswith(last)
    return target.find(last, at) >= 0


class Robots:
    """A site's robots.txt. `allows(agent, url)` says whether the reader named `agent` may read `url`."""

    def __init__(self, text: str):
        self.sitemaps: list[str] = []
        self._groups: list[tuple[list[str], list[tuple[bool, str]]]] = []      # (reader names, (allow?, path) rules)
        names: list[str] = []
        rules: list[tuple[bool, str]] = []
        has_rules = True                                    # the group being read has a rule: a name begins the next
        for raw in (text or "").lstrip("\ufeff").splitlines():
            line = raw.split("#", 1)[0].strip()
            key, colon, value = line.partition(":")
            if not colon:
                continue
            key, value = key.strip().lower(), value.strip()
            if key == "user-agent":
                if has_rules:
                    names, rules, has_rules = [], [], False
                    self._groups.append((names, rules))
                names.append(value.split("/")[0].strip().lower())      # "ClaudeBot/1.0" names ClaudeBot
            elif key in ("allow", "disallow") and names:    # a rule before any name belongs to no one
                has_rules = True
                if value:                                   # "Disallow:" with nothing after it keeps nothing out
                    path = value if value[0] in "/*" else "/" + value
                    rules.append((key == "allow", _norm(path)))
            elif key == "sitemap" and value:
                self.sitemaps.append(value)

    def _rules_for(self, agent: str) -> list[tuple[bool, str]]:
        reader = agent.split("/")[0].strip().lower()
        mine = [rules for names, rules in self._groups if any(n != "*" and n and n in reader for n in names)]
        if mine:                                            # named, even with no rule: the "*" groups are not for it
            return [r for rules in mine for r in rules]
        return [r for names, rules in self._groups if "*" in names for r in rules]

    def allows(self, agent: str, url: str) -> bool:
        parts = urlsplit(url)
        target = _norm((parts.path or "/") + ("?" + parts.query if parts.query else ""))
        if target == "/robots.txt":
            return True
        allow, longest = True, -1
        for allowed, path in self._rules_for(agent):
            if (len(path) > longest or (len(path) == longest and allowed)) and _matches(path, target):
                allow, longest = allowed, len(path)
        return allow
