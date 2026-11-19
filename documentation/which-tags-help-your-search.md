---
state: draft
title: "Tagged retrieval: write the context of each chunk once, in your pages"
date: 2026-11-19
tags: [agentic, duckdb, semantic-search, frugal, reproducible]
excerpt: "Anthropic's Contextual Retrieval writes a context for every chunk at indexing time. We moved that step upstream, into the front matter of each page, measured it on four corpora with a pre-registered test, and published what you need to check it yourself."
eyebrow: duckdb-vectors
---
# Tagged retrieval: write the context of each chunk once, in your pages

A search over chunks loses context. A chunk that says "The refund window is 30 days from the invoice date" no longer says which plan it belongs to, and a chunk of import statements no longer says which class it opens. If a query names the plan or the class, then the chunk has nothing to match it with.

[Anthropic's Contextual Retrieval](https://www.anthropic.com/news/contextual-retrieval) addresses this with a language model. For each chunk, the model reads the whole document and writes one or two sentences that situate the chunk in it, and these sentences are embedded with the chunk. Anthropic reported 35% fewer retrieval failures in the top 20 results, and 49% when the same sentences also go into the keyword search. The price is a model call per chunk, inside the indexing pipeline.

We wanted the gain without the model in the pipeline. The context of a section changes only when its page changes, so it can be written once, next to the page, and read by the indexer like any other metadata. We call this tagged retrieval, and it is part of [duckdb-vectors](https://github.com/bernard357/duckdb-vectors), the frugal search library that we [introduced earlier](duckdb-vectors).

This post has two goals. The first one is to show how tagged retrieval works and how you put it on your own pages. The second one is to present our measurements in enough detail that you can run them again. All the code, the prompts and the contexts of two public corpora are in the repository.

In short:

- A context written offline into the front matter gives the same gain as Anthropic's: 33% to 58% fewer failures in the top 20, against their 49%.
- It helped on every corpus we tried, more for questions that need the page than for questions a passage answers alone. Seven of nine pre-registered tests pass.
- Plain tags help when they name what people ask about, such as a company or a contract. Tags derived by a model from the pages did not help.
- Writing the contexts for four corpora cost us about $128 of Claude Haiku calls, once. You can check two of the four corpora for $0, because we publish their contexts.

## How tagged retrieval works

A page in Markdown often starts with a front matter, a block of YAML that carries its metadata. Tagged retrieval reads values from that block and puts them in front of each chunk before it is embedded. You declare each tag with a label and a JSONPath expression:

```shell
$ duckdb-vectors index ./pages --recursive \
    --tag-field "product: $.product.name" \
    --tag-field "audience: $.audience[*]" \
    --tag-bm25
```

Each `--tag-field` declares one tag. With the two tags above, a chunk of a page about the Cedar product, written for operators, is embedded as the following text:

```text
product: Cedar
audience: operators

The refund window is 30 days from the invoice date.
```

The tag lines come first, then a blank line, then the chunk. The option `--tag-bm25` puts the same tags in the keyword index too, so a hybrid search matches them both ways. The text that the index stores and that a search returns stays the raw chunk. In other terms, tags change what a chunk is found by, not what an agent reads.

Note that only chunks whose tags changed are embedded again. An index built without tags is byte for byte the same as before, so you can try tagged retrieval on a copy of your index with no risk.

From Python, the same tags go into the `tag_fields` list of the settings, and from the environment into `DUCKDB_VECTORS_TAG_FIELDS`, separated by semicolons. The [tagged retrieval workbook](https://bernard357.github.io/duckdb-vectors/tagged-retrieval-workbook) has the details.

### Page tags and section contexts

A page tag such as `product` applies to every chunk of the page. A context is different: it is written for one section, and the next section of the same page has another one. Hence the need for a place in the front matter for values that apply to one section only.

This place is a reserved `sections` key, keyed by the path of the section headings. Here is one entry, from the code benchmark that Anthropic published with their post:

```yaml
---
title: HeadOperatorCoordinatorTest.java
sections:
  headoperatorcoordinatortest-java/headoperatorcoordinatortest-java-part-1:
    retrieval:
      context: This chunk contains the package declaration, imports, and class
        definition for HeadOperatorCoordinatorTest, a JUnit test class that tests
        the HeadOperatorCoordinator component in Apache Flink's iteration framework.
---
```

The chunker of `duckdb-vectors` merges each entry into the chunks of its section. Therefore, the context becomes a tag like any other, and you index it with one more option:

```shell
$ duckdb-vectors index ./pages --recursive \
    --tag-field "context: $.retrieval.context" --tag-bm25
```

Do not skip `--tag-bm25` for contexts. In our runs, the keyword index carried about half of the gain.

Note that the values sit under their own `retrieval` key. They are written by a model, so they never mix with the tags that people write, and a script can rewrite them without touching anything else in the page. In addition, they are in the page itself: you review them in the same pull request as the page, and they follow the page when it moves.

### The `tags` report

Which tags are worth declaring? The `tags` command reports, for each declared tag, how many pages carry it, how its values are spread, and how many pages share each value. With a file of queries, it also counts the share of queries that mention a value of the tag:

```shell
$ duckdb-vectors tags --tag-field "product: $.product.name" \
    --tag-field "kind: $.kind" --queries queries.txt
```

A tag with a single value for the whole folder, or a different value for every page, is reported as decorative: it adds text to every chunk and separates nothing. Note that the report marks a section context as decorative too, because no query contains a whole sentence. Ignore that verdict for contexts. Their value is measured on questions, as shown below.

## Write the contexts

The repository of `duckdb-vectors` has `make` targets for the curation of a folder of pages. The first one reads each page once and writes the context of every section:

```shell
$ make kb-context KB=pages KB_ARGS="--dry-run"
$ make kb-context KB=pages
```

The first command writes the contexts to a work folder only, so you can read them before they go into your pages. The second one writes them into the front matter, and nothing else. It never commits: you review the change and commit it yourself.

The prompt is Anthropic's, word for word, and the model is Claude Haiku 4.5 on Amazon Bedrock. The page is sent once as a cached prompt prefix, then read from the cache for its other sections. Answers are cached by content. In other terms, if you run the command again after an edit, then only the pages that changed are sent to the model.

For a large folder, add `--batch`. Bedrock batch inference costs half the price of on-demand calls and has its own quotas. We learned this the hard way: our on-demand run stopped on the daily token quota of the account, while the batch jobs, the largest with 37,063 requests, all finished within about 30 minutes.

Here is what the curation cost us, all corpora together: $128.24 billed by Bedrock, $57.15 on demand and $71.10 in batch jobs. That covered a context for each of 25,005 sections, but also the questions and the judgements of the evaluation described below. Of the batch spend, about $50 went to section contexts.

We did not record the cost of the contexts per corpus, except for the code set, so the last column below is an estimate for the most part. It is computed from the size of the pages, at four characters per token and the list price of Claude Haiku 4.5. Take it as an order of magnitude: on the code set, the one corpus that we measured, the actual cost was twice the estimate.

| Corpus | Pages | Sections with a context | Median context | Cost of writing the contexts |
| --- | --- | --- | --- | --- |
| Anthropic code set | 90 | 737 | 50 words | $1.92, measured, on demand |
| LegalBench-RAG | 232 | 7,199 | 62 words | $35 on demand with the cache, $120 in batch, estimated |
| FinanceBench | 84 | 11,948 | 60 words | $26 in batch, estimated |
| Engineering pages, private | 252 | 5,121 | 51 words | $7 on demand with the cache, $16 in batch, estimated |

The cost grows with the number of sections times the length of the page, because each prompt carries the page. On demand, the page is cached after the first section, so the other sections of the page are cheap, but long runs hit the daily quota. In batch, our estimate assumes that every request pays for its whole page, at half the price. In other terms, batch is the right choice for short pages and for pages cut into windows, and on demand with the cache is cheaper for long pages with many sections, such as contracts. For the SEC filings, we cut each page to 12,000 characters around its section, so the cache would not help, and we used batch.

## How we evaluated

### Lessons from a first round

A first round of this work, a few days earlier, reported gains of plain tags that did not hold. Its questions were written from one passage at a time, with a single right passage each. A question written from one passage can be answered by that passage alone, so no context could help it. In addition, the baseline was already near its ceiling. We started over, and we set the rules before scoring anything.

### Four corpora

We tested on one private corpus and on three public ones, all converted into folders of Markdown pages with a front matter:

- __Engineering pages, private.__ 252 pages of an engineering knowledge base, in 5,293 chunks. Only the results are published.
- __Contracts and policies, [LegalBench-RAG](https://arxiv.org/abs/2408.10343).__ Privacy policies, non-disclosure agreements and commercial contracts from three of its subsets, privacy_qa, contractnli and cuad. Clauses are nearly identical from one contract to the next, so a clause rarely says which contract it belongs to. Page tags: the collection and the document name.
- __SEC filings, [FinanceBench](https://arxiv.org/abs/2311.11944).__ 84 annual and quarterly reports, one section per PDF page. Page tags: the company, the document type, the period and the sector.
- __Anthropic's code set.__ The code files and the 248 questions published with Contextual Retrieval, one page per file and one section per published chunk. Page tags: the repository, the directory and the file extension.

The public corpora keep their own answers made by people: the LegalBench answer spans, mapped to 250-word sections, and the FinanceBench evidence pages, 188 of 189 matched exactly. On the code set, our conversion gives a baseline equal to the one Anthropic published, which is how we know the conversion is right.

### Questions that need the page

The engineering pages had no questions, so we built them, and we built them before any context or tag was written. In other terms, nothing in the questions could be tuned to the tags.

There are two kinds of questions. 362 local questions are written from one passage and are answered by it alone. They are a control: page context should matter little for them. 255 contextual questions start from two near-identical passages of different pages, with a median cosine similarity of 0.81. A model reads the page of one of them and writes the question that only that one answers, as a user would ask it. For such a question, only the page tells the two passages apart.

The questions are split once by page, 199 for development and 418 for test, and the split is frozen with a digest. All choices, such as which tags to keep, were made on the development split. The test split was scored once.

The right passages come from pooling. We ran several search systems, took the top 20 of each, and asked a model to grade each of the 37,063 pairs as 0, 1 or 2, without seeing any tag or context. A passage graded 1 or more counts as right, with a median of 5 per question.

Can a model be trusted to grade? A person graded 176 of the pooled passages, over 60 questions, blind. On whether a passage is right or not, the person and the model agree with a Cohen's kappa of 0.736: 0.789 on local questions and 0.687 on contextual ones. The bar was 0.6. The person also rated all 60 questions as realistic. Note that on the full scale of 0 to 2, kappa drops to 0.437, because the model gives 2 where the person gave 1. For this reason, we report Pass@20 and not graded measures on these pages.

### The rule, set in advance

We recorded the test in the [project issue](https://github.com/bernard357/duckdb-vectors/issues/65) before scoring any test split. The score is Pass@20 in hybrid search, the share of right passages found in the top 20 results. The context helps when the 95% interval of its gain, from a paired bootstrap, excludes zero, and when the result survives a Holm correction for running nine tests: three corpora times three embedding models. The code set is not one of the nine. It was the bar to reach: Anthropic's own figure.

We tested three small embedding models, all running on a laptop CPU through fastembed: potion, a static model of 256 dimensions and the default of `duckdb-vectors`, MiniLM with 384 dimensions, and bge-small with 384 dimensions.

## Results

| Corpus (test questions) | Embedding model | Without context | Gain with the context | Failures avoided |
| --- | --- | --- | --- | --- |
| Engineering pages, contextual questions (180) | potion-256 | 0.632 | +0.088 [+0.064, +0.112] | 24% |
| | MiniLM-384 | 0.655 | +0.071 [+0.041, +0.101] | 21% |
| | bge-small-384 | 0.746 | +0.074 [+0.046, +0.103] | 29% |
| Contracts and policies, LegalBench-RAG (374) | potion-256 | 0.583 | +0.037 [+0.000, +0.074] | 9% |
| | MiniLM-384 | 0.616 | +0.147 [+0.101, +0.192] | 38% |
| | bge-small-384 | 0.714 | +0.121 [+0.081, +0.162] | 42% |
| SEC filings, FinanceBench (110) | potion-256 | 0.209 | +0.050 [+0.014, +0.095] | 6% |
| | MiniLM-384 | 0.262 | +0.242 [+0.150, +0.335] | 33% |
| | bge-small-384 | 0.380 | +0.124 [+0.032, +0.218] | 20% |

Seven of the nine tests pass. The two that do not are potion on the public corpora: their intervals exclude zero, but the gain does not survive the correction, with p-values of 0.047 on LegalBench and 0.032 on FinanceBench. A static model averages its token vectors, so a 50-word context moves its embedding less than it moves the one of a transformer. This is our hypothesis, and these runs do not test it.

On Anthropic's code set, with the same 248 questions and a baseline equal to the published one, the offline context reached the bar:

| Failures avoided in the top 20 | Anthropic's report | potion-256 | MiniLM-384 | bge-small-384 |
| --- | --- | --- | --- | --- |
| Context in the embedding, vector search | 35% | 33% | 46% | 62% |
| Context in both indexes, hybrid search | 49% | 33% | 58% | 56% |

Anthropic used other embedding models and Claude 3 Haiku, so the match is in size, not in detail. We also compared with a reference run of our first round, where the same contexts were put in front of the chunks by code at indexing time. Every interval spans zero, except bge-small in hybrid search, which is better from the front matter by +0.013 [+0.001, +0.028]. In other terms, moving the context into the page loses nothing.

Questions that need the page gained most. On the engineering pages, local questions gained +0.060 with potion, +0.022 with MiniLM and +0.046 with bge-small, less than the contextual ones in every case. With MiniLM, the interval of the local gain even includes zero, which is what a control should show.

The keyword index carries a large share of the gain. With potion on contextual questions, the context in the embedding alone gains +0.048, and in both indexes +0.088.

## What about plain tags?

Plain tags from the front matter follow the same path as the context. They helped where they name what the questions are about:

- On the SEC filings, the company, the document type, the period and the sector gained +0.105 and +0.127 with MiniLM and bge-small, in both indexes. They did nothing for potion.
- On the contracts, the collection and the document name gained +0.055 to +0.141. Combined with the context, they gave the best result of all: +0.104, +0.232 and +0.183 for the three models.
- On the code set, the repository, the directory and the extension gained nothing, because nobody asks about code by repository. With MiniLM in vector search, they even cost -0.095.

We also asked a model to derive tags for the engineering pages. From a sample of pages and the development questions, it proposed six fields. Every page was tagged twice, with the fields in reverse order the second time, and three fields reached the bar of 80% agreement. Leaving each one out in turn on the development split removed one more. A person checked 30 pages per field, and found 27 and 23 of 30 values right for the two that were kept, `language_or_runtime` and `framework_or_tool`.

On the test split, they changed Pass@20 by -0.002 to +0.002 with potion and bge-small, cost MiniLM -0.023, and added nothing on top of the context. Agreement and precision show that a tag is consistent, not that it is useful. In other terms, only a run on your own questions tells you which tags to keep.

## Reproduce it

Everything below runs from a clone of the repository, at release v261119, the first one with tagged retrieval and the curation scripts. To use tagged retrieval without the scripts, `pip install "duckdb-vectors>=261119"` is enough. Results are written as JSON files, keyed by the git commit, and one script prints the tables and the decision.

```shell
$ git clone --branch v261119 https://github.com/bernard357/duckdb-vectors.git
$ cd duckdb-vectors
$ make setup-python
```

You need Python 3.12 or later and [uv](https://docs.astral.sh/uv/). The embedding models are downloaded on first use. No account and no key are needed until you want to write contexts yourself.

### The code set, with our contexts, at no cost

The first command converts Anthropic's code set into pages, with its questions as a validation set. The data is downloaded from the Anthropic cookbook, pinned to one commit. The second command writes our contexts into the pages, from a pack in `fixtures/benchmarks/`, with no model call. It refuses a pack that names a page or a section that the folder does not have.

```shell
$ .venv/bin/python -m scripts.benchmark_kb_datasets anthropic \
    --folder tmp/kb/anthropic/pages --work tmp/kb/anthropic
$ make kb-context KB=tmp/kb/anthropic/pages WORK=tmp/kb/anthropic \
    KB_ARGS="--from-pack fixtures/benchmarks/anthropic-contexts.json.gz"
```

Then score the baseline and the context with each model, and print the table:

```shell
$ for model in minishlab/potion-multilingual-128M \
      sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 \
      BAAI/bge-small-en-v1.5; do
    make kb-evaluate KB=tmp/kb/anthropic/pages WORK=tmp/kb/anthropic \
      TAGS='context=context: $.retrieval.context' \
      KB_ARGS="--split all --backend fastembed:$model \
        --output tmp/kb/anthropic/results/bar-${model##*/}.json"
  done
$ .venv/bin/python -m scripts.benchmark_kb_analyze tmp/kb/anthropic/results/bar-*.json
```

The last command prints one row per model. You should get the following, with the baseline failure rate in hybrid search, then the gain of the context in Pass@20 with its 95% interval:

```text
| anthropic-codebases / MiniLM-384    | 248 | 0.235 | +0.136 [+0.095, +0.179] * | 58% |
| anthropic-codebases / bge-small-384 | 248 | 0.124 | +0.070 [+0.040, +0.102] * | 56% |
| anthropic-codebases / potion-256    | 248 | 0.199 | +0.065 [+0.029, +0.102] * | 33% |
```

We ran these commands from a fresh clone, on a laptop, before publishing this post. The pages and the contexts took a few seconds, and the evaluation 87 seconds with potion, 111 seconds with MiniLM and 261 seconds with bge-small. The six figures of the comparison with Anthropic came out exactly as above: 33%, 46% and 62% in vector search, 33%, 58% and 56% in hybrid search.

### LegalBench-RAG, with our contexts

The LegalBench-RAG data is not downloaded automatically. Fetch the archive from the [authors' download link](https://github.com/zeroentropy-ai/legalbenchrag#download), 86 MB, and unpack it into `tmp/benchmarks/cache/legalbenchrag/data`. Then the steps are the same as for the code set, with the test split:

```shell
$ .venv/bin/python -m scripts.benchmark_kb_datasets legalbench \
    --folder tmp/kb/legalbench/pages --work tmp/kb/legalbench
$ make kb-context KB=tmp/kb/legalbench/pages WORK=tmp/kb/legalbench \
    KB_ARGS="--from-pack fixtures/benchmarks/legalbench-contexts.json.gz"
$ make kb-evaluate KB=tmp/kb/legalbench/pages WORK=tmp/kb/legalbench \
    TAGS='context=context: $.retrieval.context' \
    KB_ARGS="--backend fastembed:BAAI/bge-small-en-v1.5"
```

The split of the questions is frozen by page, and each result file records its digest under `split_digest`. You should find `3a12ea0599e4425b`, with 208 questions for development and 374 for test. If the digest differs, then your pages differ from ours, and the scores cannot be compared. Repeat the evaluation with the other two models, then run `benchmark_kb_analyze` on `tmp/kb/legalbench/results/*-test.json`.

We ran these steps from a fresh clone too, with the data downloaded by hand. The digest and all three rows came out as published:

```text
| legalbench-rag-mini / MiniLM-384    | 374 | 0.384 | +0.147 [+0.101, +0.192] * | 38% |
| legalbench-rag-mini / bge-small-384 | 374 | 0.286 | +0.121 [+0.081, +0.162] * | 42% |
| legalbench-rag-mini / potion-256    | 374 | 0.417 | +0.037 [+0.000, +0.074] * |  9% |
```

The evaluation took about 3 minutes with potion, 8 minutes with MiniLM and 33 minutes with bge-small, for 7,199 chunks embedded twice. Note that the script prints "helps" for potion here, while our table above says it does not pass. This is expected: run on one corpus, the script corrects for three tests, while our decision corrects for all nine. Give it the result files of every corpus, and it applies the same correction as we did.

### FinanceBench, with contexts you write

FinanceBench is published under CC BY-NC 4.0, so we publish its results and not its contexts. The data is downloaded on first use, pinned to commit `cc39aeb`. To write the contexts, you need AWS credentials with access to Claude Haiku 4.5 on Amazon Bedrock. We used the `eu.` inference profile from `eu-central-1`, and the options `--model` and `--region` select others.

```shell
$ .venv/bin/python -m scripts.benchmark_kb_datasets financebench \
    --folder tmp/kb/financebench/pages --work tmp/kb/financebench
$ make kb-context KB=tmp/kb/financebench/pages WORK=tmp/kb/financebench \
    KB_ARGS="--batch --max-document-chars 12000"
$ make kb-batch KB=tmp/kb/financebench/pages WORK=tmp/kb/financebench STEP=submit \
    BATCH_BUCKET=your-bucket BATCH_ROLE_ARN=arn:aws:iam::123456789012:role/your-role
```

Batch jobs need an S3 bucket and a role that Bedrock can assume. When `STEP=status` shows the jobs as completed, run `STEP=fetch`, then the `kb-context` command again: it finds every answer in its cache and writes the pages. The split digest to expect is `a67fb18cc0c6ca02`, with 39 questions for development and 110 for test.

Expect about $26 for the contexts, from the estimate above, Our own batch jobs for this corpus finished within about 30 minutes. We did not run this corpus again from a fresh clone, so this is the one table of the post that we did not check that way.

### What to expect

You should get our numbers within a small margin, and not exactly. There are two reasons for this:

- DuckDB does not guarantee the order of results with equal scores. When we ran the same evaluation twice, nDCG moved by up to 0.0006 and Pass@5 by up to 0.001.
- Contexts that you write yourself differ from ours, even at temperature 0. With our packs, this second source of variation is gone.

The engineering pages are private, so their figures cannot be checked by anyone else. The method can, on your own pages, and this is the next section.

## Apply it to your own pages

The same scripts that built our validation set work on any folder of Markdown pages. The steps are described in the [tagging procedure](https://bernard357.github.io/duckdb-vectors/tag-knowledge-base-procedure), and here is the short version:

```shell
$ make kb-validation KB=pages STEP=local KB_ARGS="--size 300"
$ make kb-validation KB=pages STEP=contextual KB_ARGS="--size 300"
$ make kb-validation KB=pages STEP=split
$ make kb-validation KB=pages STEP=pool
$ make kb-validation KB=pages STEP=judge
$ make kb-validation KB=pages STEP=audit
```

If you have real queries, for example from a search log, then add them with `STEP=import` before the split. They are worth more than any generated question. The audit step writes a YAML sheet of a balanced sample for a person to grade blind, and `STEP=kappa` measures the agreement with the model. If kappa stays under 0.6, then do not trust the judged passages, and fix the judge before going further.

Then write the contexts with `make kb-context`, and measure them on the development split:

```shell
$ make kb-evaluate KB=pages TAGS="context=context: \$.retrieval.context" \
    KB_ARGS="--split dev"
```

When your choice is made, run `--split test` once, and report that.

How many questions do you need? Our smallest test split, FinanceBench, had 110 questions, and its intervals were wide. A few dozen questions tell you whether a tag hurts. A few hundred tell you by how much it helps.

## Limits

- The engineering pages are private and their questions were generated by a model, with a human audit of 60 of them. Only the results are published.
- FinanceBench has 110 test questions, so its intervals are wide.
- We tested three small embedding models, all running on a laptop CPU, and no larger one.
- We tested one prompt and one model for the contexts. A cheaper model, or a shorter context, may give the same gain, and we did not measure it.

## What to take away

If your pages already carry the words that people search with, then declare them as tags and index them in both the embedding and the keyword search. If they do not, then write a context for each section once, next to the page, and measure it on a few dozen of your own questions before you trust it. The model call moves out of the indexing path, and you pay for it once per page edit.

## Further reading

- The [tagging procedure](https://bernard357.github.io/duckdb-vectors/tag-knowledge-base-procedure), the [tagged retrieval workbook](https://bernard357.github.io/duckdb-vectors/tagged-retrieval-workbook) and the [performance workbook](https://bernard357.github.io/duckdb-vectors/performance-workbook#how-much-do-tags-improve-retrieval) of `duckdb-vectors`, with every interval and secondary result.
- The [benchmark README](https://github.com/bernard357/duckdb-vectors/blob/main/scripts/benchmark_tagged.md), with the sources and licences of the datasets, and the [context packs](https://github.com/bernard357/duckdb-vectors/tree/main/fixtures/benchmarks).
- [Contextual Retrieval](https://www.anthropic.com/news/contextual-retrieval), Anthropic, 2024.
- [LegalBench-RAG](https://arxiv.org/abs/2408.10343), Pipitone and Houir Alami, 2024, and [FinanceBench](https://arxiv.org/abs/2311.11944), Islam et al., 2023.

## Appendix: what the numbers come from

- Code: [duckdb-vectors](https://github.com/bernard357/duckdb-vectors) release v261119, the curation scripts in `scripts/kb_*.py`. The method, the pre-registration and the results are recorded in [issue #65](https://github.com/bernard357/duckdb-vectors/issues/65).
- Data: Anthropic's cookbook at commit `ce8b2629`, MIT. LegalBench-RAG subsets privacy_qa, contractnli and cuad, 194 questions each; code MIT, data CC BY 4.0 and MIT. FinanceBench open sample at commit `cc39aeb4`, CC BY-NC 4.0.
- Splits, frozen by page: engineering pages `b0389e706464bead`, LegalBench-RAG `3a12ea0599e4425b`, FinanceBench `a67fb18cc0c6ca02`, code set `da768fde2106de04`.
- Embedding models through fastembed: `minishlab/potion-multilingual-128M`, `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` and `BAAI/bge-small-en-v1.5`.
- Contexts, questions, tags and judgements: `eu.anthropic.claude-haiku-4-5-20251001-v1:0` on Amazon Bedrock, temperature 0.
- Prompts, versioned in `fixtures/prompts/`: `contextual-header.v1`, Anthropic's prompt; `query-local.v1`; `query-contextual.v1`; `relevance-judge.v1`; `schema-discovery.v2`; `tagging.v2`.
