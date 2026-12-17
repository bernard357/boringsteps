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

Since the concept has been documented on Martin Fowler's website, everybody around me refers daily to [Spec-Driven Development (SDD)](https://martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html). OpenSpec? BMAD? Spec Kit? AI-DLC? Any other? Home-grown? Whatever your specific way of working or methodology on SDD, in the end you may write Markdown files, add constraints and skills, and let a frontier model do the rest. The results are good enough that many teams now believe their specs cover the full spectrum of requirements.

Then the agent writes the tests too. It writes them from the same specification, and the CI pipeline turns green. At this point, ask yourself a simple question: who decided what the gate checks? If the answer is "the agent, from the spec", then the release gate is no longer under human control.

This post is about that gap, and about a technology that most people building agents have never used, or tried once and put aside: Gherkin.

__In short.__ A spec constrains what an agent generates. It does not control the actual behaviour of the resulting agentic system. When the tests come from the same spec as the code, a gap in the spec passes through both. Security practitioners learned long ago that a control has to sit outside the system it controls. Release gates for generated agentic systems need the same independence, that is: a short behavioural contract, owned by humans, out of reach of the coding agent, and run in CI before production. I believe that Gherkin fits this role better today than it ever did for deterministic software.

## Just an illusion: specify the tests

Of course, a spec reduces the space of what the agent is likely to produce. That is its job, and it does it well. But a constraint on the input is not a check on the output. Agents run on statistical models. The same request can produce a variety of generations: another sequence of tool calls, other arguments, another answer. Nothing has to change in the code or in the prompt for the behaviour to vary. A change of model or of prompt makes it vary more.

