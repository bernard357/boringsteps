source: Bedrock eu.anthropic.claude-opus-4-6-v1, eu-west-3, unedited first draft
generated: 2026-11-27
prompt: Write a blog post of about 1000 words for a technical audience about practical GitOps for a serverless project on AWS using AWS CodeBuild across multiple AWS accounts. Output only the post text in plain paragraphs, with short section titles and no code blocks.

# Practical GitOps for Serverless Projects on AWS Using CodeBuild Across Multiple Accounts

Managing serverless infrastructure across multiple AWS accounts can quickly become a tangled web of manual deployments, inconsistent environments, and configuration drift. GitOps offers an elegant solution: treat your Git repository as the single source of truth for both application code and infrastructure, and let automated pipelines reconcile the desired state with the actual state of your cloud environments. In this post, we walk through a practical approach to implementing GitOps for a serverless project on AWS, using AWS CodeBuild as the deployment engine across development, staging, and production accounts.

## Why GitOps for Serverless

Serverless architectures on AWS typically involve a constellation of resources: Lambda functions, API Gateway endpoints, DynamoDB tables, SQS queues, EventBridge rules, and IAM roles. Tools like AWS SAM and the Serverless Framework make it straightforward to define these resources as code, but defining infrastructure is only half the battle. You also need a reliable, repeatable, and auditable process for deploying changes across environments. GitOps fills this gap by establishing a workflow where every change flows through version control, every deployment is triggered by a commit or merge, and the state of each environment can be reconstructed from a specific Git reference. This is especially valuable in multi-account setups where the blast radius of a bad deployment needs to be contained and where compliance requirements demand a clear audit trail.

## The Multi-Account Strategy

A common and recommended AWS pattern is to separate workloads into distinct accounts: a shared tooling account for CI/CD infrastructure, and individual workload accounts for development, staging, and production. The tooling account hosts your CodeBuild projects and any shared artifacts like S3 buckets for deployment packages. Each workload account contains only the resources relevant to that environment. This separation provides strong security boundaries, simplifies IAM policies, and makes cost attribution trivial. The key mechanism that ties these accounts together is cross-account IAM role assumption. CodeBuild in the tooling account assumes a deployment role in the target workload account to create or update resources.

## Setting Up Cross-Account Roles

In each workload account, you create a deployment role with the permissions needed to manage your serverless resources. This role's trust policy allows the CodeBuild service role in the tooling account to assume it. The trust relationship should be scoped as narrowly as possible, specifying the exact ARN of the CodeBuild service role rather than a broad account-level principal. In the tooling account, the CodeBuild service role needs an IAM policy that grants sts:AssumeRole on the deployment role ARNs in each target account. This chain of trust is the backbone of the entire cross-account deployment flow. Store the target account IDs and role ARNs as parameters in AWS Systems Manager Parameter Store or as environment variables in your CodeBuild project configuration, keeping them out of your application repository.

## Structuring the Git Repository

A clean repository structure makes GitOps workflows intuitive. Keep your SAM or Serverless Framework template at the root alongside a buildspec file for CodeBuild. Use a directory for application source code and another for any shared infrastructure definitions. Branch strategy matters enormously in a GitOps model. A straightforward approach is to use a trunk-based development flow where feature branches merge into a main branch that deploys to development, a release branch or tag triggers staging, and a promotion mechanism such as a manual approval or a second tag triggers production. Each environment maps to a specific Git reference, and you should be able to point at any commit and know exactly what is deployed where.

## Configuring CodeBuild as the Deployment Engine

CodeBuild is a natural fit for serverless deployments because it is itself serverless. You do not need to manage build servers or worry about scaling. Create a CodeBuild project in the tooling account that is triggered by repository events through a CodeStar Connection or webhook integration. The buildspec file defines the build and deploy phases. During the install phase, set up the SAM CLI or Serverless Framework. During the build phase, run tests and package your application. During the post-build phase, assume the cross-account role using the AWS CLI and deploy to the target account. The target account and role are determined by environment variables that CodeBuild injects based on which trigger fired. You can create separate CodeBuild projects for each environment or use a single parameterized project. The single project approach reduces duplication but requires careful handling of environment variables and trigger conditions.

## Handling Environment-Specific Configuration

Serverless projects inevitably need environment-specific configuration: database table names, API keys, feature flags, and resource sizes. Rather than baking these into your repository, externalize them into SSM Parameter Store or AWS Secrets Manager in each workload account. Your SAM template can reference these parameters dynamically at deploy time. This keeps your Git repository environment-agnostic while still allowing each account to have its own configuration. If you need to version configuration changes alongside code changes, consider a lightweight configuration file per environment checked into the repository but keep secrets out of version control entirely.

## Observability and Rollback

A GitOps workflow is only as good as your ability to detect problems and recover from them. Instrument your deployment pipeline with notifications through Amazon SNS or Slack integrations so the team knows when a deployment starts, succeeds, or fails. Use CloudWatch Alarms and Lambda error rate metrics to detect issues shortly after deployment. For rollback, the beauty of GitOps is that reverting a deployment is as simple as reverting a commit or redeploying a previous Git tag. SAM and the Serverless Framework both support rapid rollback strategies, and Lambda's built-in versioning and alias traffic shifting let you perform canary or linear deployments that automatically roll back on alarm.

## Final Thoughts

Implementing GitOps for serverless projects across multiple AWS accounts requires upfront investment in cross-account IAM roles, a thoughtful branching strategy, and well-structured CodeBuild configurations. But the payoff is substantial: you gain reproducible deployments, a clear audit trail, strong environment isolation, and the confidence that what is in Git is what is running in production. Start small with a development and production account, automate the deployment of a single Lambda function end to end, and expand from there. Once the pattern is established, adding new services and environments becomes incremental rather than exponential.
