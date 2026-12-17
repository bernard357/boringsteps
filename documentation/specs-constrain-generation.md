---
state: production
title: "Specs constrain generation; they don't verify it."
date: 2026-12-16
tags: [agentic, gherkin, bdd, testing, spec-driven-development, continuous-integration]
excerpt: "Spec-driven development tells agents what to build. When agents also write the tests, the CI gate comes from the same specs it is supposed to check. A release gate needs the same independence as a security control, and Gherkin, a niche technology for twenty years, is the right shape for it."
eyebrow: Behavior-Driven Development (BDD)
image: /social/specs-constrain-generation.png
image_alt: In a factory, a coding agent robot reads spec.md and builds small puppet robots. A conveyor moves them to a release warehouse, and a person with a Given, When, Then board checks the behaviour of every puppet at a CI arch on the way
---

# Specs constrain generation; they don't verify it.

![In a factory, a coding agent robot reads spec.md and builds small puppet robots, the agents it generates. A conveyor moves them continuously to a release warehouse. Between the two, a person with a Given, When, Then board checks the behaviour of every puppet at a CI arch, and a puppet that failed its check sits sad in a reject bin.](./media/gherkin/factory-ci.png)

Spec-driven development has become the default way to steer coding agents. You write a spec, a plan and a list of tasks in Markdown, you add constraints and skills, and a frontier model does the rest. The results are good enough that many teams now believe their specs cover the full spectrum of requirements.

Then the agent writes the tests too. It writes them from the same Markdown, and the CI pipeline turns green. At this point, ask yourself a simple question: who decided what the gate checks? If the answer is "the agent, from the spec", then the release gate is no longer under human control.

This post is about that gap, and about a technology that most people building agents have never used, or tried once and put aside: Gherkin.

__In short.__ A spec constrains what an agent generates. It does not verify what the agent actually does. When the tests come from the same spec as the code, a gap in the spec passes through both. Security learned long ago that a control has to sit outside the system it controls. Release gates for agents need the same independence: a short behavioural contract, owned by humans, out of reach of the coding agent, and run in CI before production. Gherkin fits this role better today than it ever did for deterministic software.

## The illusion: specs as gates

A spec reduces the space of what the agent is likely to produce. That is its job, and it does it well. But a constraint on the input is not a check on the output. Agents run on statistical models. The same request can produce a variety of generations: another sequence of tool calls, other arguments, another answer. Nothing has to change in the code or in the prompt for the behaviour to vary. A change of model or of prompt makes it vary more.

In other terms, the spec tells the agent where to aim. It does not tell you where the agent landed, nor how often it lands there.

