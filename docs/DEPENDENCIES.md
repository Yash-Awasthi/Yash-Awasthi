# Third-party dependencies of the profile page

Measured from `README.md`: **9 hosts, 23 URLs** — 3 serve images, 6 are link
destinations. `python3 -c` host count is reproducible with the snippet at the
bottom. Anything listed here that dies changes what a reader sees; nothing else
does.

## Image hosts — the page looks wrong when these fail

| Host | Serves | If it is down | Mitigation in the README |
|---|---|---|---|
| `raw.githubusercontent.com` | `city-dark.svg`, `city-light.svg` (2 URLs) | The contribution city is missing | Both are produced here by `.github/city.py`, whose code lives in `scripts/citykit/`. So the fix is a same-branch path change, not a dependency hunt. The city's numbers also exist in the GitHub contribution graph. |
| `img.shields.io` | 4 badges (Portfolio, LinkedIn, Resume, Email) | The four links lose their coloured badges, so nothing clickable remains in their place | Each badge's `alt` names its destination (m1.2.1); the destinations are plain URLs that also appear in the resume and here in git history. |
| `skillicons.dev` | The 14-icon stack strip (1 URL) | Icons vanish, leaving a gap | The stack is written out as text in the same section (`**Stack:** TypeScript · … · Three.js`), and the strip is decorative (`alt=""`). |

## Link hosts — only the click fails

| Host | Serves | If it is down |
|---|---|---|
| `github.com` | 9 project and profile links | Every project link fails to load on GitHub's side; nothing this repo can fix, and CI's link check goes red. |
| `yash-portfolio-nine-navy.vercel.app` | Portfolio (2 URLs: site and resume PDF) | Portfolio and the resume both unavailable; the PDF is the only resume source, so this is the highest-impact link. |
| `www.linkedin.com` | LinkedIn profile | Profile unreachable. Answers `999` to non-browser clients, so CI reports it as `blocked`, not as a failure. |
| `nexus-iosc.onrender.com` | Nexus live demo | Demo offline. Render's free tier cold-starts: measured **45.8 s** to first byte on 2026-11-23. |
| `winfin.pages.dev` | FinScrape live demo | Demo offline (Cloudflare Pages). |
| `yash-awasthi.github.io` | LobIQ sample reports | Reports offline (GitHub Pages, built by LobIQ's own CI). |

## Rules

1. A new external host is a new dependency: add it to this table in the same commit.
2. `scripts/check_page.py` fails when `README.md` points at a host this file does not name.
3. Image URLs keep every visual parameter explicit (`theme`, `perline`, `height`,
   `fontSize`, `style`, `logo`, colours), so an upstream default change cannot
   silently restyle the page.
4. A host whose terms forbid hotlinking gets replaced, not documented.
5. The old hand-written gradient banner was removed in 2.0.0; the README starts with
   the name, tagline and badges, and the contribution city is the only illustrated asset.

## Pinned parameters

Every appearance-affecting parameter is spelled out in the URL, so an upstream
default change cannot restyle the page silently:

| Host | Pinned |
|---|---|
| `img.shields.io` | `style=flat-square` × 4, `logo`, `logoColor=white`, `labelColor=555` |
| `skillicons.dev` | `perline=14`, `theme=dark` (skillicons' documented default — pinned so a default change cannot restyle the strip) |
| `raw.githubusercontent.com` | exact branch (`master`) and file name |

## Terms and hotlinking (checked 2026-11-23)

| Host | Finding |
|---|---|
| `skillicons.dev` | Hotlinking is the documented use: the project's own README tells you to paste `<img src="https://skillicons.dev/icons?i=…">` into a readme (skillicons.dev docs: *Example*, *Specifying Icons*, *Themed Icons*). No account, no key. Source is MIT-licensed (`tandpfun/skill-icons`). |
| `img.shields.io` | Badges exist to be embedded; the Shield docs describe inline SVG badges "that can easily be included in GitHub readmes or any other web page" (shields.io/badges). The privacy policy states no cookies and no stored request logs, and rate limits are handled server-side with a shared token pool (shields.io/blog/token-pool). No prohibition on hotlinking. |
| `raw.githubusercontent.com` | Serving repository files verbatim is the endpoint's purpose; GitHub's Acceptable Use Policies limit abusive volume, not ordinary embedding. 2 requests per page load. The content is this repository's own. |
| Link hosts (`github.com`, portfolio, LinkedIn, Render, Cloudflare Pages, GitHub Pages) | Linked, never embedded, so no hotlinking question arises. |

Conclusion: every remaining image host permits embedding from a profile README, so
none has to be replaced under rule 4. `capsule-render` was replaced anyway (m2.3.3)
because a hand-written 1 KB SVG replaced it at zero cost.

## Counting the hosts

```bash
python3 -c "import re;from urllib.parse import urlparse;t=open('README.md').read();u=re.findall(r'(?:href|src)=\"(https?://[^\"]+)\"',t)+re.findall(r'srcset=\"(https?://[^\"]+)\"',t)+re.findall(r'\]\((https?://[^)]+)\)',t);print(len(set(urlparse(x).netloc for x in u)),'hosts',len(u),'urls')"
```