Like others, I usually address these culprits with generated tests. [Test-Driven Development (TDD)](https://en.wikipedia.org/wiki/Test-driven_development) used to be tedious and costly. Coding agents make it easy to adopt. Every popular method supports it in some form. In [Spec Kit](https://github.com/github/spec-kit), tests are tasks that the agent implements like any other. The [BMAD Method](https://github.com/bmad-code-org/BMAD-METHOD/blob/main/docs/build/test-completed-work.md) has a skill that generates end-to-end tests from the existing code. [AWS AI-DLC](https://github.com/awslabs/aidlc-workflows) generates test instructions during its build-and-test stage. I can bring some secret sauce on tests in my recipes. Your team probably does as well. Generated tests are useful. They allow pretty good testing coverage at low cost. The trouble is where they come from.

## When agents write the tests, who holds the gate?

Safety engineers have a name for this situation: a [common-cause failure](https://en.wikipedia.org/wiki/Common_cause_failure). This happens when two parts of a system that are supposed to protect each other share a single cause of failure. In coding agents, the code and the tests come from a single set of specifications. In generated agentic systems, both the code and the related tests come from a single author: the coding agent. So, if the specification is ambiguous about a refund that needs confirmation, then the code and the tests will agree on the same wrong reading, and CI will be green.

During a recent discussion, a platform leader put it like this: behavioural tests can prevent disasters before they reach production. The word "disaster" is not too strong. A skipped eligibility check, one run in ten, is a refund paid without authorization in production.

But, please, do not ask me to review carefully the zillions of tests generated by my coding agents. This is impossible. And based on my experience, code and tests are what modern agents are really good at. Why not ask somebody else to find the needle in the haystack?

## This has been solved. Another boring challenge.

If the separation of the builder and the checker is the way to go, then this is barely a new idea. Before the DevOps and Continuous Integration revolutions, around 2010, validation teams were distinct from development teams. Critical industries never gave up the principle. NASA runs an [Independent Verification and Validation program](https://www.nasa.gov/ivv-overview/), and avionics standards such as [DO-178C](https://en.wikipedia.org/wiki/DO-178C) require verification by someone other than the author at the higher levels of assurance.

The DevOps and SRE movements blurred the line between building and running, for good reasons. But SRE kept an external contract: the service level objective, agreed with the product side, with an error budget enforced on the system. The team that builds the service does not get to decide, on its own, what "reliable enough" means.

Security offers the clearest parallel. The [reference monitor](https://en.wikipedia.org/wiki/Reference_monitor) concept, from 1972, says that an access control must always be invoked, be tamper-proof, and remain outside the subject it controls. This is why permissions for agents are enforced by a policy engine such as [Cedar](https://www.cedarpolicy.com/), outside the agent itself. Nobody would let an agent write its own permission policy from the spec it is working on.

For agentic systems that become critical to the business, we need the same separation in testing. If the specs are part of the system under test, then an effective gate requires a contract that is distinct from the specs. Other files, and maybe not in Markdown format.

## What a behavioural gate has to be

Let us turn this into a set of requirements:

- __Behavioural control in pre-production, enforced by CI.__ The gate runs before release, in the pipeline, and it blocks the merge when the behaviour is not what was agreed. Note that this is a different job from runtime policy. MCP gateways, Cedar, guardrails and permission boundaries enforce rules on every action in production. A test only samples behaviour before release; it gives evidence, not a guarantee. You need both. The behavioural gate is the part that tells you, before the release, whether the agent behaves well enough to be exposed to the runtime controls at all. And because behaviour varies between generations, the gate may run a scenario several times and assert a pass rate where the behaviour is not deterministic.

- __A narrow contract, owned and curated by humans.__ The contract is small on purpose: the critical journeys, the refusals, the safety rules, the budgets. It is short enough to be read and reviewed for real. A behavioural contract of 500 generated scenarios is just another pile of tests that nobody reads. In addition, the coding agent must not be able to change it. Enforce that control in your git back-end, e.g., GitHub. Then educate your coding agents via AGENTS.md or similar.

- __Independent of the agent harness.__ The contract does not live inside the agents, and it does not interfere with them. You can change from one agent harness to another, or from Spec Kit to another method, and the contract still runs. The gate observes the agent under test from the outside, through its tool calls, their order and arguments, its answers and its costs. It does not depend on how the code was produced.

## What a behavioural contract looks like

Gherkin is a plain-text format for describing behaviour as examples. It was introduced with [Cucumber](https://cucumber.io/docs/gherkin/reference/) in 2008, based on the ideas of [Behavior-Driven Development](https://dannorth.net/introducing-bdd/) by Dan North. Scenarios are bundled in feature files. Each scenario is a dynamic example, described as steps: `Given` sets the context, `When` triggers the behaviour, `Then` states what must be true. A test runner binds each step to code, so the file is both readable and executable.

For example, you could shape behaviour on refund requests like this:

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

You can review it quickly. You do not need to know the code of the agent, nor the spec it was built from. The first scenario fixes an order between two tools and the amount paid. The second states a refusal. The third is the one that matters most for a statistical system: the agent is run 20 times, the eligibility check has to happen in all of them, and at most one run in 20 is allowed to fail for another reason. In other terms, the contract states what must always happen, and how often the rest must happen.

Have you noticed what this contract does not say? It does not mention prompts, models, frameworks or classes. The same contract would apply to AWS Strands and to DeepSeek Harness or for another autonomous agentic loop. It describes behaviour that you can observe from outside the agent. This is what makes it separate from the specification. Feature files capture the essence of behavioural rules expected from business agentic systems. They should be narrow, stable, traced in git, and managed by named owners.

## Gherkin is back

If you have met Gherkin before, maybe you pushed back. Many teams did. They wrote feature files that nobody outside engineering ever read. They maintained layers of step definitions that broke at every refactoring. For deterministic code, the scenario often duplicated a unit test that was faster and simpler to write.

The cost was real and the return was thin, so Gherkin stayed a niche expertise for twenty years. I observe that agentic systems change both sides of that equation.

On the cost side, writing and binding scenarios is exactly the kind of work that agents do well. An agent can draft a feature file from a specification, and scaffold the step definitions. The human keeps the part that agents should not own: deciding which scenarios form the contract, and double-check the implementation of the steps.

Now, the value side. The behaviour of an agent cannot be pinned by a unit test. It is a trajectory of tool calls, with arguments and an order, spread over a variety of generations. The scenarios in Gherkin grammar describe exactly that. What can be observed, step by step, written as examples. The feature files are easier to check than complex tests generated by coding agents. They are short enough to be inspected in pull requests, by product owners and by risk officers.

Do you remember that neural networks were described decades before the cloud infrastructure made them practical? Gherkin waited as well, but for a different reason. Gherkin needed a kind of software whose behaviour is uncertain enough to deserve an external, human-readable contract. Agents are that kind of software.

## For Python agents: pytest-bdd, extended to agents

If your agents are written in Python, then the Gherkin ecosystem is already in your stack. [pytest-bdd](https://github.com/pytest-dev/pytest-bdd) runs feature files as pytest tests, in the CI you already have.

We extended it to agents with [pytest-agent-bdd](https://github.com/bernard357/pytest-agent-bdd), an open-source pytest plugin. It provides the steps used in the example above: tool calls, order, arguments, budgets of tokens and of tool calls, pass rates over repeated runs. It also covers judges for answers that need a semantic check. It can even help you validate the judge itself against reference labels. Adapters connect it to LangGraph, the OpenAI Agents SDK, Strands Agents, Pydantic AI and Pi. In fact, you can instrument any Python callable. You can also record generated text and judgments, and replay them in CI for auditability.

For teams that use Spec Kit, a community extension drafts a feature file per user story from `spec.md`, with the requirement identifiers as tags. Note that the resulting feature files are drafts. This saves you the blank page, yet you do need to curate feature files before they become your contract. You build it (the feature file), you own it (the behaviour).

The [pytest-agent-bdd](https://github.com/bernard357/pytest-agent-bdd) plugin is young. The integration into the `pytest` ecosystem is done. The instrumentation of popular agent harnesses has been proven, including Pi (which is not Pythonic). The retrofit of existing specifications has been explored on Spec Kit.

This is a promising start. Now the rubber has to hit the road, and you can help. Try it yourself. Select an agent, spend one hour on one critical journey, produce a feature file. Test it. Tell us where it falls short.

## What to take away

Maybe you will just agree with the problem statement, and you will find other ways to deal with it. That is perfectly fine.

Specifications constrain generation, but they don't verify it. When the same specification produces the code and the tests, then your release gate inherits the gaps of the specification. Nobody outside the loop holds it.

If this story appeals to you, here is what you can try this week:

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
