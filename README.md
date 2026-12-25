# Extracting information from Danish annual reports with LLMs

# Extracting information from Danish annual reports with LLMs

Can a language model on my own computer read company reports reliably, so that nothing has to be sent to a cloud service?

I gave a local model (Qwen3.8 27B, on a machine with 32 GB of memory) 110 real annual reports from the Danish Business Authority. It answered the same 17 questions about each one, with a quote as evidence. I compared the answers with the figures the companies filed and with a cloud model (Claude Opus 5.5).

![Pipeline](report/figures/figure1_pipeline.drawio.png)

## Results

| | 100 ordinary reports | 10 long reports |
| --- | --- | --- |
| Correct answers, local model | about 96% | 78 to 82% |
| Quotes found word for word | 94 to 97% | 62 to 75% |

- Length matters most. The long reports have 207,000 to 582,000 characters.
- On ordinary reports, giving the model only the three best passages per question kept the accuracy and cut the reading time from 3.5 to 2.1 hours (thinking off). Finding the passages took another 43 minutes.
- Letting the model think first helped on long reports (3 to 4 percentage points), not on ordinary ones.

My conclusion: a local model is good enough for short reports. Long reports, scans and unusual layouts need a stronger model or a person who knows the field.

## How it works

| Step | Notebook |
| --- | --- |
| Download filings and draw the sample | `00`, `01` |
| Turn web pages and PDFs into plain text, with text recognition for scans | `02`, `03` |
| Ask the model, with the full text | `04` |
| Find the best passages with vector search, then ask again | `05`, `06` |
| Collect the answers and merge the parts of long reports | `07`, `08` |
| Compare with the filed figures and check the quotes | `09` to `13` |

The prompt and the answer format are in `schema_for_llm/`. The search questions are in `schema_for_RAG/`. The ten long reports have their own copy of the steps in `testing_20_more/`.

## Running it

You need Python with Jupyter, and [Ollama](https://ollama.com) with the language model and `qwen3-embedding:8b-fp16`. Run the notebooks in number order. The reports are not in this repository; notebooks `02` and `03` download them. They read the list from `DATA/sample_100.parquet`. The repository holds the same list as `DATA/sample_100.csv`, so save it as a parquet file first. The answers from Claude were made outside the notebooks.

## Limits

- One local model, 100 ordinary reports and only 10 long ones.
- For ten of the 17 questions there is often no filed answer, so Claude supplied most of the reference answers. There, the score mostly shows how often the two models agree.
- I checked 90 of Claude's answers by hand and 87 were right. I am not an accountant and Danish is not my language, so my check is not perfect either.

