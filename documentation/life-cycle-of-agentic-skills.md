---
title: "You skillified everything. Now what?"
date: 2026-12-28
tags: [agentic, skills, claude-code, opencode, supply-chain]
excerpt: "Writing an agent skill takes minutes. Keeping it correct across agents, machines and colleagues is the real work. Where to put each skill, how to ship it, and what we observed when we tested it."
eyebrow: Agentic Skills
image: /social/life-cycle-of-agentic-skills.png
image_alt: A garden of skills, where a robot sows seeds, a person waters a healthy skill next to its stale copy, and old skills rest in a compost bin
---

# You skillified everything. Now what?

![A garden of skills. A robot sows seeds from a bag of skills. In the bed, two seedlings grow next to a healthy review skill and two copies of a deploy skill: one is stale and bent, the other is smiling and watered by a person. On the right, old skills rest in a compost bin marked retired.](./media/agentic-skill/skills-garden.png)

Suppose that two colleagues work on the same repository, which contains a skill named `deploy`. Both of them also have an older `deploy` skill in their home directory. One uses Claude Code, the other uses OpenCode, and both ask for a deployment. In our tests with this kind of setup, Claude Code executed the personal copy, and OpenCode executed the copy of the project. In other terms, the same request on the same code can follow two different procedures, and nobody gets a warning.

