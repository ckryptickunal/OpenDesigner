# GitHub settings for the public launch

Everything here is for the maintainer to apply. GitHub's search reads the repository name, the About description and the topics, so these are worth getting right.

**Status on 2026-09-24 (checked with the GitHub API):**
- The repository is public. It had 0 stars [S-V1b-001], 1 star on 2026-10-15, 59 stars and 4 forks on 2026-11-02, 72 stars and 4 forks on 2026-11-05, and 255 stars and 25 forks on 2026-12-28 (`gh repo view`).
- Applied on 2026-09-23: the About description, the 20 topics, Discussions on, wiki and projects off, the 22 labels, and the 21 seed issues.
- Still to do: private vulnerability reporting, secret scanning, push protection and Dependabot alerts (all off). The merge settings and the `main` ruleset are not applied yet either.
- Update on 2026-10-13 (checked with the GitHub API): the ruleset "Protect main" is applied, so `main` cannot be deleted or force-pushed (see [Protect main](#protect-main)). Private vulnerability reporting is on. Secret scanning, push protection and Dependabot alerts are still off, the merge settings are still not applied, and CI has still never run (0 workflow runs).
- GitHub Actions was disabled at the account level, so CI never ran until December 2026, when GitHub Support turned it back on. Update on 2026-12-17: `ci.yml` runs on every push to `main` and every pull request, and `openwiki-upstream.yml` weekly. GitHub Pages was turned off: nothing used it (the site is opendesigner.dev, on Vercel), and its Jekyll build of the whole repository failed on every push.
- Update on 2026-10-15: a new About description, new topics and a new social preview are proposed below, to match the website. The homepage is already https://opendesigner.vercel.app (`gh repo view`). The social preview needs a manual upload.
- Update on 2026-12-28 (checked with the GitHub API): the About description and the homepage https://opendesigner.dev are applied. The live topics match the list below, except that `vibe-coding` is there in place of `tailwind`. Secret scanning, push protection and Dependabot alerts are still off, and the merge settings are still not applied. Every CI run on `main` has passed since its time limit was raised on 2026-12-17, so the CI check can now be required (see [Protect main](#protect-main)).

All commands use the [GitHub CLI](https://cli.github.com/) and assume:

```bash
REPO=ckryptickunal/OpenDesigner
```

## Security clean-up from before launch

1. **Revoke the keys that were once committed.** `_coordination/DECISIONS.md` (2026-09-23 18:45 IST) records that `.env` with two API keys was in the first commit. History was rewritten, and both keys were then revoked (19:01 IST). GitHub Support ticket #4786185 asks GitHub to purge the orphaned commits `1ac2ebe`, `276b90f`, `f857aa0` and `91ec51d`. On 2026-09-24 GitHub still served `1ac2ebe` by SHA.
2. **Decide the licenses.** The defaults are MIT for code, skills and data, and CC BY 4.0 for written research and docs (`LICENSE`, `LICENSE-CONTENT`). Change them now if you want something else; it is much harder after outside contributions arrive.
3. **Check for other secrets** once more: `git log -p | grep -iE "api[_-]?key|secret|token" | head`.

## About description (173 characters)

```
A free, open-source add-on for Claude, ChatGPT, Codex and Cursor that turns a few plain answers into a design system, so everything you build looks like it belongs together.
```

One plain sentence: the outcome, the tools it is packaged for, and that it is open source. It replaces the 2026-09-23 description, which ended with a card count that goes stale; the proof now lives in the README and on the website.

## Topics (20, the maximum)

```
design-system, design-tokens, dtcg, design-system-generator, tailwind, tailwindcss, figma, figma-variables,
claude, claude-code, claude-skills, agent-skills, ai-agents, codex, cursor, chatgpt, accessibility, wcag,
ui-design, open-source
```

Compared with 2026-09-23, this drops `mcp` (no MCP server yet, issue #20) and `shadcn-ui` (not tested yet), and drops `design-systems`, `ai-design` and `theming` to make room for `tailwind`, `cursor`, `ai-agents`, `figma-variables` and `open-source`.

## Homepage

https://opendesigner.dev, the website built from `site/` (since 2026-10-22; before that https://opendesigner.vercel.app, which now redirects). Update it with the command below.

## Social preview image

Upload `brand/kit/readme/social-preview.png` (1280x640) under **Settings > General > Social preview**. GitHub has no API for this, so it is a manual step. It is the README banner at GitHub's size: the source is `brand/kit/readme/src/banner.html`, rendered with `python3 brand/kit/readme/src/render.py`. It replaces `docs/assets/social-preview.png`, which used the first brand kit.

## Apply description, topics and homepage

```bash
gh repo edit "$REPO" \
  --description "A free, open-source add-on for Claude, ChatGPT, Codex and Cursor that turns a few plain answers into a design system, so everything you build looks like it belongs together." \
  --homepage "https://opendesigner.dev" \
  --remove-topic ai-design,design-systems,mcp,shadcn-ui,theming \
  --add-topic tailwind,cursor,ai-agents,figma-variables,open-source
```

The features were set on 2026-09-23 with `--enable-issues --enable-discussions --enable-wiki=false --enable-projects=false`. The merge settings are not applied yet: `gh repo edit "$REPO" --enable-squash-merge --enable-merge-commit=false --enable-rebase-merge=false --delete-branch-on-merge`.

## Security features

```bash
# private vulnerability reporting (SECURITY.md and CODE_OF_CONDUCT.md point people here)
gh api -X PUT "repos/$REPO/private-vulnerability-reporting"

# secret scanning, then push protection (free on public repositories; the repo is public now)
gh repo edit "$REPO" --enable-secret-scanning
gh repo edit "$REPO" --enable-secret-scanning-push-protection

# Dependabot alerts
gh api -X PUT "repos/$REPO/vulnerability-alerts"
```

## Discussions categories

Enabling Discussions creates GitHub's defaults: Announcements, General, Ideas, Polls, Q&A and Show and tell. The issue forms link to **Q&A** (`/discussions/categories/q-a`) and **Show and tell** (`/discussions/categories/show-and-tell`), so keep those names. GitHub has no API for creating categories. Add these two by hand under **Discussions > Categories**:

| Category | Format | Description |
|---|---|---|
| Research | Open-ended discussion | Sources, disagreements between systems, and ideas for new lanes |
| Host support | Open-ended discussion | Running OpenDesigner in a specific AI tool: what works, what does not |

Pin a welcome post in Announcements that links the README quickstart, CONTRIBUTING.md and the good first issues.

## Labels

The full set is in `.github/labels.yml`. To create or update them:

```bash
gh label create "good first issue" --color 7057ff --description "Small, well-scoped, with the files and sources named" --force -R "$REPO"
gh label create "help wanted" --color 008672 --description "Maintainers would welcome a contribution here" --force -R "$REPO"
gh label create "research" --color 1d76db --description "Lanes, Decision Cards, sources and traces" --force -R "$REPO"
gh label create "building-block" --color 0e8a16 --description "The ontology of design-system building blocks" --force -R "$REPO"
gh label create "skill" --color 5319e7 --description "Agent Skills and the interview flow" --force -R "$REPO"
gh label create "engine" --color b60205 --description "engine.py, generation, validation and exports" --force -R "$REPO"
gh label create "host-support" --color fbca04 --description "Making OpenDesigner work in another AI tool" --force -R "$REPO"
gh label create "accessibility" --color 006b75 --description "WCAG, contrast, focus, targets, motion and assistive tech" --force -R "$REPO"
gh label create "design" --color d93f0b --description "Visual templates, previews, examples and artboards" --force -R "$REPO"
gh label create "docs" --color 0075ca --description "README, docs/ and community files" --force -R "$REPO"
gh label create "tokens" --color c5def5 --description "DTCG tokens, naming, modes and exports" --force -R "$REPO"
gh label create "figma" --color f9d0c4 --description "Figma and Paper round trip" --force -R "$REPO"
gh label create "translation" --color bfdadc --description "Translating docs or the interview" --force -R "$REPO"
gh label create "example" --color c2e0c6 --description "Worked example design systems" --force -R "$REPO"
gh label create "ci" --color ededed --description "Workflows, checks and repo tooling" --force -R "$REPO"
gh label create "needs-source" --color e99695 --description "A claim needs a Tier A or B source" --force -R "$REPO"
gh label create "disputed" --color d876e3 --description "Sources disagree; settle with evidence (see GOVERNANCE.md)" --force -R "$REPO"
gh label create "verification" --color fef2c0 --description "Re-check a claim or value against a live source" --force -R "$REPO"
gh label create "bug" --color d73a4a --description "Something does not work as documented" --force -R "$REPO"
gh label create "enhancement" --color a2eeef --description "A new capability or an improvement" --force -R "$REPO"
gh label create "question" --color cc317c --description "A question; Discussions is usually faster" --force -R "$REPO"
gh label create "triage" --color ffffff --description "New; a maintainer has not looked at it yet" --force -R "$REPO"
```

GitHub's default labels (`documentation`, `duplicate`, `invalid`, `wontfix`) can stay alongside these.

## Protect main

**Applied on 2026-10-13:** the ruleset "Protect main" stops anyone from deleting `main` or force-pushing to it. Ordinary pushes and pull request merges still work, so `tools/od.py sync` is not affected. It was created with:

```bash
gh api -X POST "repos/$REPO/rulesets" --input - <<'JSON'
{"name": "Protect main", "target": "branch", "enforcement": "active",
 "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
 "rules": [{"type": "deletion"}, {"type": "non_fast_forward"}]}
JSON
```

To see it, open **Settings > Rules > Rulesets** on GitHub, or run `gh api "repos/$REPO/rulesets"`. To rewrite history on purpose (for example to purge a secret), set the ruleset to Disabled there, do the work, and set it back to Active.

**Still to do:** require the CI check on `main`. CI has been green there since 2026-12-17, so this can be done now. Take the ruleset's id from `gh api "repos/$REPO/rulesets"`, then:

```bash
gh api -X PUT "repos/$REPO/rulesets/<id>" --input - <<'JSON'
{"name": "Protect main", "target": "branch", "enforcement": "active",
 "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
 "rules": [{"type": "deletion"}, {"type": "non_fast_forward"},
           {"type": "required_status_checks",
            "parameters": {"strict_required_status_checks_policy": false,
                           "required_status_checks": [{"context": "Checks (Python 3.11, no network)"}]}}]}
JSON
```

The coordination tool (`tools/od.py sync`) pushes straight to `main` from maintainer sessions. To keep that working once the check is required, add a bypass for the maintainer role in the ruleset. Or have sessions open pull requests instead.

## Seed issues

`docs/SEED-ISSUES.md` holds 21 ready issues. They were filed on 2026-09-23 as issues #1 to #21, after the labels.

## Discovery beyond GitHub

GitHub search ranks on name, description, topics and README. Google needs links from other sites. AI assistants read `llms.txt`, the README and `AGENTS.md`. After launch:

- Submit the Claude plugin to the official marketplace (`claude-plugins-official`, by pull request). List the skill on agentskills.io. The manifests are in the repo now, so both can go.
- Post a Show and tell with a real before and after.
- Link the repo from the places people ask "how do I create a design system". These include design-system communities, the DTCG community group's implementations list, and relevant awesome lists.
- Keep the README answering the literal questions people type (see `docs/FAQ.md`), and keep `llms.txt` current when files move.

## A note on license detection

GitHub detects the license from root files named `LICENSE*`. Both `LICENSE` (MIT) and `LICENSE-CONTENT` (CC BY 4.0) are at the root. So the sidebar may list both, and the API may report the repository license as "Other". On 2026-09-24 the API reported MIT. You may want the `license:mit` search filter to match. If so, check the repository page after pushing. If it shows "Other", move `LICENSE-CONTENT` to `docs/LICENSE-CONTENT` and update the links in `README.md`, `CONTRIBUTING.md` and `docs/FAQ.md`.
