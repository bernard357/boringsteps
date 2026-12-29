---
title: "You skillified everything. Now what?"
date: 2026-12-29
tags: [agentic, skills, claude-code, opencode, supply-chain]
excerpt: "Writing an agent skill takes minutes. Keeping it correct across agents, machines and colleagues is the real work. Where to put each skill, how to ship it, and what we observed when we tested it."
eyebrow: Agentic Pattern
image: /social/life-cycle-of-agentic-skills.png
image_alt: A garden of skills, where a robot sows seeds, a person waters a healthy skill next to its stale copy, and old skills rest in a compost bin
state: production
---

# You skillified everything. Now what?

![A garden of skills. A robot sows seeds from a bag of skills. In the bed, two seedlings grow next to a healthy review skill and two copies of a deploy skill: one is stale and bent, the other is smiling and watered by a person. On the right, old skills rest in a compost bin marked retired.](./media/agentic-skill/skills-garden.png)

Alice and Bob are software engineers in the same company. Alice has a strong preference for working on Claude. Bob is leaning towards OpenCode. Both rely on a skill named `deploy` for updating the production environment. So far so good. But they soon uncover that they handle different versions of this critical skill. For Alice, Claude Code executes a stale copy of `deploy` in her personal folder. For Bob, OpenCode executes the copy of the skill in the project repository. In other terms, the same request on the same code can follow two different procedures, and nobody gets a warning.