How do we get there? In April 2026, Garry Tan described a practice that he calls [skillify](https://x.com/garrytan/article/2046876981711769720). When an agent fails, turn the fix into a skill, with a script, tests and evals, so that the same failure cannot come back. Many of us work like this now, and skills accumulate. The same article reports that after one month and more than 40 skills, an audit found 6 skills that the agent could not reach. They existed on disk, and the agent had no way to know about them.

__In short.__ A skill is written in minutes, then it is copied, and after some months nobody knows which copy is the right one. We recommend putting each skill where its knowledge belongs, keeping one single source in git, shipping it with a version, and reviewing its scripts like any other dependency. Others have already explained why skills need a life cycle. Here we look at what happens in practice, with tests on Claude Code and OpenCode, and with an audit of our own skill.

## A skill has a life after its creation

The idea of a life cycle is not ours. Max, at rmax.ai, describes [the full chain from acquisition to retirement](https://rmax.ai/notes/skill-lifecycle-platform-primitive/) for enterprise platforms. Remy maps [the research on each stage](https://redreamality.com/blog/agent-skills-2026-survey-lifecycle-map/), and an academic survey covers [124 papers](https://arxiv.org/abs/2607.10113) on skill libraries that change over time. For a team, a short version is enough:

```mermaid
flowchart LR
    Capture --> Test
    Test --> Share
    Share --> Observe
    Observe --> Revise
    Revise --> Test
    Observe --> Retire
```

The difficult part is on the right side of this diagram. As Saqueib Ansari [explains](https://dev.to/saqueib/claude-code-skills-need-maintenance-not-just-a-good-first-draft-3bae), a skill that is out of date does not fail loudly. The agent continues to follow it, and the output looks plausible. He recommends giving each skill an owner, a date of last review, and a list of changes that trigger a new review.

Is this a real problem, or a theoretical one? Two studies give numbers:

- Researchers followed [2,462 skills copied from a public registry](https://arxiv.org/abs/2607.00911) into other repositories. 53% of them were never modified after the copy. Among these, 40% missed at least one update that had been made at the source.
- Another team looked at [105 selected releases of 57 repositories](https://arxiv.org/abs/2608.21964), mostly in the field of AI. Each of these releases made a part of the related skills obsolete. Six agents were asked to update the skills, and the best one reached a score of 69.7% (F1, a balance between what was missed and what was changed by mistake).

Of course, a skill that never changes can be perfectly fine. But the second study tells us that we cannot simply ask an agent to refresh the skills, and trust the result. Hence the need for an owner, a review, a test that can be repeated, and a version. From time to time, the owner should also ask: do we still need it? If nobody can answer, then retire the skill.

Even the skill that makes skills had to evolve. Its [first version](https://github.com/garrytan/gbrain/blob/d8613366a53380b23904d1a4e2c519025fc3bed9/skills/skillify/SKILL.md) in April had a checklist of 10 items. The [version of December](https://github.com/garrytan/gbrain/blob/bb91d56d8c5b7dec6e9a3be810dc672548a4ae97/skills/skillify/SKILL.md) has 15, and the history of the file counts 15 commits.

## Where agents look for skills

Popular coding agents share the same [format](https://agentskills.io/specification), a folder with a `SKILL.md` file. They do not share the same folders. This is what we found in the documentation of vendors on 28 December 2026. Of course, check again before you rely on it, because these pages move fast.

| Agent | In the repository | For the user | Same name in both |
| --- | --- | --- | --- |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/` | `~/.claude/skills/` | The user copy wins (documented and tested) |
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `.agents/skills/` | `~/.agents/skills/` | Both can appear |
| [Copilot CLI](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference) | `.github/skills/`, `.agents/skills/`, `.claude/skills/` | `~/.copilot/skills/`, `~/.agents/skills/` | The repository wins |
| [Cursor](https://cursor.com/docs/context/skills) | `.cursor/skills/`, `.agents/skills/` | `~/.cursor/skills/`, `~/.agents/skills/` | Not documented |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/skills.md) | `.gemini/skills/`, `.agents/skills/` | `~/.gemini/skills/`, `~/.agents/skills/` | The repository wins |
| [Kiro](https://kiro.dev/docs/skills/) | `.kiro/skills/`, `.agents/skills/` (CLI 3.7.1 or later) | `~/.kiro/skills/`, `~/.agents/skills/` (CLI 3.7.1 or later) | The repository wins |
| [OpenCode](https://opencode.ai/docs/skills/) | `.opencode/skills/`, `.claude/skills/`, `.agents/skills/` | `~/.config/opencode/skills/`, `~/.claude/skills/`, `~/.agents/skills/` | The repository wins (tested) |

The folder `.agents/skills/` is close to a common place, but Claude Code does not read it. Therefore, a team that uses several agents needs at least two folders.

Look at the last column. We installed two skills with the same name, one in the project and one for the user. With the very same pair of folders, `.claude/skills/` and `~/.claude/skills/`, Claude Code 2.1.358 executed the user copy, and OpenCode 2.4.3 executed the project copy. This is the situation of our two colleagues. For Claude Code, this is the [documented rule](https://code.claude.com/docs/en/skills). It still surprises people: one user [reported it as a bug](https://github.com/anthropics/claude-code/issues/89207), and another one [asked for the project copy to win](https://github.com/anthropics/claude-code/issues/93075). In addition, OpenCode lets you list extra skill folders in its configuration. When we listed `~/.agents/skills` there, the order was reversed and the user copy won.

Take note of a second trap. Large collections are easier to maintain in sub-folders, for example one per team. OpenCode finds the skills placed in `skills/team-a/`. Claude Code ignores them, without any message. If you want to keep groups in the source, then publish one flat level of symbolic links. This worked with both agents on macOS.

## One personal repository, or a folder in each project?

Should you keep all your skills in one personal repository, or put a `skills/` folder in every project? We recommend doing both, and letting the scope of the knowledge decide:

- If the skill depends on one code base, then it lives in this repository. It is reviewed in the same pull request as the code that it describes, and it comes with every clone.
- If the skill follows you across projects, then it lives in your personal repository, and it is installed at user level.
- If several people rely on the skill, then it moves to a shared repository, with a named owner.

A skill can be promoted from one level to the next. Typically, it starts in a project. When you copy it to a second project, this is the signal to move it to a shared place and to delete both copies. Do not keep the old copy "just in case", because of the precedence rules that we have just seen. Gene Avakyan, who builds a registry of skills, says it well: such a copy is [a fork without the discipline of a fork](https://agentprizm.com/blog/versioning-governing-agent-skills).

Note that a user-level folder stays on one machine. For example, cloud sessions of Claude Code do not read your `~/.claude/skills/`, while the skills committed in the repository come with the clone.

There is a limit to this rule. For a team of three people with five skills, a shared repository is one more thing to manage. Start in the project, and wait for the second copy.

## Shipping to other agents and other people

The channels below are compatible with each other, as long as plain folders in git stay the single source. Think of each channel as a thin wrapper.

| Channel | Version | Update | Private access | Agents |
| --- | --- | --- | --- | --- |
| Copy committed in the project | The commit of the project | By hand | Same as the project | Any, one copy per folder |
| Symbolic link to a clone | The state of the clone | `git pull` | Git credentials | Any that follows links; tested with two |
| Git submodule | One exact commit | By hand, visible in the review | Git credentials | Any, if skills end up in one flat level |
| [Claude plugin marketplace](https://code.claude.com/docs/en/plugins/host-marketplace) | `version` field, or the commit | Two commands, or automatic if someone turns it on | Git credentials (tested) | Claude Code; Codex has [its own marketplaces](https://developers.openai.com/plugins/build/plugins) |
| [`gh skill`](https://cli.github.com/manual/gh_skill), in preview | Tag or commit with `--pin` | `gh skill update` | Not tested | 49 choices |
| [`npx skills`](https://github.com/vercel-labs/skills) | Commit and hash in a lock file | `npx skills update` | Git credentials | Dozens |

We have tested the marketplace and `gh skill`, and we have only read the documentation of `npx skills`. Submodules are plain git, and we did not test them with an agent.

### A private marketplace for Claude

A private GitHub repository is enough to host a marketplace. Your colleagues add it with `/plugin marketplace add owner/repo`, and the git credentials that are already on their machine give the access. Without credentials, the marketplace cannot be added.

The trap is in the version. We published a plugin with `"version": "1.0.0"`, then we changed the skill and we left the version as it was. After an explicit update, the users still had the old content, and the tool told them that they were at the latest version. When we removed the field `version`, each commit became a new version and the change was delivered. If you do not have a release process, then leave the version out.

By default, users of your marketplace receive nothing automatically. Either each person turns on the auto-update, or an administrator does it for everyone in the managed settings. As soon as you have an administrator, we recommend the second option, because nobody has to remember anything.

For the organization around the marketplace, look at the [experience of AutoScout24](https://tech.autoscout24.com/blog/posts/designing-a-coding-agent-skills-marketplace/). Each plugin has an owner in the `CODEOWNERS` file, and an automated check on each pull request validates, among other things, that the version has been bumped. This is a good answer to the trap above. Note that their Codex users install skills from the same repository, with `npx skills`.

### Across agents, with the GitHub CLI

The command `gh skill` installs a skill from a GitHub repository into the folder of the agent that you name. It worked with Claude Code and with OpenCode. With `--pin`, you get one exact commit, and updates leave it alone until you ask for the contrary. We observed three behaviors that you should know before you recommend it to a team:

- If you pass `--agent` twice, then only the last agent receives the skill, without a warning. Run one command per agent.
- If you edit an installed copy, then the next update that brings a new version erases your edit, also without a warning. Change the source, and never the copy.
- The executable permission of scripts is lost. Start scripts with an interpreter or with `uv run`.

```shell
$ gh skill install bernard357/boringsteps map-reduce --agent claude-code
$ gh skill install bernard357/boringsteps map-reduce --agent opencode
```

## A skill with a script is a dependency

Scripts are what makes a skill repeatable. They also run with your rights: your files, your credentials, your network. A [study of 31,132 public skills](https://arxiv.org/abs/2601.10338) collected in December 2025 found at least one vulnerability in 26.1% of them. The rate is 40.6% for skills that bundle scripts, and 24.2% for skills made only of instructions. Use these figures with care. They come from an automated detector and from public marketplaces, and the authors say that they may not represent private skills. They also note that complex skills may just contain more sensitive code.

Is it only a problem of other people? We audited our own [map-reduce skill](./map-reduce-in-an-agent-skill), which has one script and one dependency. The audit gave three high-priority findings:

- The script was reading more than expected: hidden folders, `node_modules`, and links pointing outside the target folder. All of this would have been sent to a model.
- Nothing asked for a confirmation before a paid run on your documents.
- Dependencies were not locked. We had declared `boto3`, and it brings six other packages. Pinning `boto3` alone would have left these six free to change.

We have fixed the three. For the last one, `uv lock --script` writes the exact versions and checksums in a file next to the script, and `uv run` respects it.

Here is the checklist that comes out of this audit. Apply it before you accept a skill from somebody else:

1. Read the entire folder, and not only `SKILL.md`. The agent can load the other files later.
2. Search for commands that run on their own. In Claude Code, a line with `` !`command` `` is executed before the model reads the skill.
3. Refuse a blanket approval of the shell in `allowed-tools`.
4. Check what the scripts read, what they send, and with which credentials.
5. Check that dependencies are locked.
6. Pin the version that you have reviewed.

## Where to put your next skill

If you want only one thing from this post, then take this decision rule:

```mermaid
flowchart TD
    A{Does it depend on one code base?} -->|Yes| B[Folder in this repository]
    A -->|No| C{Do other people rely on it?}
    C -->|No| D[Your personal repository]
    C -->|Yes| E[Shared repository with an owner]
    E --> F{Do they all use Claude Code?}
    F -->|Yes| G[Private marketplace]
    F -->|No| H[gh skill, pinned]
```

Then take one hour with the skills that you already have. List them, delete the duplicates, and write a name next to each one that stays. For how many of them can you say who will fix them when they become wrong? The ones without an answer are the best candidates for retirement.

## How we tested

The tests were run on 27 and 28 December 2026, on macOS, with Claude Code 2.1.358, OpenCode 2.4.3 and `gh` 2.106.1. Each test used small probe skills that reply with a distinct word, so that we know which copy was loaded. Conflicts between two copies were repeated two to four times, and simpler cases were often run only once. This is enough to see a rule, and too few to exclude an exception. We did not test the other agents, Windows, or the automatic update of marketplaces.

## Further reading

- [Map-reduce in an agent skill](./map-reduce-in-an-agent-skill), the skill that we audited here
- [Agent Skills specification](https://agentskills.io/specification)
- [How to really stop your agents from making the same mistakes](https://x.com/garrytan/article/2046876981711769720), by Garry Tan
- [Claude Code skills need maintenance, not just a good first draft](https://dev.to/saqueib/claude-code-skills-need-maintenance-not-just-a-good-first-draft-3bae), by Saqueib Ansari
- [The Skill Lifecycle Is the Missing Enterprise AI Platform Primitive](https://rmax.ai/notes/skill-lifecycle-platform-primitive/), by Max at rmax.ai
- [Agent Skills in 2026](https://redreamality.com/blog/agent-skills-2026-survey-lifecycle-map/), a map of recent research by Remy
- [Designing a Coding Agent Skills Marketplace for Your Organisation](https://tech.autoscout24.com/blog/posts/designing-a-coding-agent-skills-marketplace/), by Dominik Bermühler at AutoScout24
- [From Registry to Repository](https://arxiv.org/abs/2607.00911), the study of how skills are copied and maintained
- [Repo2Skill-Evo](https://arxiv.org/abs/2608.21964), the study of skills that go stale after a release
- [Dynamic Agent Skills](https://arxiv.org/abs/2607.10113), the survey of 124 papers
- [Agent Skills in the Wild](https://arxiv.org/abs/2601.10338), the study of 31,132 skills