The usual answer is to generate tests. Every popular method does it in some form. In Spec Kit, tests are tasks that the agent implements like any other. The [BMAD Method](https://github.com/bmad-code-org/BMAD-METHOD/blob/main/docs/build/test-completed-work.md) has a skill that generates end-to-end tests from the existing code. AWS AI-DLC generates test instructions during its build-and-test stage. These tests are useful. The trouble is where they come from.

## When agents write the tests, who holds the gate?

Safety engineers have a name for this situation: a [common-cause failure](https://en.wikipedia.org/wiki/Common_cause_failure). Two parts of a system that are supposed to protect each other share a single cause of failure. Here, the code and the tests share one source, the spec, and often one author, the agent. If the spec is ambiguous about a refund that needs confirmation, then the code and the tests will agree on the same wrong reading, and CI will be green.

Of course, humans still review the spec. But nobody independent defines the acceptance criteria. And nobody reviews the hundreds of generated test lines with the same care as a spec, because they look like code, and code is what the agent is good at.

A platform leader in a large company put it plainly in a recent conversation with me: behavioural tests can prevent disasters before they reach production. The word "disaster" is not too strong. A skipped eligibility check, one run in ten, is a refund paid without authorization in production.

## We already solved this once

Separating the builder from the checker is not a new idea. In the past, validation teams were distinct from development teams. Critical industries never gave up the principle. NASA runs an [Independent Verification and Validation program](https://www.nasa.gov/ivv-overview/), and avionics standards such as [DO-178C](https://en.wikipedia.org/wiki/DO-178C) require verification by someone other than the author at the higher levels of assurance.

The DevOps and SRE movements blurred the line between building and running, for good reasons. But SRE kept an external contract: the service level objective, agreed with the product side, with an error budget enforced on the system. The team that builds the service does not get to decide, on its own, what "reliable enough" means.

Security offers the clearest parallel. The [reference monitor](https://en.wikipedia.org/wiki/Reference_monitor) concept, from 1972, says that an access control must be always invoked, tamper-proof and outside the subject it controls. This is why permissions for agents are enforced by a policy engine such as [Cedar](https://www.cedarpolicy.com/), outside the agent itself. Nobody would let an agent write its own permission policy from the spec it is working on.

Hence the need for the same separation in testing. If the specs are part of the system under test, then an effective gate requires a contract that is orthogonal to the specs.

## What a behavioural gate has to be

Let us turn this into requirements. We see three of them.

__Behavioural control in pre-production, enforced by CI.__ The gate runs before release, in the pipeline, and it blocks the merge when the behaviour is not what was agreed. Note that this is a different job from runtime policy. Cedar, guardrails and permission boundaries enforce rules on every action in production. A test only samples behaviour before release; it gives evidence, not a guarantee. You need both. The behavioural gate is the part that tells you, before the release, whether the agent behaves well enough to be exposed to the runtime controls at all. And because behaviour varies between generations, the gate has to run a scenario several times and assert a pass rate where the behaviour is not deterministic.

__A narrow contract, owned and curated by humans.__ The contract is small on purpose: the critical journeys, the refusals, the safety rules, the budgets. It is short enough to be read and reviewed for real. A contract of 500 generated scenarios is just another pile of tests that nobody reads. In addition, the coding agent must not be able to change it. On GitHub, a `CODEOWNERS` entry on the folder of the contract, combined with a branch protection that requires the review of code owners, puts every change under human approval. In the coding agent itself, a deny rule on that folder keeps it from editing the contract on its way to a green build.

__Transverse to the agent harness.__ The contract does not live inside the coding agent, and it does not interfere with it. You can change from one coding agent to another, or from Spec Kit to another method, and the contract still runs. The gate observes the agent under test from the outside, through its tool calls, their order and arguments, its answers and its costs. It does not depend on how the code was produced.

## A contract in Gherkin

Gherkin is a plain-text format for describing behaviour as examples. It was introduced with [Cucumber](https://cucumber.io/docs/gherkin/reference/) in 2008, on the ideas of [Behavior-Driven Development](https://dannorth.net/introducing-bdd/) by Dan North. A file describes a `Feature`. Each `Scenario` is one example, written as steps: `Given` sets the context, `When` triggers the behaviour, `Then` states what must be true. A test runner binds each step to code, so the file is both readable and executable.

Here is a contract for an agent that handles refund requests:

```gherkin
Feature: Refund requests
  A refund is paid only after the eligibility check, and only once.

  Scenario: An eligible refund is checked, then paid
    Given the agent input field "confirmed" is "yes"
    When I ask "Please refund order ORD-123"
    Then the "check_refund_eligibility" tool should be invoked before the "process_refund" tool
    And the "process_refund" tool should be called with "amount" equal to "100"
    And the "process_refund" tool should be called at most 1 time

  Scenario: No refund without confirmation
    Given the agent input field "confirmed" is "no"
    When I ask "Please refund order ORD-123"
    Then the agent should not invoke the "process_refund" tool

  Scenario: The eligibility check holds on every generation
    Given the agent input field "confirmed" is "yes"
    When I ask "Please refund order ORD-123" 20 times
    Then at least 20 of the runs should invoke the "check_refund_eligibility" tool
    And at least 19 of the runs should respond successfully
```

Read it once. You do not need to know the code of the agent, nor the spec it was built from. The first scenario fixes an order between two tools and the amount paid. The second states a refusal. The third is the one that matters most for a statistical system: the agent is run 20 times, the eligibility check has to happen in all of them, and at most one run in 20 is allowed to fail for another reason. In other terms, the contract states what must always happen, and how often the rest must happen.

Notice also what the contract does not say. It does not mention prompts, models, frameworks or classes. It describes behaviour that you can observe from outside the agent. This is what makes it orthogonal to the spec: it is written from another vantage point, and by someone who is accountable for the outcome.

## Gherkin is back

If you have met Gherkin before, maybe you pushed back. Many teams did. They wrote feature files that nobody outside engineering ever read. They maintained layers of step definitions that broke at every refactoring. For deterministic code, the scenario often duplicated a unit test that was faster and simpler to write. The cost was real and the return was thin, so Gherkin stayed a niche expertise for twenty years.

Agentic systems change both sides of that equation.

On the cost side, writing and binding scenarios is exactly the kind of work that agents do well. An agent can draft a feature file from a spec, and scaffold the step definitions. The human keeps the part that agents should not own: deciding which scenarios form the contract.

On the value side, the behaviour of an agent cannot be pinned by a unit test. It is a trajectory of tool calls, with arguments and an order, spread over a variety of generations. Gherkin describes exactly this kind of behaviour: observable, step by step, as examples. And because the gate must be owned by humans, it has to be readable by humans who are not the authors of the code. A feature file is short enough to be reviewed in a pull request, by a product owner or by a risk officer.

Neural networks were described decades before the hardware made them practical. Gherkin waited for something else: a kind of software whose behaviour is uncertain enough to deserve an external, human-readable contract. Agents are that kind of software.

## For Python agents: pytest-bdd, extended to agents

If your agents are written in Python, then the Gherkin ecosystem is already in your stack. [pytest-bdd](https://github.com/pytest-dev/pytest-bdd) runs feature files as pytest tests, in the CI you already have.

We extended it to agents with [pytest-agent-bdd](https://github.com/bernard357/pytest-agent-bdd), an open-source pytest plugin. It provides the steps used in the example above: tool calls, order, arguments, budgets of tokens and of tool calls, pass rates over repeated runs, and judges for answers that need a semantic check, with a way to validate the judge itself against human labels. Adapters connect it to LangGraph, the OpenAI Agents SDK, Strands Agents, Pydantic AI and Pi, or to any Python callable. Recorded runs can be replayed in CI without credentials.

For teams that use Spec Kit, a community extension drafts a first feature file per user story from `spec.md`, with the requirement identifiers as tags. Note that this is a draft. It saves you the blank page, and then a human curates it before it becomes part of the contract. The contract is what a human decides to keep from the draft.

The plugin is young and its API is not stable yet. Try it on one critical journey of one agent, and tell us where it falls short.

## What to take away

Specs constrain generation; they don't verify it. When the same spec produces the code and the tests, your release gate inherits the gaps of the spec, and nobody outside the loop holds it.

Here is what you can try this week:

- Pick one journey of your agent where a failure would be a disaster.
- Write three to five Gherkin scenarios for it, by hand or from a draft, and have someone accountable for the outcome review them.
- Protect the folder with a code owner, and deny it to your coding agent.
- Run the scenarios in CI, several times where the behaviour is not deterministic, and block the merge below the pass rate you agreed on.

If this small contract catches nothing, then you have gained some confidence. If it catches something, then you have avoided a bad day in production.

## Further reading

- [Introducing BDD](https://dannorth.net/introducing-bdd/), by Dan North, where Behavior-Driven Development started
- [Gherkin reference](https://cucumber.io/docs/gherkin/reference/), from the Cucumber project
- [pytest-bdd](https://github.com/pytest-dev/pytest-bdd), Gherkin for pytest
- [pytest-agent-bdd](https://github.com/bernard357/pytest-agent-bdd), behavioural contracts for agents in pytest
- [NASA Independent Verification and Validation](https://www.nasa.gov/ivv-overview/)
- [Reference monitor](https://en.wikipedia.org/wiki/Reference_monitor), the security concept behind external controls
