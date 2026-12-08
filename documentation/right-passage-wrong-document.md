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

This story is ours. We lived the work over several weeks, while we improved the search of [duckdb-vectors](https://github.com/bernard357/duckdb-vectors), the frugal search library that we [introduced earlier](/duckdb-vectors), for retrieval-augmented generation (RAG). We tell it through the eyes of a knowledge manager, because this is the person who faces the problem first, and who has to fix it. The Cedar and Birch pages are the example that opens the story; the corpus and the measurements are real.

We call this pattern Tagged Retrieval, and each chapter is one idea, its implementation, the progress it brought, and the obstacle that came next. The commands are those of `duckdb-vectors`, but the patterns are not specific to it. You can apply Tagged Retrieval with any search stack.

In a nutshell:

- Chunks lose the facts that identify their document.
- To improve retrieval, project a few metadata values, plus the title and headings, into the text that both indexes see.
- On contextual questions this avoids 24% to 29% of top-20 failures.
- Every number here has a command and an expected output.

Our knowledge manager runs an engineering knowledge base: 252 Markdown pages of runbooks, workbooks and templates, cut into 5,293 chunks, and served to coding agents in the IDE over the Model Context Protocol (MCP). One morning, a colleague complains. The agent was asked for the rollback procedure of Cedar, and it answered with the rollback procedure of Birch.

He reproduces the search, and he looks at the passages that came back. They are not bad. The rollback section of the Birch page is relevant, well written, and nearly identical to that of the Cedar page. In other words, the search found the right passage, from the wrong document.

Why does this happen? A search does not compare the query with whole pages. Pages are cut into chunks of a few hundred words, each chunk is turned into a vector by an embedding model, and the search returns the chunks whose vectors are closest to the vector of the query.

The Cedar page says "Cedar" in its title. Its rollback section says "Roll back the release, then check the canary." Once this section is a chunk of its own, it does not say Cedar anymore. The one fact that tells the two chunks apart, the name of the product, is in neither of them.

He then looks for other look-alike passages, from different pages, and he finds many of them. The median cosine similarity of these pairs is 0.81. In addition, the problem grows with the knowledge base. Ten runbooks are fine. Two hundred runbooks for forty products produce many look-alike chunks.

## How the numbers were produced

The protocol was fixed before any tag was written, so nothing could be tuned to it:

- __Corpora.__ The engineering pages (252 pages, 5,293 chunks), LegalBench-RAG and FinanceBench. The Anthropic code set is a separate bar, not one of the six tests below.
- __Questions.__ 362 local questions, written from one passage, and 255 contextual questions, written for one of two look-alike passages from different pages. The pages are split once, by page, into development (199 questions) and test (418).
- __Golden passages.__ Several search systems each return their top 20; a model grades each pair without seeing a tag or a context. A passage graded 1 or more is golden.
- __Human audit.__ A person grades 176 passages, over 60 questions, blind, and rates all 60 questions realistic. The grades agree with the model at a Cohen's kappa of 0.736.
- __Scores.__ Pass@20 on the test split, in hybrid search, with two embedding models: potion, a static model, and bge-small, a transformer. Both read up to 512 tokens of each chunk. A gain counts when the 95% paired bootstrap interval excludes zero and a Holm correction over the registered tests leaves it standing.
- __Decision rules.__ Written in public issues 65 and 75 before any test split was scored.

## Chapter one - where a bigger model does not help

The first idea is the obvious one. The default model of `duckdb-vectors` is potion, a small static model of 256 dimensions. He tries bge-small, a transformer model of 384 dimensions, which still runs on a laptop CPU.

There is progress. On questions that need the page to be answered, the share of right passages in the top 20, the Pass@20 score, goes from 0.632 with potion to 0.746 with bge-small. However, one question in four still fails with the better model, and the Cedar complaint is still there.

Unless stated otherwise, a gain in this story is an absolute change in Pass@20, on a 0 to 1 scale. We measure retrieval, not the quality of the answer that a model writes from it.

A bigger model is better at reading a chunk, but the name of the product is not in the chunk. Hence the need to put it back.

## Chapter two - where existing metadata becomes tags, and the keyword index carries half the gain

The second idea comes from the pages themselves. Most of them start with a front matter, a block of YAML with structured data about the page. What if the indexer read some of these values, and put them in front of each chunk before it is embedded?

This is the core pattern of what we call Tagged Retrieval. With `duckdb-vectors`, you declare each tag with a label and a JSONPath expression into the metadata of the page:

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

The text that the index stores, and that the agent reads, stays the raw chunk. Only what a chunk is found by changes. A tag behaves like a soft filter: it pushes chunks of the right document up the ranking, but it never removes candidates. If the query does not name a product, then nothing breaks.

With the option `--tag-bm25`, the tags also enter the keyword index that runs next to the vector search, so a query on "Cedar rollback" matches the chunk, although the chunk never says "Cedar". In our runs, the keyword index carried a large share of the gain: with potion on the contextual questions, the context in the embedding alone gains +0.048, and +0.088 with both indexes. Do not skip it.

Here is the whole pattern, from the metadata of the page to the two indexes:

![The page metadata becomes tag lines, put in front of the chunk. This text feeds the vector index and the keyword index, while the raw chunk is stored and returned.](./media/tagged-retrieval/tags-in-front-of-chunks.excalidraw.png)

*Tags are projected from page metadata into both indexes; the raw chunk is stored and returned.*

In any other stack, the pattern is the same. Build the text to embed from a few tag lines and the chunk, store the raw chunk, and index the tags for keywords too. The tags are text, not a weight: the boost comes from term presence in both indexes, and there is no parameter to tune.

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

Then comes the first obstacle. The engineering pages carry little front matter, a single `topic` key in most of them, so there is not much to project. In addition, not every value is worth projecting. A tag with a single value for the whole folder, or carried by a few pages only, adds text to every chunk and separates nothing. The tags report of `duckdb-vectors` calls such tags decorative, and with a list of reference queries, it also says how often the queries mention the values of each tag:

```shell
$ duckdb-vectors tags --tag-field "product: $.product.name" \
    --tag-field "kind: $.kind" --queries queries.txt
```

Which tags are worth projecting? The evidence has to be checkable by others, so three public corpora were chosen, where scripts can set the page tags from the data of each document:

| Corpus | Tags projected from existing metadata | Absolute gain in Pass@20 (0 to 1), hybrid search |
| --- | --- | --- |
| SEC filings, [FinanceBench](https://arxiv.org/abs/2311.11944) | Company, document type, period, sector | +0.127 with bge-small, nothing with potion |
| Contracts and policies, [LegalBench-RAG](https://arxiv.org/abs/2408.10343) | Collection, document name | +0.055 with potion, +0.141 with bge-small |
| The code set of Anthropic's Contextual Retrieval | Repository, directory, file extension | Nothing |

People ask about a company and a period, and about a contract by its name. Nobody asks about code by its file extension.

Back on the engineering pages, one thing had been overlooked. They carry little front matter, but every page has a title, and every section sits under a chain of headings, such as "Cedar deployment runbook > Rollback". This metadata exists in any knowledge base, and it costs nothing. `duckdb-vectors` exposes it to every chunk as reserved keys, so it can be projected like any other tag:

```shell
$ duckdb-vectors index ./pages --recursive \
    --tag-field "title: $.document.title" \
    --tag-field "where: $.section.headings" \
    --tag-bm25
```

Does it help? The decision rule was written before measuring, in a public [project issue](https://github.com/bernard357/duckdb-vectors/issues/75): such tags become a default of `duckdb-vectors` if their gain counts on at least three of the four corpora with at least two models, with no loss anywhere, and if potion embeds them in less than 20% more time.

On the engineering pages, the headings alone gain +0.055 with potion and +0.056 with bge-small, on questions that need the page. On contracts, the title and the headings together gain +0.096 and +0.150. For these tags, every point estimate is positive, and no interval lies below zero.

Still, the rule is not met. On the code set and on FinanceBench, with 162 and 110 test questions, the intervals are too wide for most gains to survive the correction for multiple comparisons, so the default stays empty. The headings come closest, with a counted gain on three corpora with bge-small and on two with potion. Titles and headings are the first tags to try when a knowledge base has no other, and they make the embedding 4% to 12% slower with potion.

Nobody wants to type these flags at every run. So the tags are declared once, in a manifest named `.duckdb-vectors.yaml` at the root of the knowledge base, which is committed with the pages:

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

Before deploying tags, their effect had to be measured. A language model wrote 500 questions from passages of the knowledge base, and the search was scored with and without tags. The result was disappointing: no measurable effect.

Is the idea wrong? No, the benchmark is. Each question was written by looking at one passage only. By construction, its words are in the passage, and the passage answers it alone. Nothing was lost when this passage was cut from its page, so no tag can help such a question. A benchmark built only this way concludes that tags are useless, whatever their quality.

Hence the need for questions that only the page can answer. Two kinds were built before any new tag, so nothing could be tuned to the tags:

- __Local questions__ are written from one passage, and are answered by it alone. They are the control. There are 362 of them.
- __Contextual questions__ start from two look-alike passages of different pages. A model reads the page of one of them and writes the question that only this one answers, as a user would ask it. There are 255 of them.

The right passages come from pooling: several search systems each return their top 20, and a model grades each pair without seeing any tag. Can a model be trusted to grade? He grades 176 passages himself, over 60 questions, blind, and his grades agree with the model with a Cohen's kappa of 0.736, above the usual bar of 0.6; all 60 questions were rated realistic.

The questions are split once, by page, into development and test. All choices are made on the development split, and the test split is scored once. Finally, he writes down the decision rule before scoring any test split, in a public [project issue](https://github.com/bernard357/duckdb-vectors/issues/65).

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

Since the pages have no product or customer to project, the next idea is to ask a language model to derive page tags.

A script shows the model a sample of pages and the development questions, and asks it to propose fields. Then it tags every page twice, the second time with the fields in reverse order, and drops the fields where both passes disagree. Two fields survive every check, `language_or_runtime` and `framework_or_tool`, and 27 and 23 of 30 sampled values were right.

The measure is clear, and it is not good news. The two fields change Pass@20 by -0.023 to +0.002, and they add nothing on top of other tags, although most of their values were right. This is consistent with what Anthropic reported: generic summaries of documents gave very limited gains. As a consequence, we removed page-level classification from `duckdb-vectors` in release v261130, with its prompts and its tests. Code that brings no measurable gain is only something more to maintain.

## Chapter five - where section tags match Contextual Retrieval without a model call

The next idea comes from [Contextual Retrieval](https://www.anthropic.com/news/contextual-retrieval), published by Anthropic in 2024. For each chunk, a model reads the whole document and writes one or two sentences that situate the chunk in it. The context is put in front of the chunk before it is embedded, and before it enters the keyword index. Anthropic reported 35% fewer failures in the top 20 with the embedding alone, and 49% with both indexes, as an average over four datasets.

He likes the idea, but not where the model call sits. In the original setup, the model is called for each chunk inside the indexing pipeline. The pages had just been indexed with several embedding models, with and without the keyword index, and with several sets of tags. With contexts written inside the pipeline, each of those runs calls the model again. In addition, the contexts stay a by-product of the pipeline, and nobody can review them.

The following diagram shows where the model call sits in each case:

![Contextual Retrieval calls a model for each chunk at every indexing. Section tags call a model for each section once per page edit, are kept in git, and indexing needs no model call.](./media/tagged-retrieval/model-call-placement.excalidraw.png)

*A model call per chunk at indexing time, against a model call per section once per page edit.*

So the prompt of Anthropic is taken word for word, and only its timing changes. The Markdown chunker cuts a page along its headings, so each chunk stays inside one section. The model is called once for each section, ahead of indexing, and its answer is stored as a section tag, next to the page:

```yaml
sections:
  headoperatorcoordinatortest-java/headoperatorcoordinatortest-java-part-1:
    retrieval:
      context: This chunk contains the package declaration, imports, and class
        definition for HeadOperatorCoordinatorTest, a JUnit test class that tests
        the HeadOperatorCoordinator component in Apache Flink's iteration framework.
```

This example comes from the code set that Anthropic published with their post. For each chunk, the indexer merges the page metadata with the entry of its section, so a single declaration, `--tag-field "context: $.retrieval.context"`, projects the context of each section, next to page tags such as the product. With `duckdb-vectors`, one command writes the section tags, and a dry run lets you read them first:

```shell
$ duckdb-vectors annotate --dry-run
$ duckdb-vectors annotate
```

The model is set once, in the `annotation` section of the manifest. The runs used Claude Haiku 4.5 on Amazon Bedrock, and the same command now also calls the Anthropic API, OpenAI, or any server that speaks the OpenAI protocol, including a model that runs on your own machine. Switching the provider is a change of one line:

```yaml
annotation:
  model: bedrock:eu.anthropic.claude-haiku-4-5-20251001-v1:0
  write_to: sidematter
```

Does moving the context out of the pipeline lose anything? This was checked directly. On the same pages and with the same models, section tags read from the files give the same results as the same contexts added by code at indexing time: every interval of the difference spans zero, except bge-small in hybrid search, which is slightly better with section tags.

One obstacle shows up before any measure. A section tag is about 50 words, and an embedding model reads a limited number of tokens, 512 for potion and bge-small. With the tag in front, 309 of the 5,293 chunks exceed this window for potion, and 253 for bge-small, against 121 and 93 without it, so their end is cut from the embedding. The keyword index still reads them whole. These chunks are watched, and the tags report counts them again after every change of tags.

The next check is against the bar of Anthropic, on their own code set, with the same 248 questions and a baseline equal to the published one:

| Failures avoided in the top 20 | Anthropic's report | potion-256 | bge-small-384 |
| --- | --- | --- | --- |
| In the embedding, vector search | 35% | 33% | 62% |
| In both indexes, hybrid search | 49% | 33% | 56% |

Take this comparison with care. Anthropic's figures are averages over four datasets, with large embedding models and Claude 3 Haiku, while ours come from the code set only, with two small models on a laptop and Claude Haiku 4.5. The match is in size, not in detail.

And on the engineering pages, at last, the complaint gets an answer. On the contextual questions, section tags gain +0.088 with potion and +0.074 with bge-small, and avoid 24% to 29% of failures. Local questions gain less in every case, which is what a control should show.

On the two public corpora, the gains with section tags reach +0.121 on contracts and +0.124 on SEC filings with bge-small. Four of the six tests count as a gain. The six tests are the two models on the engineering pages, LegalBench-RAG and FinanceBench; the code set is the bar above, not one of the six.

The two that do not count are potion on the two public corpora. A static model averages its token vectors, so a 50-word tag moves its embedding less than it moves a transformer's. There is a second candidate: with the tag in front, 25% of the contract chunks and 38% of the SEC chunks exceed the window of potion, against 4% and 9% without it, so their end is cut. These are hypotheses, and these runs test neither.

In addition, the layers add up: on the contracts, document names and section tags together give the best result of all, +0.104 with potion and +0.183 with bge-small.

There were obstacles on the way. The first large run stopped on the daily token quota of the account, and the large corpora moved to Amazon Bedrock batch jobs, which have their own quotas and cost half as much. At the time, this took a separate script to submit the jobs and to fetch their results. Now, with a `batch` section in the manifest, `annotate` submits the jobs itself and exits with status 3 while they run. Running the same command again, by hand or from a scheduler, is the whole procedure.

Some SEC filings are hundreds of pages long, so the model received a window of 12,000 characters around each section instead of the whole filing. For the 252 engineering pages, the section tags cost a few dollars.

## Chapter six - where sidecar files keep the pages clean

The section tags work, and a new complaint arrives, this time from authors. They open their page and find more text written by a model than by people. On the SEC filings, 11,948 section tags add about 700,000 words of YAML to 84 pages. Diffs become noisy, and merge conflicts appear when a page and its tags change in the same week.

The idea is to put the tags next to the page, in a file of their own. We named it sidematter: a YAML file named after the page with `.sidematter.yaml` added, such as `cedar-runbook.md.sidematter.yaml`. The indexer reads it together with the front matter, and merges both into the metadata of the page. Tags written by scripts and models go to the sidematter file, and the page stays as people wrote it.

For each chunk, the metadata is built in two merges, and the tags are projected from the result:

![Front matter and sidematter merge into the page metadata, where the front matter wins. The entry of the section is merged next, where the section wins, and tags are projected with JSONPath.](./media/tagged-retrieval/metadata-merge.excalidraw.png)

*Front matter wins over sidematter, the section entry wins over the page, and JSONPath projects the tags.*

What if a key is in both files? Then the front matter wins, and a warning names the page and the key. In other words, what people write is never overridden by what a model produced. For existing pages, one command moves the generated keys out of the front matter, once:

```shell
$ duckdb-vectors move-tags-to-sidematter --dry-run
$ duckdb-vectors move-tags-to-sidematter
```

To change your mind, `duckdb-vectors move-tags-to-frontmatter` moves the keys back.

On the engineering knowledge base, the migration created 252 sidematter files, and the chunks built from them are identical to the chunks built from the tagged front matter, metadata included.

There was an unexpected bonus. A PDF file has no front matter, so it could not carry tags before. Now it can have a sidematter file as well, with tags for the whole document, and a context for each page of the file, written by the same command.

The obstacle is a small one: a page that moves has to take its sidematter file with it. Use `git mv` on both files; the indexer warns about any sidematter file whose page is missing.

## Chapter seven - where freshness is checked automatically

A few weeks later, a colleague edits the rollback section of the Cedar page, and nobody writes its tags again. The section tag now describes the old text. Contextual Retrieval at indexing time cannot go stale, since the context is written at every indexing. This is the price of writing tags once.

The model answers were cached by content in a work folder, but this folder is not committed, so a pipeline cannot tell which pages changed since their tags were written. Hence the need for a fingerprint stored with the tags: when `annotate` writes the tags of a page, it also writes a `crc`, computed from the body of the page.

On the next run, a page whose `crc` still matches is skipped, so an edit costs one page. The same fingerprint serves continuous integration. The following command lists the pages edited after their tags were written, with no model call and no credentials, and exits with an error if there are any:

```shell
$ duckdb-vectors annotate --check
```

In a pull request, the loop looks like this:

![A pull request runs annotate --check. If every crc matches, then the change is ready to merge. Else, annotate runs on the edited pages, the new tags are reviewed with the text, and the check runs again.](./media/tagged-retrieval/freshness-loop.excalidraw.png)

*A pull request checks the fingerprints before merging; stale tags go back through annotate and review.*

Run it on every pull request that touches pages. Since the check is a command of the package, a pipeline needs only `pip install duckdb-vectors`, and no clone of our repository.

In addition, `duckdb-vectors status` lists the pages whose tags are missing or stale, next to the state of the index, and it tells what to run next. Writing the tags again stays a deliberate step: someone runs `annotate` and commits the new tags, so they are reviewed with the change of text. Note that the `crc` covers the whole body of the page, so a typo fix marks the whole page as stale.

## Epilogue - what the chapters taught

The colleague who complained gets the rollback procedure of Cedar now. Looking back at the chapters, our knowledge manager keeps the following order, from the cheapest layer to the most expensive one:

1. Look at the passages that come back, and check whether they come from the wrong document.
2. Project the title and the headings, and the metadata that people name in their questions, in both the embedding and the keyword index. It costs nothing.
3. Build a few dozen questions that need the page, and measure each tag before keeping it.
4. Where metadata is thin, write a context for each section, once, with the prompt of Anthropic, and store it in a sidematter file.
5. Check in continuous integration that the tags still match the pages.

The order matters more than any single step. Here is what the chapters taught, in six lessons:

- __No model can embed what is not in the text.__ A bigger embedding model reads a chunk better, but it cannot recover the name of a document that the chunk does not contain.
- __A tag is a soft filter.__ It pushes chunks of the right document up the ranking, and it never removes candidates. With potion on the contextual questions, the embedding alone gains +0.048, and +0.088 with the keyword index, so put the tags in both.
- __Ask whether people name a value in their questions; titles and headings are free tags.__ A company, a product or a contract is worth projecting. Every knowledge base has a title and headings, and on the engineering pages they gain +0.055 to +0.071 for 4% to 12% more embedding time with potion. Start there when pages carry no other metadata.
- __A benchmark can only see what its questions ask.__ Questions written from one passage cannot show the effect of tags: 362 local questions showed none, while the 255 contextual ones did. Use real queries first, for example from a search log.
- __The model call can leave the indexing path.__ Written once per page edit, section tags keep the gain of Contextual Retrieval, and every indexing after that needs no model, whatever the embedding model or the chunk size. A precise tag that is consistent can still be useless, and we do not recommend page tags derived by a model.
- __Machine text belongs next to the pages, and what is written once can go stale.__ A sidematter file keeps the pages as people wrote them, and what people write always wins. A fingerprint stored with the tags makes the freshness check free: `annotate --check` runs on every pull request.

This knowledge manager is me, on the pages my team runs; the measurements are mine.

There are also limits to these results:

- The engineering pages are private, and their questions were generated by a model, with a human audit of 60 questions. The judge's golden passages were audited separately: 176 passages over the same 60 questions.
- FinanceBench has 110 test questions only, so its intervals are wide.
- We report two small embedding models, one prompt and one model for section tags, and we did not test the reranking step of Anthropic, which brought their reduction of failures to 67%.
- A section tag is shared by all chunks of its section, and we did not measure the difference with a context per chunk.
- A third embedding model of the runs reads only 128 tokens of a chunk, and missed the end of most chunks, so its results are left out.
- An embedding model cuts every chunk past its window. The tags in front are always read, but the end of a long chunk is not.
- A 50-word tag made bge-small 31% slower to embed, from 69 to 91 ms per chunk.
- The thresholds of the tags report are provisional.

Delegation to a model at indexing time remains the simplest option when you index a pile of documents once and never touch them again. For a knowledge base that lives in git and changes every week, we recommend writing tags once, next to the pages, under the control of the people who manage it.

## Where this fits

Tagged Retrieval is one option among several. The table places it next to the usual alternatives.

| Approach | What it fixes | What it costs | When to choose it |
| --- | --- | --- | --- |
| Hard metadata filters | Drops chunks that do not match a field | Loses candidates when the query omits the field | The query always names the field, and the metadata is reliable |
| Reranking | Reorders the top candidates with a cross-encoder | A model call per query | Recall is good and ordering is the problem |
| Parent-document retrieval | Returns the page or section around the chunk | More tokens in the prompt | The answer needs context beyond the chunk |
| Contextual Retrieval at indexing time | Adds a model-written context to each chunk | A model call per chunk at every indexing | The corpus is indexed once and rarely changes |
| Tagged Retrieval | Puts the document's own facts in front of the chunk | A few tags written once, no model at query time | The knowledge base lives in git and changes often |

## Reproduce the story

Every number of this story can be checked. The procedure [Reproduce the tagged retrieval benchmark](https://bernard357.github.io/duckdb-vectors/reproduce-tagged-retrieval-procedure) gives the commands and the expected output for each public corpus. Anthropic's code set and LegalBench-RAG run on a laptop at no model cost, from the section tags that we publish. FinanceBench needs section tags that you write yourself, for about $26 in batch.

The numbers come from release v261119, with section tags in the front matter. The procedure is pinned to v261127, the first release that writes them to sidematter files and builds the same chunks; later releases ship the same steps as commands, as this story shows.

Chapter four is the exception: page-level classification was removed in v261130, so its measurement is historical and cannot be re-run with the current release. The engineering pages are private, so their figures cannot be checked by anyone else. The method can, on your own pages.

## Further reading

- The procedures of `duckdb-vectors`, in the order of this story: [troubleshoot retrieval](https://bernard357.github.io/duckdb-vectors/troubleshoot-retrieval-procedure), [project tags in embeddings](https://bernard357.github.io/duckdb-vectors/project-tags-in-embeddings-procedure), [evaluate retrieval](https://bernard357.github.io/duckdb-vectors/evaluate-retrieval-procedure) and [generate contextual tags](https://bernard357.github.io/duckdb-vectors/generate-contextual-tags-procedure).
- The [tags reference](https://bernard357.github.io/duckdb-vectors/tags-reference) for the concepts, and the [tagged retrieval results](https://bernard357.github.io/duckdb-vectors/tagged-retrieval-results-workbook#how-much-do-tags-improve-retrieval) for every interval and secondary result.
- The [manifest reference](https://bernard357.github.io/duckdb-vectors/manifest-reference) and the [CLI reference](https://bernard357.github.io/duckdb-vectors/cli-reference), with a table of the former scripts and the commands that replace them.
- [Contextual Retrieval](https://www.anthropic.com/news/contextual-retrieval), Anthropic, 2024.
- [LegalBench-RAG](https://arxiv.org/abs/2408.10343), Pipitone and Houir Alami, 2024, and [FinanceBench](https://arxiv.org/abs/2311.11944), Islam et al., 2023.
