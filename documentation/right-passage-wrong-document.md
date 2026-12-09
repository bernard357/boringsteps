---
state: production
title: "Right passage, wrong document? Tagged Retrieval puts the document back"
date: 2026-12-09
tags: [agentic, duckdb, semantic-search, tagged-retrieval, rag, frugal, reproducible]
excerpt: "A knowledge manager finds that the agent answers with the right passage from the wrong document. Seven chapters later, the chunks carry tags that name their document, and the gain is measured on four corpora. A field report on Tagged Retrieval, with every number reproducible."
eyebrow: Better search
image: /social/right-passage-wrong-document.png
image_alt: A robot hangs a new tag on a clothesline of tagged pages, while a duck checks one of them with a magnifying glass
---

# Right passage, wrong document? Tagged Retrieval puts the document back

![Chunks hang on a clothesline, each with a tag that names its document: Cedar, Birch, 2024, Acme. A robot brings a contextual tag written for a section, and a duck finds the right chunk by its tag.](./media/tagged-retrieval/tags-on-chunks.png)

This story is ours. We lived it over several weeks, while we improved the search of [duckdb-vectors](https://github.com/bernard357/duckdb-vectors). This is the frugal search library that we [introduced earlier](/duckdb-vectors). We tell the story through the eyes of a knowledge manager, because this is the person who faces the problem first, and who has to fix it. The Cedar and Birch pages are an example to open the story. The corpus and the measurements are real.

We call the pattern Tagged Retrieval. Each chapter is one idea, its implementation, the progress it brought, and the obstacle that came next. The commands are those of `duckdb-vectors`, but the pattern is not specific to it. You can apply Tagged Retrieval with any search stack.

In a nutshell:

- To be searched, a page is cut into small pieces. Each piece then loses the facts that say which page it comes from, such as the name of the product.
- Tagged Retrieval writes a few of these facts back in front of each piece, as short tags: the title, the headings, and some metadata of the page.
- On questions that need the page to be answered, this removes 24% to 29% of the search failures.
- Every number on the public corpora comes with a command and an expected output.

## The complaint

Our knowledge manager runs an engineering knowledge base. It holds 252 Markdown pages of runbooks, workbooks and templates. Coding agents use it from the IDE, the editor where developers write their code. The agents query the knowledge base over the Model Context Protocol (MCP), a standard way for an agent to call an external tool such as a search engine.

One morning, a colleague complains. The agent was asked for the rollback procedure of Cedar, and it answered with the rollback procedure of Birch.

To understand the complaint, you have to know how such an agent answers. The pattern is called retrieval-augmented generation (RAG), and it has two steps. First, the agent searches the knowledge base and retrieves a few passages. Second, a large language model (LLM) reads these passages and writes the answer. In other terms, the model is only as good as the passages that it receives. If the search brings the wrong passage, then the answer is wrong, however clever the model is.

Our knowledge manager reproduces the search, and he looks at the passages that came back. They are not bad. The rollback section of the Birch page is relevant and well written. It is also nearly identical to the rollback section of the Cedar page. In other terms, the search found the right passage, but from the wrong document.

## Why the search confuses look-alike pages

A search does not compare the question with whole pages. Pages are cut into chunks of a few hundred words, for two reasons. A model can only read a limited amount of text at once. In addition, a short and precise passage is a better answer than a long page. Our 252 pages give 5,293 chunks.

Each chunk is then turned into a vector by an embedding model. A vector is a list of a few hundred numbers that captures the meaning of a text. Texts with similar meanings get vectors that are close to each other. When a question comes, it is turned into a vector as well. The search then returns the chunks whose vectors are the closest to the vector of the question. This is semantic search: it matches meanings, even when the words differ.

Here is the catch. The Cedar page says "Cedar" in its title. Its rollback section says "Roll back the release, then check the canary." Once this section is a chunk of its own, it does not say Cedar anymore. The one fact that tells the two chunks apart, the name of the product, is in neither of them. For the embedding model, the two chunks mean the same thing.

He then looks for other look-alike passages from different pages, and he finds many of them. The closeness of two vectors is measured with cosine similarity, a score where 1 means the same meaning. The median score of these pairs is 0.81, so they are very close indeed. In addition, the problem grows with the knowledge base. Ten runbooks are fine. Two hundred runbooks for forty products produce many look-alike chunks.

## How progress is measured

Before the chapters, a few words on the score that we use everywhere. An agent typically receives the 20 best chunks of a search, the top 20. For each test question, we check whether a right passage is among these 20. Pass@20 is the share of questions where this is the case, on a scale from 0 to 1.

For example, a Pass@20 of 0.75 means that 3 questions out of 4 get a right passage. The fourth question fails, since the agent never sees the passage that answers it. Unless stated otherwise, a gain in this story is an absolute change of Pass@20. A move from 0.632 to 0.720 is a gain of +0.088.

We also count failures avoided. In the previous example, failures go from 37% of the questions to 28%. In other terms, about one failure in four is avoided. Note that we measure the search, not the quality of the answer that a model writes from it.

Measures can fool their author, so the protocol was fixed before any tag was written. It is described in [How the numbers were produced](#how-the-numbers-were-produced), at the end of the page.

## Chapter one - where a bigger model does not help

The first idea is the obvious one: use a better embedding model. The default model of `duckdb-vectors` is potion, a small static model. A static model keeps one fixed vector per word, and averages the vectors of the words of a chunk. This is fast and cheap, but it ignores the order of words. Its vectors have 256 numbers, or dimensions.

Our knowledge manager tries bge-small instead. This is a transformer model, which reads each word in the context of the words around it. Its vectors have 384 dimensions, and it still runs on the CPU of a laptop.

There is progress. On questions that need the page to be answered, Pass@20 goes from 0.632 with potion to 0.746 with bge-small. However, one question in four still fails with the better model, and the Cedar complaint is still there.

A bigger model is better at reading a chunk. But the name of the product is not in the chunk, and no model can read what is not written. Hence the need to put the name back.

## Chapter two - where existing metadata becomes tags, and the keyword index carries half the gain

The second idea comes from the pages themselves. Most of them start with a front matter. This is a small block of YAML at the top of a Markdown page, with structured data about the page, such as its product, its owner or its kind. What if the indexer read some of these values, and put them in front of each chunk before it is embedded?

This is the core pattern of what we call Tagged Retrieval. With `duckdb-vectors`, you declare each tag with a label and a JSONPath expression. JSONPath is a short notation that points to a value inside structured data. For example, `$.product.name` points to the field `name` under `product` in the metadata of the page:

```shell
$ duckdb-vectors index ./pages --recursive \
    --tag-field "product: $.product.name" \
    --tag-bm25
```

A chunk of the Cedar page is then embedded as the following text:

```text
product: Cedar

Roll back the release, then check the canary.
```

Note that the tag only changes how a chunk is found. The index stores the raw chunk, and this is what the agent reads. In addition, a tag behaves like a soft filter. It pushes chunks of the right document up the ranking, but it never removes candidates. If the question does not name a product, then nothing breaks.

Vector search is not the only search in town. Next to it, `duckdb-vectors` runs a keyword index, called BM25. This is the classic search by words, which scores a chunk by the words that it shares with the question. Running both and merging their results is called hybrid search. With the option `--tag-bm25`, the tags also enter the keyword index. As a result, a question on "Cedar rollback" matches the chunk, although the chunk itself never says "Cedar".

In our runs, the keyword index carried a large share of the gain. With potion on the contextual questions, tags in the embedding alone gain +0.048. With tags in both indexes, the gain is +0.088. Do not skip the keyword index.

Here is the whole pattern, from the metadata of the page to the two indexes:

![The page metadata becomes tag lines, put in front of the chunk. This text feeds the vector index and the keyword index, while the raw chunk is stored and returned.](./media/tagged-retrieval/tags-in-front-of-chunks.excalidraw.png)

*Tags are projected from page metadata into both indexes; the raw chunk is stored and returned.*

In any other stack, the pattern is the same. Build the text to embed from a few tag lines and the chunk. Store the raw chunk. Index the tags for keywords too. The tags are plain text, not a weight. The boost comes from the presence of the words in both indexes, and there is no parameter to tune.

```python
def text_to_embed(tags, chunk):
    lines = [f"{label}: {value}" for label, value in tags.items()]
    return "\n".join(lines) + "\n\n" + chunk.text

index.add(
    text=text_to_embed(tags, chunk),  # what search sees
    payload=chunk.text,               # what the agent reads
)
```

The exact call depends on the store; the separation does not.

Then comes the first obstacle. The engineering pages carry little front matter, often a single `topic` key, so there is not much to project. In addition, not every value is worth projecting. Some tags have a single value for the whole folder. Others are carried by a few pages only. Such tags add text to every chunk and separate nothing. The tags report of `duckdb-vectors` calls them decorative. If you give it a list of reference questions, then it also says how often the questions mention the values of each tag:

```shell
$ duckdb-vectors tags --tag-field "product: $.product.name" \
    --tag-field "kind: $.kind" --queries queries.txt
```

Which tags are worth projecting? The evidence has to be checkable by others. For this reason, we chose three public corpora, where scripts can set the page tags from the data of each document:

| Corpus | Tags projected from existing metadata | Absolute gain in Pass@20 (0 to 1), hybrid search |
| --- | --- | --- |
| SEC filings, [FinanceBench](https://arxiv.org/abs/2311.11944) | Company, document type, period, sector | +0.127 with bge-small, nothing with potion |
| Contracts and policies, [LegalBench-RAG](https://arxiv.org/abs/2408.10343) | Collection, document name | +0.055 with potion, +0.141 with bge-small |
| The code set of Anthropic's Contextual Retrieval | Repository, directory, file extension | Nothing |

The lesson is simple. People ask about a company and a period, and about a contract by its name. Nobody asks about code by its file extension.

Back on the engineering pages, one thing had been overlooked. They carry little front matter, but every page has a title. In addition, every section sits under a chain of headings, such as "Cedar deployment runbook > Rollback". This metadata exists in any knowledge base, and it costs nothing. `duckdb-vectors` exposes it to every chunk as reserved keys, so it can be projected like any other tag:

```shell
$ duckdb-vectors index ./pages --recursive \
    --tag-field "title: $.document.title" \
    --tag-field "where: $.section.headings" \
    --tag-bm25
```

Does it help? The decision rule was written before measuring, in a public [project issue](https://github.com/bernard357/duckdb-vectors/issues/75). Such tags would become a default of `duckdb-vectors` under two conditions. First, their gain has to count on at least three of the four corpora, with at least two models, and with no loss anywhere. Second, potion has to embed them in less than 20% more time.

On the engineering pages, the headings alone gain +0.055 with potion and +0.056 with bge-small, on questions that need the page. On contracts, the title and the headings together gain +0.096 with potion and +0.150 with bge-small. For these tags, every measured gain is positive, and no margin of error points to a loss.

Still, the rule is not met. The code set has 162 test questions, and FinanceBench has 110. With so few questions, the margin of error is wide, and most gains could be luck. Therefore, the default stays empty. The headings come closest, with a gain that counts on three corpora with bge-small, and on two with potion. Titles and headings are the first tags to try when a knowledge base has no other. With potion, they make the embedding 4% to 12% slower.

Nobody wants to type these flags at every run. So the tags are declared once, in a manifest named `.duckdb-vectors.yaml` at the root of the knowledge base. This file is committed with the pages:

```yaml
version: 1
pages: .
database: vectors.duckdb
tags:
  fields:
    - "title: $.document.title"
    - "where: $.section.headings"
  bm25: true
```

From then on, `duckdb-vectors index` needs no flag, and `duckdb-vectors config` says where each value comes from. A flag or an environment variable still wins over the manifest, so a container or a pipeline can override it.

## Chapter three - where the benchmark, not the tags, was the problem

Before deploying tags, their effect had to be measured. This needs a benchmark: a set of test questions, each with the passages that answer it. A language model wrote 500 questions from passages of the knowledge base. Then the search was scored with and without tags. The result was disappointing, with no measurable effect.

Is the idea wrong? No, the benchmark is. Each question was written by looking at one passage only. By construction, its words are in the passage, and the passage answers it alone. Nothing was lost when this passage was cut from its page, so no tag can help such a question. A benchmark built only this way concludes that tags are useless, whatever their quality.

Hence the need for questions that only the page can answer. Two kinds of questions were built, before any new tag, so that nothing could be tuned to the tags:

- __Local questions__ are written from one passage, and are answered by it alone. They are the control group. There are 362 of them.
- __Contextual questions__ start from two look-alike passages of different pages. A model reads the page of one of them, and writes a question that only this one answers, as a user would ask it. There are 255 of them. The Cedar complaint is a contextual question.

Then, which passages are right for each question? Nobody can read 5,293 chunks for each of 617 questions. So we used pooling. Several search systems each return their top 20, and only these candidates are graded. A language model acts as a judge, and grades each pair of a question and a passage, without seeing any tag. The passages that pass are called golden.

Can a model be trusted to grade? Our knowledge manager checks it by hand. He grades 176 passages himself, over 60 questions, without seeing the grades of the model. His grades agree with the model at a Cohen's kappa of 0.736. This statistic measures agreement beyond what chance would give, where 1 is perfect and 0 is pure chance. The usual bar is 0.6, so the judge can be trusted. In addition, he rates all 60 questions as realistic.

There is one more trap. If you tune your tags on the same questions that you use to score them, then you will fool yourself. So the questions are split once, by page, into a development set and a test set. All choices are made on the development set, and the test set is scored only once, like an exam. Finally, the decision rule is written down before scoring any test set, in a public [project issue](https://github.com/bernard357/duckdb-vectors/issues/65).

At the time, each of these steps was a script of the repository. They are now commands of the package, one per step, so you can run the same protocol on your own pages:

```shell
$ duckdb-vectors generate-questions --local 200 --contextual 150
$ duckdb-vectors split-questions
$ duckdb-vectors pool-passages
$ duckdb-vectors judge-passages
$ duckdb-vectors audit-judge --size 60
$ duckdb-vectors score-audit
$ duckdb-vectors evaluate-retrieval --split dev \
    --tags 'headings=where: $.section.headings'
```

If you have a search log, then start with `duckdb-vectors import-questions` instead. Real questions say what your users want, and generated ones only fill the gap.

## Chapter four - where a precise classifier changes nothing

The pages have no product or customer to project. So the next idea is to ask a language model to derive page tags, in other terms to classify each page.

A script shows the model a sample of pages and the development questions, and asks it to propose fields. Then it tags every page twice, the second time with the fields in reverse order. Where the two passes disagree, the field is dropped. Two fields survive every check, `language_or_runtime` and `framework_or_tool`. On 30 sampled values, 27 and 23 were right.

The measure is clear, and it is not good news. The two fields change Pass@20 by -0.023 to +0.002. They add nothing on top of other tags either, although most of their values were right. This is consistent with what Anthropic reported: generic summaries of documents gave very limited gains.

As a consequence, we removed page-level classification from `duckdb-vectors` in release v261130, with its prompts and its tests. Code that brings no measurable gain is only something more to maintain.

## Chapter five - where section tags match Contextual Retrieval without a model call

The next idea comes from [Contextual Retrieval](https://www.anthropic.com/news/contextual-retrieval), published by Anthropic in 2024. For each chunk, a model reads the whole document. Then it writes one or two sentences that situate the chunk in the document. This context is put in front of the chunk, before it is embedded and before it enters the keyword index. Anthropic reported 35% fewer failures in the top 20 with the embedding alone, and 49% with both indexes. These figures are averages over four datasets.

Our knowledge manager likes the idea, but not where the model call sits. In the original setup, the model is called for each chunk, inside the indexing pipeline. In other terms, every indexing pays for thousands of model calls. The pages had just been indexed many times: with several embedding models, with and without the keyword index, and with several sets of tags. With contexts written inside the pipeline, each of these runs calls the model again. In addition, the contexts stay a by-product of the pipeline, and nobody can review them.

The following diagram shows where the model call sits in each case:

![Contextual Retrieval calls a model for each chunk at every indexing. Section tags call a model for each section once per page edit, are kept in git, and indexing needs no model call.](./media/tagged-retrieval/model-call-placement.excalidraw.png)

*A model call per chunk at indexing time, against a model call per section once per page edit.*

So we take the prompt of Anthropic word for word, and we only change its timing. The Markdown chunker cuts a page along its headings, so each chunk stays inside one section. The model is called once for each section, ahead of indexing. Its answer is stored next to the page, as a section tag:

```yaml
sections:
  headoperatorcoordinatortest-java/headoperatorcoordinatortest-java-part-1:
    retrieval:
      context: This chunk contains the package declaration, imports, and class
        definition for HeadOperatorCoordinatorTest, a JUnit test class that tests
        the HeadOperatorCoordinator component in Apache Flink's iteration framework.
```

This example comes from the code set that Anthropic published with their post. For each chunk, the indexer merges the page metadata with the entry of its section. As a result, a single declaration, `--tag-field "context: $.retrieval.context"`, projects the context of each section. It sits next to page tags, such as the product.

With `duckdb-vectors`, one command writes the section tags. A dry run lets you read them first:

```shell
$ duckdb-vectors annotate --dry-run
$ duckdb-vectors annotate
```

The model is set once, in the `annotation` section of the manifest. Our runs used Claude Haiku 4.5 on Amazon Bedrock, the AI service of AWS. The same command now also calls the Anthropic API, OpenAI, or any server that speaks the OpenAI protocol. This includes a model that runs on your own machine. Switching the provider is a change of one line:

```yaml
annotation:
  model: bedrock:eu.anthropic.claude-haiku-4-5-20251001-v1:0
  write_to: sidematter
```

Does moving the context out of the pipeline lose anything? This was checked directly, on the same pages and with the same models. We compared section tags read from the files with the same contexts added by code at indexing time. Both give the same results, within the margin of error. The only exception is bge-small in hybrid search, which is slightly better with section tags.

One obstacle shows up before any measure. A section tag is about 50 words long. However, an embedding model reads a limited number of tokens, the pieces of words that models work with. This limit is called the window, and it is 512 tokens for both potion and bge-small, a few hundred words. Past the window, the end of a chunk is simply cut from the embedding.

With the tag in front, 309 of the 5,293 chunks exceed the window of potion, and 253 exceed the window of bge-small. Without the tag, the counts are 121 and 93. Note that the keyword index still reads these chunks in full. We watch these chunks, and the tags report counts them again after every change of tags.

The next check is against the bar of Anthropic, on their own code set. We used the same 248 questions, and a baseline equal to the published one:

| Failures avoided in the top 20 | Anthropic's report | potion-256 | bge-small-384 |
| --- | --- | --- | --- |
| In the embedding, vector search | 35% | 33% | 62% |
| In both indexes, hybrid search | 49% | 33% | 56% |

Take this comparison with care. Anthropic's figures are averages over four datasets, with large embedding models and Claude 3 Haiku. Ours come from the code set only, with two small models on a laptop, and Claude Haiku 4.5. The results match in size, not in detail.

And on the engineering pages, at last, the complaint gets an answer. On the contextual questions, section tags gain +0.088 with potion and +0.074 with bge-small. In other terms, they avoid 24% to 29% of failures. Local questions gain less in every case, which is what a control group should show.

On the two public corpora, the gains with section tags reach +0.121 on contracts and +0.124 on SEC filings, with bge-small. We ran six tests: the two models on each of the engineering pages, LegalBench-RAG and FinanceBench. The code set is the bar above, not one of the six. Four of the six tests count as a gain.

The two that do not count are potion on the two public corpora. We have two candidate explanations. First, a static model averages its word vectors, so a 50-word tag moves its embedding less than it moves the embedding of a transformer. Second, with the tag in front, 25% of the contract chunks and 38% of the SEC chunks exceed the window of potion, against 4% and 9% without it. These are hypotheses, and these runs test neither of them.

In addition, the layers add up. On the contracts, document names and section tags together give the best result of all: +0.104 with potion and +0.183 with bge-small.

There were obstacles on the way. The first large run stopped on the daily token quota of the account, the maximum volume of text that a model accepts per day. So the large corpora moved to Amazon Bedrock batch jobs. These jobs are processed later, in bulk, with their own quotas, and they cost half as much. At the time, this took a separate script to submit the jobs and to fetch their results. Now, with a `batch` section in the manifest, `annotate` submits the jobs itself, and exits with status 3 while they run. Running the same command again, by hand or from a scheduler, is the whole procedure.

Some SEC filings are hundreds of pages long. For them, the model received a window of 12,000 characters around each section, instead of the whole filing. For the 252 engineering pages, the section tags cost a few dollars.

## Chapter six - where sidecar files keep the pages clean

The section tags work, and a new complaint arrives, this time from authors. They open their page and find more text written by a model than by people. On the SEC filings, 11,948 section tags add about 700,000 words of YAML to 84 pages. In git, the view of the changes made to a page, the diff, becomes noisy. Merge conflicts appear when a page and its tags change in the same week.

The idea is to put the tags next to the page, in a file of their own. We named it sidematter. This is a YAML file named after the page, with `.sidematter.yaml` added, such as `cedar-runbook.md.sidematter.yaml`. The indexer reads it together with the front matter, and merges both into the metadata of the page. Tags written by scripts and models go to the sidematter file, and the page stays as people wrote it.

For each chunk, the metadata is built in two merges, and the tags are projected from the result:

![Front matter and sidematter merge into the page metadata, where the front matter wins. The entry of the section is merged next, where the section wins, and tags are projected with JSONPath.](./media/tagged-retrieval/metadata-merge.excalidraw.png)

*Front matter wins over sidematter, the section entry wins over the page, and JSONPath projects the tags.*

What if a key is in both files? Then the front matter wins, and a warning names the page and the key. In other terms, what people write is never overridden by what a model produced. For existing pages, one command moves the generated keys out of the front matter, once:

```shell
$ duckdb-vectors move-tags-to-sidematter --dry-run
$ duckdb-vectors move-tags-to-sidematter
```

To change your mind, `duckdb-vectors move-tags-to-frontmatter` moves the keys back.

On the engineering knowledge base, the migration created 252 sidematter files. The chunks built from them are identical to the chunks built from the tagged front matter, metadata included.

There was an unexpected bonus. A PDF file has no front matter, so it could not carry tags before. Now it can have a sidematter file as well. This file holds tags for the whole document, and a context for each page of the PDF, written by the same command.

The obstacle is a small one: a page that moves has to take its sidematter file with it. Use `git mv` on both files. In addition, the indexer warns about any sidematter file whose page is missing.

## Chapter seven - where freshness is checked automatically

A few weeks later, a colleague edits the rollback section of the Cedar page, and nobody writes its tags again. The section tag now describes the old text. This cannot happen with Contextual Retrieval at indexing time, since the context is written again at every indexing. A stale tag is the price of writing tags once.

The model answers were cached in a work folder, but this folder is not committed. Therefore, a pipeline cannot tell which pages changed since their tags were written. Hence the need for a fingerprint stored with the tags. When `annotate` writes the tags of a page, it also writes a `crc`. This is a short checksum computed from the body of the page, which changes as soon as the text changes.

On the next run, a page whose `crc` still matches is skipped, so an edit costs one page. The same fingerprint serves continuous integration (CI), the checks that run automatically on every proposed change. The following command lists the pages edited after their tags were written. It needs no model call and no credentials, and it exits with an error if there are any stale pages:

```shell
$ duckdb-vectors annotate --check
```

In a pull request, the loop looks like this:

![A pull request runs annotate --check. If every crc matches, then the change is ready to merge. Else, annotate runs on the edited pages, the new tags are reviewed with the text, and the check runs again.](./media/tagged-retrieval/freshness-loop.excalidraw.png)

*A pull request checks the fingerprints before merging; stale tags go back through annotate and review.*

Run the check on every pull request that touches pages. Since it is a command of the package, a pipeline needs only `pip install duckdb-vectors`, and no clone of our repository.

In addition, `duckdb-vectors status` lists the pages whose tags are missing or stale, next to the state of the index. It also tells what to run next. Writing the tags again stays a deliberate step. Someone runs `annotate` and commits the new tags, so they are reviewed with the change of text. Note that the `crc` covers the whole body of the page, so a typo fix marks the whole page as stale.

## Epilogue - what the chapters taught

The colleague who complained gets the rollback procedure of Cedar now. Looking back at the chapters, our knowledge manager keeps the following order, from the cheapest layer to the most expensive one:

1. Look at the passages that come back, and check whether they come from the wrong document.
2. Project the title, the headings, and the metadata that people name in their questions. Put them in both the embedding and the keyword index. It costs nothing.
3. Build a few dozen questions that need the page, and measure each tag before keeping it.
4. Where metadata is thin, write a context for each section, once, with the prompt of Anthropic. Store it in a sidematter file.
5. Check in continuous integration that the tags still match the pages.

The order matters more than any single step. Here is what the chapters taught, in six lessons:

- __No model can embed what is not in the text.__ A bigger embedding model reads a chunk better. But it cannot recover the name of a document that the chunk does not contain.
- __A tag is a soft filter.__ It pushes chunks of the right document up the ranking, and it never removes candidates. With potion on the contextual questions, the embedding alone gains +0.048, and +0.088 with the keyword index. So put the tags in both.
- __Project what people name in their questions, and start with titles and headings.__ A company, a product or a contract is worth projecting. Every knowledge base has titles and headings, and they are free tags. On the engineering pages, they gain +0.055 to +0.071, for 4% to 12% more embedding time with potion. Start there when pages carry no other metadata.
- __A benchmark can only see what its questions ask.__ Questions written from one passage cannot show the effect of tags. The 362 local questions showed none, while the 255 contextual ones did. Use real queries first, for example from a search log.
- __The model call can leave the indexing path.__ Section tags are written once per page edit, and they keep the gain of Contextual Retrieval. After that, every indexing needs no model, whatever the embedding model or the chunk size. On the other hand, a tag can be precise and consistent, and still useless. We do not recommend page tags derived by a model.
- __Machine text belongs next to the pages, and what is written once can go stale.__ A sidematter file keeps the pages as people wrote them, and what people write always wins. A fingerprint stored with the tags makes the freshness check free, so `annotate --check` can run on every pull request.

This knowledge manager is me, on the pages my team runs. The measurements are mine.

There are also limits to these results:

- The engineering pages are private, and their questions were generated by a model. A person audited 60 of these questions, and 176 golden passages over the same 60 questions.
- FinanceBench has 110 test questions only, so its margin of error is wide.
- We report two small embedding models, one prompt and one model for section tags.
- We did not test the reranking step of Anthropic, which brought their reduction of failures to 67%.
- A section tag is shared by all chunks of its section. We did not measure the difference with a context written for each chunk.
- A third embedding model of the runs reads only 128 tokens of a chunk, and missed the end of most chunks. Its results are left out.
- An embedding model cuts every chunk past its window. The tags in front are always read, but the end of a long chunk is not.
- A 50-word tag made bge-small 31% slower to embed, from 69 to 91 ms per chunk.
- The thresholds of the tags report are provisional.

Should you delegate the context to a model at indexing time? This remains the simplest option when you index a pile of documents once, and never touch them again. For a knowledge base that lives in git and changes every week, we recommend writing tags once, next to the pages, under the control of the people who manage it.

## Where this fits

Tagged Retrieval is one option among several. The table places it next to the usual alternatives. A hard filter keeps only the chunks whose metadata matches the question. Reranking runs a second model, a cross-encoder, which reads the question and each candidate together to reorder them. Parent-document retrieval finds a chunk, then gives the agent the larger section or page around it.

| Approach | What it fixes | What it costs | When to choose it |
| --- | --- | --- | --- |
| Hard metadata filters | Drops chunks that do not match a field | Loses candidates when the query omits the field | The query always names the field, and the metadata is reliable |
| Reranking | Reorders the top candidates with a cross-encoder | A model call per query | Recall is good and ordering is the problem |
| Parent-document retrieval | Returns the page or section around the chunk | More tokens in the prompt | The answer needs context beyond the chunk |
| Contextual Retrieval at indexing time | Adds a model-written context to each chunk | A model call per chunk at every indexing | The corpus is indexed once and rarely changes |
| Tagged Retrieval | Puts the document's own facts in front of the chunk | A few tags written once, no model at query time | The knowledge base lives in git and changes often |

## How the numbers were produced

This section is for readers who want to check the method. The protocol was fixed before any tag was written, so nothing could be tuned to it.

- __Corpora.__ The engineering pages (252 pages, 5,293 chunks), LegalBench-RAG and FinanceBench. The code set of Anthropic is a separate bar, not one of the six tests.
- __Questions.__ 362 local questions, written from one passage. 255 contextual questions, written for one of two look-alike passages from different pages. The pages are split once, by page, into development (199 questions) and test (418 questions).
- __Golden passages.__ Several search systems each return their top 20. A model grades each pair of a question and a passage, without seeing a tag or a context. A passage graded 1 or more is golden.
- __Human audit.__ A person grades 176 passages over 60 questions, without seeing the grades of the model, and rates all 60 questions as realistic. The grades agree with the model at a Cohen's kappa of 0.736.
- __Scores.__ Pass@20 on the test split, in hybrid search, with two embedding models: potion, a static model, and bge-small, a transformer. Both read up to 512 tokens of each chunk.
- __When a gain counts.__ We resample the test questions many times, to see how much the gain varies by chance. This gives a 95% paired bootstrap interval. A gain counts when this interval excludes zero. In addition, when you run many tests, some look good by luck alone. A Holm correction raises the bar to account for the number of registered tests, and the gain has to survive it as well.
- __Decision rules.__ Written in public issues 65 and 75, before any test split was scored.

## Reproduce the story

Every number on the public corpora can be checked. The procedure [Reproduce the tagged retrieval benchmark](https://bernard357.github.io/duckdb-vectors/reproduce-tagged-retrieval-procedure) gives the commands and the expected output for each of them. Anthropic's code set and LegalBench-RAG run on a laptop at no model cost, from the section tags that we publish. FinanceBench needs section tags that you write yourself, for about $26 in batch.

The numbers come from release v261119, with section tags in the front matter. The procedure is pinned to v261127. This is the first release that writes section tags to sidematter files, and it builds the same chunks. Later releases ship the same steps as commands, as this story shows.

Chapter four is the exception. Page-level classification was removed in v261130, so its measurement is historical and cannot be run again with the current release. In addition, the engineering pages are private, so their figures cannot be checked by anyone else. The method can, on your own pages.

## Further reading

- The procedures of `duckdb-vectors`, in the order of this story: [troubleshoot retrieval](https://bernard357.github.io/duckdb-vectors/troubleshoot-retrieval-procedure), [project tags in embeddings](https://bernard357.github.io/duckdb-vectors/project-tags-in-embeddings-procedure), [evaluate retrieval](https://bernard357.github.io/duckdb-vectors/evaluate-retrieval-procedure) and [generate contextual tags](https://bernard357.github.io/duckdb-vectors/generate-contextual-tags-procedure).
- The [tags reference](https://bernard357.github.io/duckdb-vectors/tags-reference) for the concepts, and the [tagged retrieval results](https://bernard357.github.io/duckdb-vectors/tagged-retrieval-results-workbook#how-much-do-tags-improve-retrieval) for every interval and secondary result.
- The [manifest reference](https://bernard357.github.io/duckdb-vectors/manifest-reference) and the [CLI reference](https://bernard357.github.io/duckdb-vectors/cli-reference), with a table of the former scripts and the commands that replace them.
- [Contextual Retrieval](https://www.anthropic.com/news/contextual-retrieval), Anthropic, 2024.
- [LegalBench-RAG](https://arxiv.org/abs/2408.10343), Pipitone and Houir Alami, 2024, and [FinanceBench](https://arxiv.org/abs/2311.11944), Islam et al., 2023.
