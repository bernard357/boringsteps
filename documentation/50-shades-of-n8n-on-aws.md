---
state: draft
title: What 50 shades of n8n on AWS taught me
date: 2026-12-07
tags: [aws, n8n, cdk, finops, lessons]
excerpt: "The AWS building blocks are the easy part of running n8n in your own account. The hard part is n8n's own constraints, and I only found them by deploying, measuring and destroying for real."
eyebrow: n8n-on-aws
image: /social/50-shades-of-n8n-on-aws.png
image_alt: A robot holding an n8n.yaml file paints a house in shades of blue, next to a fan of color swatches labeled from nano to EKS
---

# What 50 shades of n8n on AWS taught me

![A robot holding an n8n.yaml file paints a house in shades of blue, next to a fan of color swatches labeled from nano to EKS.](./media/n8n/50-shades-of-n8n-on-aws.png)

[n8n](https://n8n.io) is a workflow automation tool that many teams now use to build AI agents, and a growing number of them want it inside their own AWS account. The reasons are concrete: data stays in the account, workflows can reach Amazon Bedrock, S3 or RDS with IAM, and the bill follows the usage. The usual path is to pick a template on GitHub and deploy it. Each template I looked at picks one architecture: one Fargate task with EFS, or queue mode with a fixed shape, or EKS for an Enterprise license. Then the template works for the demo, and the trouble starts later, at runtime, on details that no template mentions.

I wanted to know what it really takes. So I described the deployment options of n8n as one YAML grammar, compiled it to AWS CDK, and deployed about a dozen shapes to a real account, one after the other, before destroying each of them.

In short:

- the AWS building blocks were never the problem, n8n's own constraints were
- each constraint showed up only on a real deployment, never in a synthesized template
- each lesson is now a validation rule that speaks before anything is deployed
- a throwaway deployment is only throwaway when `destroy` leaves nothing behind, and that took more work than expected

## One file, many shades

The "50 shades" are the combinations of a handful of axes: the runtime (ECS on Fargate, ECS on EC2 hosts, EKS), the n8n topology (one process, queue mode with workers, separate webhook processors, multi-main), the database, the queue, the storage of binary data, the login wall in front of the editor, the network, and whether each resource is created or reused. There are far more than 50 valid combinations, and many more invalid ones.

The smallest file that deploys fits in six lines, once its comments are removed:

```yaml
apiVersion: n8n-on-aws/v1
name: n8n-minimal
n8n:
  version: "2.37.1"
  license:
    usage: {purpose: internal-business, accept_sustainable_use_license: true}
```

Everything else comes from a profile, from `nano` to `xlarge`. The largest sample, multi-main with a provisioned Aurora cluster, a KMS key and single sign-on, is 72 lines. The same tool reads both, and prints the monthly cost before anything is created:

```shell
$ n8n-on-aws plan -f nano.yaml --cost
Monthly cost estimate (USD, us-east-1, prices of 2026-11-19)
  ...
  total               3.70      0.61   = 4.31 a month
  note: n8n runs 238 of 730 hours a month (office hours)
```

The `nano` shape is one Fargate Spot task with SQLite on EFS, behind CloudFront, with a Cognito login wall at the edge, stopped outside office hours. It costs about $4 a month. The `minimal` file above, with Aurora Serverless, costs about $72, and the multi-main shape about $2,056. These are estimates from the AWS Price List API, not invoices.

```mermaid
flowchart TD
    nano["nano: one Fargate Spot task, SQLite on EFS (about $4)"]
    minimal["minimal: one task, Aurora Serverless (about $72)"]
    queue["queue-workers: main and Spot workers, ElastiCache (about $187)"]
    split["split-webhooks: webhook processors, WAF, login at the edge"]
    ha["enterprise-ha: multi-main, Aurora Multi-AZ (about $2,056)"]
    k8s["eks: the official Helm chart on EKS"]
    nano --> minimal --> queue --> split --> ha
    queue --> k8s
```

## What only a real deployment showed

Every shape synthesized and passed its tests long before its first deployment. Then the account had its say. Here are five lessons, each with what happened and what the tool does about it now.

### The task runner is a second image with its own address

Since n8n 2.0, the Code node runs in a separate task runner. In production, every n8n container that executes workflows gets a sidecar from the `n8nio/runners` image, pinned to the same version as n8n. The first deployment of `minimal` could not pull the sidecar from `docker.n8n.io`, because that registry, which serves the n8n image, does not serve the runners image. It is on Docker Hub. In other terms, the two images that must share a version do not share a registry. The tool now pins both from the same `n8n.version`, and warns when that version is a moving tag such as `stable`.

### n8n needs more memory than the smallest Fargate task

The first `nano` shape used 0.25 vCPU and 0.5 GiB, the smallest Fargate task. n8n and its runner were killed with exit code 137, which means Out-Of-Memory, and restarted in a loop. The default is now 0.5 vCPU and 1 GiB, which adds about $0.70 a month to `nano`, and a warning fires for any n8n process under 1 GiB. Of course, the cheapest task is the one that stays up.

### Aurora Serverless never pauses while n8n runs

Aurora Serverless v2 can scale down to 0 capacity units and pause, which looks perfect for a quiet n8n. I measured it, and the database never paused. The reason is in n8n's source: it keeps a connection open and pings the database every 2 seconds. Therefore, scale-to-zero saves money only when the n8n services themselves are stopped, for example outside office hours. The tool says so in `plan`:

```text
· info    F3   database.min_acu: Aurora never pauses while n8n runs: n8n keeps a connection open and pings the database every 2 seconds
                    → min_acu: 0 saves money only when finops.schedule stops the services
```

### ElastiCache Serverless wants the plain Redis client

Queue mode needs Redis, and ElastiCache Serverless is the frugal choice. n8n offers a cluster client for Redis clusters, which looked like the right one. Over TLS, with ElastiCache Serverless, workers exited with "Failed to refresh slots cache". The plain client works. The tool now configures it, and the queue shapes were smoke-tested with workers scaling from 0 to 3 and back on the depth of the queue.

### Lambda@Edge logs where your users are

The login wall at the edge is a Lambda@Edge function that checks a Cognito session on every editor request. Its logs and metrics are not in eu-west-3, the region of the deployment. Lambda@Edge reports in the region of the edge cache that served the request, and for a user in Paris, the test showed eu-central-1 and eu-west-2. The dashboard now graphs the function in the edge regions of the deployment's continent. Note that a CloudWatch alarm cannot read a metric from another region, so there is no alarm on these errors, and the dashboard says so.

## Leaving nothing behind

A test deployment is useful only if it costs nothing afterwards. The first rounds of `destroy` did not meet that bar. A smoke test needed about five manual AWS calls to get back to a clean account:

- `destroy` stopped on the deletion protection of Aurora, with no hint
- the encryption key secret and the final snapshot are retained on purpose, and had no command to delete them
- the DNS record that validated the certificate stayed in the hosted zone
- a log group came back after `destroy`, because a custom resource wrote to it on its Delete event

In addition, a stray secret or DNS record blocked the next deployment of the same name. Now `destroy` stops with a hint on a protected database, and `cleanup` deletes the log groups in every region involved, the validation record and the Lambda@Edge function. `cleanup --purge` also deletes the retained secret and snapshots, after listing them, because it makes backups unreadable. The last smoke test of a production shape ended with no log group, secret, snapshot or DNS record left in the account.

## From lessons to rules

None of these lessons would help the next person if they stayed in my notes. Each one became a rule with a stable code, run by `validate`, `plan` and `deploy --dry-run` before any AWS call. Some rules carry n8n's license terms as well. For example, multi-main needs the Enterprise edition, so a community file that asks for it fails early:

```shell
$ n8n-on-aws validate -f minimal.yaml --set topology.mode=multi-main
minimal.yaml: invalid (1 errors, 1 warnings)
  ✗ error   L7   topology.mode: multi-main setup needs the enterprise edition (configured: community)
```

At the end of the day, this is the boring part of the work, and the part that matters. A template encodes one architecture. A rule encodes a fact about n8n that holds for every architecture.

## What to take away

If you plan to run n8n in your own AWS account, then expect the AWS side to be the easy part, and budget your time for n8n's constraints: the runner sidecar, memory, database connections, the Redis client, and where logs go. Deploy for real, measure, and destroy, early and often.

If you want to try the shapes described here, the tool is open source:

```shell
$ uvx n8n-on-aws init                      # questions, then a commented n8n.yaml
$ uvx n8n-on-aws plan -f n8n.yaml --cost
$ uvx n8n-on-aws deploy -f n8n.yaml
$ uvx n8n-on-aws destroy -f n8n.yaml
$ uvx n8n-on-aws cleanup -f n8n.yaml
```

Start with `nano`, and do not forget the last two commands. This will save money.

## Further reading

- [n8n-on-aws documentation](https://bernard357.github.io/n8n-on-aws/), with the shapes, their costs and their smoke-test status
- [n8n-on-aws on GitHub](https://github.com/bernard357/n8n-on-aws) and [on PyPI](https://pypi.org/project/n8n-on-aws/)
- [n8n documentation on queue mode](https://docs.n8n.io/deploy/host-n8n/configure-n8n/scaling/enable-queue-mode) and [task runners](https://docs.n8n.io/deploy/host-n8n/configure-n8n/set-up-task-runners)
- n8n-on-aws is a personal project. Every deployment described here ran on my own AWS account, in eu-west-3, between November 18 and November 30, 2026.