How do we get there? In April 2026, Garry Tan described a practice that he calls [skillify](https://x.com/garrytan/article/2046876981711769720). When an agent fails, turn the fix into a skill, with a script, tests and evals, so that the same failure cannot come back. Many of us work like this now, and skills accumulate. The same article reports that after one month of intense practice, more than 40 skills were created. But an audit found 6 skills that the agent could not reach. They existed on disk, and the agent had no way to know about them.

__In short.__ A skill is written in minutes, then it is copied, and after some months nobody knows which copy is the right one. How can we improve skill management? This is another boring but necessary homework, which combines public analysis with narrow tests. Others have already explained why skills need a life cycle. Here we look at what happens in practice, with tests on Claude Code and OpenCode, and with an audit of our own skills. There are surprising divergences across tools. We provide guiding principles that, in the end, position skills as another dependency to manage. The GitHub CLI now better supports skills, as does `npx skills`, and these are helpful.

## Skillify only gives birth

As per [the CoALA paper (Cognitive Architectures for Language Agents)](https://arxiv.org/abs/2309.02427), which provides a blueprint for agents with working, episodic, semantic, and procedural memory plus decision loops, skills are procedural long-term memory exposed to agentic software.

As defined by Anthropic in October 2025, an [agent skill](https://agentskills.io/specification) is a reusable package of instructions, scripts, and reference files that teaches an AI coding agent how to perform a particular task.

For example:

- `review-business-model`: review a business model using defined standards.
- `dispatch-customer-request`: react to some input from a customer.
- `terraform`: help with Terraform workflows.
- `git-commit`: follow conventions when creating commits.

Technically, an agentic skill typically contains a `SKILL.md` file with YAML metadata and instructions. Selected parts of [the YAML metadata (aka, "front-matter")](https://agentskills.io/specification#frontmatter) are injected into every prompt given to a model. The model can load the full skill when needed, and this makes the skill content visible in subsequent prompts.

The call to action from Garry Tan relates to the revolution in business automation brought by agentic skills. Where [Standard Operating Procedures (SOP)](https://en.wikipedia.org/wiki/Standard_operating_procedure) explain processes to human beings, agentic skills also package several operational capabilities. Typically:

1. Knowledge: What the agent needs to know.
2. Instructions: How the task should be performed.
3. Decision logic: How to handle different situations.
4. Tools: Which external systems or capabilities to use.
5. Enforcement: What the agent must not do.
6. Quality criteria: How to verify that the result is correct.

If skills become the main pillar for modern business execution, then they deserve an explicit life cycle. Max, at rmax.ai, describes [the full chain from acquisition to retirement](https://rmax.ai/notes/skill-lifecycle-platform-primitive/) for enterprise platforms. Remy maps [the research on each stage](https://redreamality.com/blog/agent-skills-2026-survey-lifecycle-map/), and an academic survey covers [124 papers](https://arxiv.org/abs/2607.10113) on skill libraries that change over time.

If you don't have one, here is a simplified representation of the life cycle for corporate skills:

![The life cycle of a skill is a loop of four steps: test, share, observe, revise, and test again. A new skill enters the loop at the test step, after capture. An old skill leaves the loop at the observe step, and is retired.](./media/agentic-skill/skills-life-cycle.excalidraw.png)

In the absence of comprehensive skill management, field deployments stick to stuff that has been pushed once. As Saqueib Ansari [explains](https://dev.to/saqueib/claude-code-skills-need-maintenance-not-just-a-good-first-draft-3bae), a skill that is out of date does not fail loudly. The agent continues to follow it, and the output looks plausible. He recommends giving each skill an owner, a date of last review, and a list of changes that trigger a new review.

Our fascination with everything related to Artificial Intelligence can make us seek definitive answers, including skills. Some data points converge on our current laziness on the topic:

- We are still referring to skillify as if it was carved in stone. But it is still evolving quickly. Its [first version](https://github.com/garrytan/gbrain/blob/d8613366a53380b23904d1a4e2c519025fc3bed9/skills/skillify/SKILL.md) in April had a checklist of 10 items. The [version of December](https://github.com/garrytan/gbrain/blob/bb91d56d8c5b7dec6e9a3be810dc672548a4ae97/skills/skillify/SKILL.md) has 15, and the history of the file counts 15 commits.

- Researchers followed [2,462 skills copied from a public registry](https://arxiv.org/abs/2607.00911) into other repositories. 53% of them were never modified after the copy. Among these, 40% missed at least one update that had been made at the source.

- Another team looked at [105 selected releases of 57 repositories](https://arxiv.org/abs/2608.21964), mostly in the field of AI. Each of these releases made a part of the related skills obsolete. Six agents were asked to update the skills, and the best one reached a score of 69.7% (F1, a balance between what was missed and what was changed by mistake).

So, if you already manage skills consistently in your enterprise, you are doing better than most businesses nowadays. As observed, we cannot rely solely on agents for improving the situation auto-magically.

And the competition in coding agents has created a minefield on skills. Let us have a practical look.

## Coding agents have different views on skills

Popular coding agents share the same [format](https://agentskills.io/specification), a folder with a `SKILL.md` file. There is also a growing acceptance of folders named `.agents/skills` for locating skills. But popular tools maintain differentiating behavior with their explicit names in skill folders.

Also, if you distinguish skills deployed at user level and at repository level, beware of name collisions. Some agents go for the repository version. Others stick to the user version. And some do not document what they do.

The table below reflects our tests and our analysis of the documentation in December 2026.

| Agent | Skills in repository | Skills in user space | Same name in both? |
| --- | --- | --- | --- |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/` | `~/.claude/skills/` | The user copy wins (documented and tested) |
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `.agents/skills/` | `~/.agents/skills/` | Both can appear |
| [Copilot CLI](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference) | `.github/skills/`, `.agents/skills/`, `.claude/skills/` | `~/.copilot/skills/`, `~/.agents/skills/` | The repository wins |
| [Cursor](https://cursor.com/docs/context/skills) | `.cursor/skills/`, `.agents/skills/` | `~/.cursor/skills/`, `~/.agents/skills/` | Not documented |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/skills.md) | `.gemini/skills/`, `.agents/skills/` | `~/.gemini/skills/`, `~/.agents/skills/` | The repository wins |
| [Kiro](https://kiro.dev/docs/skills/) | `.kiro/skills/`, `.agents/skills/` (CLI 3.7.1 or later) | `~/.kiro/skills/`, `~/.agents/skills/` (CLI 3.7.1 or later) | The repository wins |
| [OpenCode](https://opencode.ai/docs/skills/) | `.opencode/skills/`, `.claude/skills/`, `.agents/skills/` | `~/.config/opencode/skills/`, `~/.claude/skills/`, `~/.agents/skills/` | The repository wins (tested) |

The folder `.agents/skills/` is close to a common place, but Claude Code does not read it. Therefore, a team that uses several agents needs at least two folders.

The table explains observations from Alice (on Claude) and Bob (on OpenCode). We installed two skills with the same name, one in the project space and one in the user space. With the very same pair of folders, `.claude/skills/` and `~/.claude/skills/`, Claude Code 2.1.358 executed the user copy, and OpenCode 2.4.3 executed the project copy. For Claude Code, this is the [documented rule](https://code.claude.com/docs/en/skills). It still surprises people: one user [reported it as a bug](https://github.com/anthropics/claude-code/issues/89207), and another one [asked for the project copy to win](https://github.com/anthropics/claude-code/issues/93075). In addition, OpenCode lets you list extra skill folders in its configuration. When we listed `~/.agents/skills` there, the order was reversed and the user copy won. In other terms, for OpenCode, the priority between the project space and the user space depends on its configuration.

## Reference assets and executable scripts

The specification recommends keeping `SKILL.md` [under 500 lines](https://agentskills.io/specification#progressive-disclosure), and moving detailed material to separate files. The agent loads these files only when they are needed. This is called progressive disclosure. The [best practices](https://agentskills.io/skill-creation/best-practices#structure-large-skills-with-progressive-disclosure) add an important detail: tell the agent when to read each file, because a generic "see references" is not enough.

The [public skills of Anthropic](https://github.com/anthropics/skills) are good examples to look at:

- [`pdf`](https://github.com/anthropics/skills/tree/main/skills/pdf) has a short `SKILL.md` for common tasks. Filling forms is explained in `FORMS.md`, advanced usage in `REFERENCE.md`, and 8 Python scripts do the work on files.
- [`mcp-builder`](https://github.com/anthropics/skills/tree/main/skills/mcp-builder) keeps separate guides for Python and for Node.js. The reference files are about 10 times larger than `SKILL.md`, and the agent reads only the ones that it needs.
- [`skill-creator`](https://github.com/anthropics/skills/tree/main/skills/skill-creator) comes with an HTML template in `assets/`, for the review of test results by a human being.

Scripts are what make a skill deterministic. On a coding agent they run with your rights: your files, your credentials, your network. They bring efficient processing capabilities on large or encoded data sets.

As a compound example, a skill that generates Excalidraw diagrams needs at least 2 things: the Excalidraw grammar and a script to handle binary files. The vocabulary used by Excalidraw can be expressed as a reference file mentioned in the skill. One Python script can embed the generated scene into a `.excalidraw.png` file, using appropriate conventions for PNG files.

```text
create-excalidraw/
├── SKILL.md                         # when to use it, workflow, style, final checks
├── references/
│   └── element-reference.md         # the grammar: shapes, texts, arrows, bindings
└── scripts/
    └── embed_excalidraw_in_png.py   # puts the scene in the PNG file, no dependency
```

The diagram of the life cycle, above in this page, has been embedded with this script. You can open the image in Excalidraw and modify it.

Such an extension of `SKILL.md` with reference assets and with executable software is appealing. However, there are inherent limits and risks that you have to be aware of.

- Avoid binary assets - Most large models today are restricted to textual input. Think Markdown, JSON and derivatives, XML and derivatives, YAML, any programming and configuration language. But avoid office automation formats, compressed images, sounds and videos even if they are popular. The exception to this rule is when you do use a model that is adapted to binary formats.

- Code is inherently more vulnerable than a passive asset - A [study of 31,132 public skills](https://arxiv.org/abs/2601.10338) collected in December 2025 found at least one vulnerability in 26.1% of them. The rate is 40.6% for skills that bundle scripts, and 24.2% for skills made only of instructions. This is only one data point to consider cautiously. But it is indicative of a multiplying effect on vulnerabilities introduced with code in complex skills. In Claude Code, a line with `` !`command` `` is executed before the model reads the skill. You have been warned.

- Use blueprints for code in skills - As an example, the audit of our [map-reduce skill](./map-reduce-in-an-agent-skill) resulted in three high-priority findings: code could access data outside the target folder, software dependencies were not locked, and costs from execution were not approved. Related fixes are not complicated. Every piece of code requires consistent evaluation, including those embedded in skills.

- Take guardrails into consideration - When skills are brought to autonomous agents, then code should be executed in a sandbox. This can drastically limit the capabilities of the scripts, and generate unexpected errors. Also, beware of air-gapped environments, where code cannot even download dependencies. This is where the standard Python library can bring a lot compared to other languages. But if code executes within a web browser, then you are mostly limited to JavaScript.

If a skill comes with assets or with scripts, then start with this checklist:

1. Keep `SKILL.md` short, and mention when to read each reference file. Use text formats, and remove the files that are not mentioned.
2. Treat scripts as production code. Lock the dependencies, limit the files that can be read, provide a dry run, and ask for a confirmation before spending money.
3. Review the entire folder before you accept a skill from somebody else, and not only `SKILL.md`. Look for commands that run on their own, and for blanket approvals in `allowed-tools`. Then pin the version that you have reviewed.

## Only flat lists of skills are reliable

Maybe you would like to group skills in sub-folders? This could ease the management of skills. Some appealing use cases:

- You expose only top-level routing skills, and connect them to practical skills provided as sub-folders. For example, you are thinking about a packaged `github-workflows` that contains skills such as `create-github-issue`, `implement-github-issue`, `review-github-issue`, etc. Each contained skill has its own folder under `github-workflows/`, and the file `github-workflows/SKILL.md` mentions each sub-skill and when to use it.

- You allow teams to package their specific skills. For example, the engineering team could offer `engineering-best-practices`, with encapsulated procedures that are carefully tuned and tested.

__Unfortunately, such a folding pattern is currently broken.__ Claude Code seems to ignore skills put in folders, without any message. I have tested several coding agents, and the results are mixed. This is weird.

At the end of the day, sub-skills will fail silently at scale. My advice is to spend no time on the logical grouping of skills. I did it, and after several days of work, I found that folded skills were blind spots for Claude and for other agents. The situation was worse than before grouping. I had to reverse it and to go back to a flat list of skills. What a waste of time and effort! Do not make the same mistake...

For the time being, each skill should have its own top-level folder. That's it. You could use symbolic links for exposing folded skills, but certainly not manually. Instead of grouping skills, you are advised to make them as independent and uncoupled as possible.

## General skills versus specialized skills

There is general agreement that versioned skills are managed under git. The documentation of Claude Code recommends [committing project skills](https://code.claude.com/docs/en/skills), so that the team gets them too. The Technology Radar of Thoughtworks describes [marketplaces built on git repositories](https://www.thoughtworks.com/radar/techniques/agent-plugin-marketplace), because copying files between repositories does not scale. Not everybody is convinced: Dylan Etkin, at Sleuth, argues that [skills move too fast for git](https://www.sleuth.io/post/agent-skills-move-too-fast-for-git), since the cycle of commit, review and merge is heavy for a draft. This is a fair point for personal skills. But for skills that other people rely on, I believe that managed changes are the preferable approach.

This is giving us a basic question. Should skills go to consolidated repositories that can be fetched into user spaces of employees? Or should we spread skills across multiple repositories, so that they are exposed in contexts?

For example, a skill `working-backwards` is an SOP that can be used for any new product of a company. But `skills/duckdb-vectors/SKILL.md` would obviously interest only users of the `duckdb-vectors` software package. This skill should be part of the package itself. Between these two extremes, you may have developed your home-grown skills, for your personal usage.

Personal skills are often a good start for project skills and for team skills. A full gradation is fruitful, and we should recognize it. Let the scope of the knowledge decide:

- Project skill - If the skill depends on one code base, then it lives in this repository. It is iterated in tickets along with the code that it describes, and it comes with every clone of the repository. The `duckdb-vectors` package [on GitHub](https://github.com/bernard357/duckdb-vectors) is an example of this pattern. Management costs of such skills are blended into project costs.

- Personal skill - If the skill follows you across projects, then it lives in one of your personal repositories. Install this at user level across computers and environments that you rely on. There are no explicit management costs for such skills. You are on your own to devote some time and effort to these, or not.

- Team skill - If several people rely on the skill, then move it to a shared repository, and manage it as a standalone digital product. Install this at user level across all computers and environments accessed by your team. The `working-backwards` example falls there. Even if management costs are limited, you need at least an explicit owner assigned, and some availability of this person to take care. These are true SOPs.

A skill can be moved around. Typically, it starts in a project. When you copy it to a second project, this is the signal to move it to a shared place and to delete both copies. Do not keep the old copy "just in case", because of the precedence rules that we have seen above. Gene Avakyan, who builds a registry of skills, says it well: such a copy is [a fork without the discipline of a fork](https://agentprizm.com/blog/versioning-governing-agent-skills).

If you want only one thing from this post, then take this decision rule:

```mermaid
flowchart TD
    A{Does it depend on one code base?} -->|Yes| B[Folder in this repository]
    A -->|No| C{Do other people rely on it?}
    C -->|No| D[Your personal repository]
    C -->|Yes| E[Shared repository with an owner]
```

Note that a user-level folder stays on one machine. When agentic environments are deployed in the cloud, then you have to push skills there. Typically, cloud sessions of Claude Code do not read your `~/.claude/skills/`, even if you run them via the desktop application. They read the skills that are committed in the project. For the other skills, this is where you need a plugin marketplace.

## Ship to Claude with versioned GitHub repositories

The diagram below depicts the target configuration for the deployment of the Claude desktop application. Since cloud sessions do not have access to local user space, they have to be connected to some repository privately. A plugin installed on your computer is not visible there either: each person adds it to their [claude.ai account](https://code.claude.com/docs/en/plugins/install), or an administrator does it for the organization.

```mermaid
flowchart LR
    SkillRepo["Repository of skills"] -->| private marketplace | ClaudeCloud
    SkillRepo --> SkillClone
    SkillClone["~/.claude/skills/"] --> ClaudeLocal
    subgraph Claude
        ClaudeCloud["cloud session"]
        ClaudeLocal["local session"]
    end
```

A private GitHub repository is enough to host a marketplace. Your colleagues add it with `/plugin marketplace add owner/repo`, and the git credentials that are already on their machine give the access. Without credentials, the marketplace cannot be added.

The trap is in the version. We published a plugin with `"version": "1.0.0"`, then we changed the skill and we left the version as it was. After an explicit update, the users still had the old content, and the tool told them that they were at the latest version. When we removed the field `version`, each commit became a new version and the change was delivered. If you do not have a release process, then leave the version out.

By default, users of your marketplace receive nothing automatically. Either each person turns on the auto-update, or an administrator does it for everyone in the managed settings. As soon as you have an administrator, we recommend the second option, because nobody has to remember anything.

For the organization around the marketplace, look at the [experience of AutoScout24](https://tech.autoscout24.com/blog/posts/designing-a-coding-agent-skills-marketplace/). Each plugin has an owner in the `CODEOWNERS` file, and an automated check on each pull request validates, among other things, that the version has been bumped. This is a good answer to the trap above. Note that their Codex users install skills from the same repository, with `npx skills`.

## Ship with Vercel `npx skills`

Vercel maintains two complementary tools. [skills.sh](https://skills.sh) is a public directory, where you can search for skills and see how many times they have been installed. [`npx skills`](https://github.com/vercel-labs/skills) is the command line that installs them, for Codex, Claude Code, OpenCode and more than 70 other agents.

There is nothing to upload. Push your skills to a git repository, and give the command to your colleagues. According to the [documentation](https://skills.sh/docs/faq), a public skill appears in the directory by itself when people install it, thanks to anonymous telemetry. A private repository works with the same command, with the git credentials of each person.

```mermaid
flowchart LR
    SkillRepo["Repository of skills"] -->| npx skills add | ProjectFolder
    SkillRepo -->| npx skills add -g | UserFolder
    subgraph Codex
        ProjectFolder["project: .agents/skills/"]
        UserFolder["user: ~/.agents/skills/"]
    end
```

We have tested the project installation with version 1.13.1, for three agents at once:

```shell
$ npx skills add bernard357/boringsteps --skill map-reduce -a codex -a opencode -a claude-code
```

One single copy goes to `.agents/skills/`, where Codex and OpenCode find it. For Claude Code, the tool adds a symbolic link in `.claude/skills/`. This is a good answer to the problem of multiple folders. In addition:

- The file `skills-lock.json` records the exact commit and a checksum. Commit this file with the project, and `npx skills install` restores the same version elsewhere.

- The installed `SKILL.md` is identical to the source, and the origin of the skill is recorded only in the lock file. Therefore, if somebody copies the folder of the skill to another place, then the lineage is lost. This is a difference with `gh skill`, described below.

- Run `npx skills check` to look for updates and for local changes, and `npx skills update` to move forward.

- To pin a release, put the tag in the command: `npx skills add owner/repo@v1.2.3 --skill my-skill`.

- Telemetry is active by default. As per the documentation, only public GitHub repositories are reported. Set `DISABLE_TELEMETRY=1` to turn it off. Note that this also disables the security audits of skills.sh.

## Ship with GitHub CLI

GitHub has announced [recent support of skills](https://blog.github.com/changelog/2026-04-16-manage-agent-skills-with-github-cli/). The new command `gh skill` makes it easy to discover, install, manage, and publish agent skills from GitHub repositories. This works across multiple agent hosts including GitHub Copilot, Claude Code, Cursor, Codex, and Gemini CLI. I tested OpenCode as well, with success.

```mermaid
flowchart LR
    SkillRepo["Repository of skills"] -->| gh skill install | OpenCodeProject
    SkillRepo -->| gh skill install --scope user | OpenCodeUser
    subgraph OpenCode
        OpenCodeProject[".agents/skills/"]
        OpenCodeUser["~/.config/opencode/skills/"]
    end
```

The GitHub extension to skills is a natural fit, if you observe that versioning is already covered with git commits, and that there is a single data model behind it.

Nevertheless, be aware of the following tips before your possible adoption of `gh skill`:

- When `gh skill` installs a skill, it writes tracking metadata (repository, ref, tree SHA) directly into the front-matter of `SKILL.md`. Because provenance data lives inside the skill file itself, it travels with the skill no matter where it ends up. Lineage of skills is becoming straightforward.

- If you pass `--agent` twice, then only the last agent receives the skill, without a warning. Run one command per agent.

    ```shell
    $ gh skill install bernard357/boringsteps map-reduce --agent claude-code
    $ gh skill install bernard357/boringsteps map-reduce --agent opencode
    ```

- The executable permission of scripts is lost. Start scripts with an interpreter or with `uv run`.

- If you edit an installed copy, then the next update that brings a new version erases your edit, and you get no warning message. As usual with git-enabled distribution, change the source, not the copy.

## Integrate skills into autonomous agents

A coding agent does a lot of work behind the scenes. When you build your own agent, then the harness has to do it. There are three responsibilities to consider:

1. Discover: read the name and the description of each skill, and put them in the instructions of the model.
2. Load: provide a tool to the model, so that it can get the full `SKILL.md` when the task requires it.
3. Execute: decide if the agent can read the other files of the skill, and if it can run the scripts. Then decide where.

[Pydantic AI](https://pydantic.dev/docs/ai/harness/skills/) covers the first two with the capability `Skills`, from the package `pydantic-ai-harness`. Here is an example where the agent ships with its own folder of skills:

```python
# /// script
# requires-python = ">=3.12"
# dependencies = ["pydantic-ai-harness[skills]", "pydantic-ai-slim[anthropic]"]
# ///
from pathlib import Path

from pydantic_ai import Agent
from pydantic_ai.workspaces import LocalWorkspaceBackend
from pydantic_ai_harness import Skills

APP = Path(__file__).resolve().parent  # contains skills/code-review/SKILL.md

agent = Agent(
    "anthropic:claude-sonnet-5-6",
    capabilities=[Skills("skills", workspace=LocalWorkspaceBackend(APP))],
)

print(agent.run_sync("Review the last change").output)
```

How does it work under the hood? On the first turn of the conversation, the model sees one line per skill and one tool, `load_capability`. After the call to this tool, it receives the instructions of the skill.

Note that `Skills` looks only at the folders that you list. It ignores `.claude/skills/` and your home directory, so there is no collision of names with personal skills.

This specific harness allows for the loading of assets, but only if you pass `read_files=True` explicitly. The execution of scripts is not covered natively. This would require a shell in a workspace that you provide. In production, this should be a sandbox.

For a complete example with scripts on another harness, look at how we use [Strands Agents with the map-reduce skill](./map-reduce-in-an-agent-skill#in-an-autonomous-agent-with-strands).

## Declare skill dependencies for autonomous agents

Instead of bundling skills explicitly in a harness, you could declare skills that you are relying on, and let a tool do the binding on your behalf. This is the approach of [Agent Package Manager (APM)](https://microsoft.github.io/apm/), an open-source project from Microsoft. If you know `package.json` and its lock file, then you already know the principle.

The file `apm.yml` lists the skills, and can also list plugins and MCP servers:

```yaml
name: digest-agent
version: 1.0.0
targets: [claude, codex, opencode]
dependencies:
  apm:
    - git: bernard357/boringsteps
      skills:
        - map-reduce
```

Here is what we observed on APM usage:

- `apm install` puts the skill in `.claude/skills/` and in `.agents/skills/`. It also writes `apm.lock.yaml`, with the exact commit and a checksum for each file.

- `apm install --frozen` installs what the lock file says, and nothing else. When we modified a deployed skill by hand, the command stopped with an error. This is what you want in a pipeline.

- `apm audit` lists the files that have been modified locally. For pull requests, the documentation recommends `apm audit --ci`.

In addition, a company can write a policy that lists allowed sources. But APM controls what is installed, and not what is executed. In other terms, you still need a sandbox at run time.

## Manage private registries of trusted skills

Because agentic skills are becoming differentiating assets for the business, they need adapted protection schemes. The table below illustrates how technology vendors and service providers are quickly expanding their portfolio in this area.

| Solution | Discover | Publish | Version | Govern | Distribute |
|---|---|---|---|---|---|
| GitHub `gh skill` | ✓ | ✓ | ✓ | Partial | ✓ |
| Vercel `npx skills` | ✓ | With git | ✓ | Partial | ✓ |
| Microsoft APM | ✓ | ✓ | ✓ | ✓ | ✓ |
| JFrog Skills Registry | ✓ | ✓ | ✓ | ✓ | ✓ |
| AWS Agent Registry | ✓ | ✓ | ✓ | ✓ | ✓ |
| Google Skill Registry and Agent Registry | ✓ | ✓ | ✓ | ✓ | ✓ |
| Port | ✓ | ✓ | With git | ✓ | ✓ |
| Skilly | ✓ | ✓ | ✓ | ✓ | ✓ |

Here is a short introduction to each solution:

- [GitHub `gh skill`](https://cli.github.com/manual/gh_skill) - Commands of the GitHub CLI, to search, install, update and publish skills. Releases can be made immutable.

- [Vercel `npx skills`](https://github.com/vercel-labs/skills) - The open-source command line behind [skills.sh](https://skills.sh). It can refuse commits that are too recent or that are not signed.

- [Microsoft APM](https://microsoft.github.io/apm/enterprise/org-marketplace/) - The dependency manager described above. It also supports a marketplace for your organization, and policies on allowed sources.

- [JFrog Skills Registry](https://docs.jfrog.com/ai-ml/docs/skills-registry) - Skills are managed as packages in Artifactory, with immutable versions. They are scanned with Xray before they can be installed. The [enforcement of policies](https://docs.jfrog.com/ai-ml/docs/govern-the-skills-registry) is in preview.

- [AWS Agent Registry](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry.html) - A catalog of agents, MCP servers and skills in your AWS account, generally available since August 2026. Skills are uploaded, or synchronized from Amazon S3 or GitHub, then approved before other people can find them.

- [Google Skill Registry](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/skill-registry) - A private repository of skills with immutable revisions, not yet generally available. [Agent Registry](https://docs.cloud.google.com/agent-registry/overview) is the companion for governance across Google Cloud projects.

- [Port](https://docs.port.io/agent-management/ai-registry/skills/skills-registry/) - An internal developer portal. Skills stay in git, and Port adds owners, reviews, scorecards, and suggestions of skills to retire.

- [Skilly](https://github.com/scalefocus/skilly) - An open-source registry from Scalefocus, that you host yourself. Access is managed with Microsoft Entra ID, and skills are installed with `npx skills`.

This landscape is moving fast, and we have tested only the first three. If you have few skills, then a git repository is enough. Consider a registry when you have to prove who approved a skill, and who is using it.

## Gardening your skills

If your organization is already creating skills steadily, then the next maturity level is likely to pin systematic reviews on your agenda. This is similar to gardening, where small actions can have big positive effects, if done in due time.

| Phase | Guidance |
|---|---|
| Capture | Skillify! Check possible open-source skills as starting points. |
| Test | Tune behavior on 2 coding agents, and on 2 autonomous agents. Review with peers. |
| Share | Project or corporate repository? `gh` or `npx`? Private marketplace for Claude anyway. |
| Observe | Arrange monthly sessions with real users. Focus on friction points. |
| Revise | Ticket-driven changes. Periodically enhance the continuous integration of skills. |
| Retire | Spot stale skills. A skill without a roadmap may be a zombie. |

Alice and Bob do not need a new platform. They need one source for the skill `deploy`, one owner, and no forgotten copy in a home directory. Start there with your own skills: list them, delete the duplicates, and put a name next to each one that stays. If nobody wants to put a name, then you have found a candidate for retirement.

## Further reading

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
