# CitationGuard 1.0
**Local scientific citation auditing with hybrid evidence retrieval and conservative claim verification.**

## Quick start (Windows)
Use Python 3.10–3.12 (3.11 recommended for optional ML). Python 3.13 was used for the offline test environment. Extract the ZIP completely before opening. Double-click `start_windows.bat`, or run in PowerShell from this directory:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe server.py
```
Open http://127.0.0.1:8765 if the browser does not open automatically. Keep the terminal running. If port 8765 is busy, use `server.py --port 8766`. On Linux/macOS: `python3 -m venv .venv`, `.venv/bin/python -m pip install -r requirements.txt`, `.venv/bin/python server.py`.

The only mandatory third-party dependency is PyMuPDF. The first dependency installation needs internet access. After that, offline mode needs no internet, GPU, API keys, database, Docker or cloud. Do not open static/index.html directly; it communicates with the local Python server.

## Workflow
1. Load the built-in test example and run an audit to check installation, or upload a research manuscript PDF.
2. Click **Extract citations**. Each numbered claim-reference pair is listed.
3. Assign the correct reference PDF to each reference number. Check title/author/DOI yourself. Files are held in browser and server request memory, not uploaded to external servers.
4. Select the retrieval engine and run an audit. Inspect the evidence and page numbers, including the other retrieved passages. Unassigned papers receive MISSING SOURCE.
5. Export CSV or JSON, or print to PDF in your browser. Review before changing a manuscript.

The supplied examples are authored test fixtures (not published papers, real experimental results or an external benchmark). They exercise 7 claim/reference pairs, expected counts: 2 supported, 3 contradicted, 1 insufficient, 1 missing source. No real-world accuracy is claimed.

## Optional full neural mode
The default offline mode is lexical retrieval + deterministic rules, **not a trained NLI model**. To enable pretrained semantic retrieval and neural inference, on your own computer with internet and free disk space:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-neural.txt
.venv\Scripts\python.exe setup_models.py
```
Restart the server, choose Neural (MiniLM + DeBERTa) and run an audit. Models are downloaded once into `models/`; afterward the backend loads them locally, CPU only. The dependencies and model weights can occupy several GB. Initial download is free but requires network access. Neural installation and inference were not executed in the build environment (network/DNS blocked); do not claim neural results until verified on your machine. If installation fails, restart and use Offline mode; no weights are needed for that path. Do not use the test fixture as an accuracy benchmark.

Models: https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2 and https://huggingface.co/cross-encoder/nli-deberta-v3-small (contradiction, entailment, neutral). These are existing pretrained models, not newly trained here. The optional mode uses top-five passages, an uncalibrated score threshold (default 0.80), and abstains if evidence disagrees.

## Algorithms and decisions
- Extract selectable PDF text with page numbers; approximate two-column reading order. Detect numeric citation groups and ranges, associate with citation-containing sentences, separate reference section.
- Build BM25 index per reference paper. In offline mode rank again by character-trigram cosine (lexical, not semantic); in neural mode use normalized MiniLM vectors. Combine rank lists by RRF, `sum(1/(60+rank))`.
- Compare top five candidate passages. Exact normalized match => supported; identical statement with different same-unit single number or explicit negation => contradicted; otherwise insufficient in offline mode. Conflicting decisive evidence triggers abstention. Rule flags are conservative prompts to inspect source context, not established truth.
- Optional NLI predicts premise=evidence, hypothesis=claim. Rule decisions are prioritized, neural verdict requires threshold and relevance gate. Scores are not calibrated probabilities. NLI does not prove scientific truth.

## Reproducible tests and benchmark
`python -m unittest discover -s tests -v` runs 8 deterministic offline tests. `examples/expected_audit.json` and `examples/browser_audit.csv` are outputs from the authored PDFs. Browser DOM, file upload, API, audit, filtering and CSV export were exercised with an HTTP bridge because the environment's browser blocked direct localhost navigation; the actual server endpoints were tested separately. Direct localhost browser access on Windows remains to be verified by the user.

To evaluate on actual research data, download the SciFact release from https://github.com/allenai/scifact and extract the dataset. Locate `corpus.jsonl` and `claims_dev.jsonl` in the same directory. Run:

```powershell
.venv\Scripts\python.exe benchmark.py path\to\scifact\data
.venv\Scripts\python.exe benchmark.py path\to\scifact\data --neural --limit 50
```
The script measures evidence hit@5, sentence recall@5, accuracy, macro F1, class precision/recall and confusion matrix on claim–cited-document abstract pairs. Use the same split and limit when comparing modes. It writes `benchmark_results.json`. The full SciFact dataset download was blocked here; no benchmark results were fabricated. Abstract-level evaluation does not validate end-to-end PDF parsing. For real-world end-to-end validation manually label a sample of citations from papers you have permission to use.

## Scope and limitations
- English, numbered bracket citations, selectable-text PDF; scanned pages, author–year citations, figures/tables, cross-page sentences and complex layouts not reliably supported. Max 250 pages/20 MB per PDF, 80 MB encoded request, 300 claim-reference pairs.
- Manual source assignment; no automatic bibliographic identity checking, DOI discovery, retraction lookup, authentication, persistent multi-project database or integrated highlighted PDF viewer in v1. Page numbers and evidence text are displayed; use original PDFs to verify.
- Sentence-level extraction may include unrelated context or multi-claim sentences. Exact match can still mislead in a quoted or hypothetical context; numbers may refer to different experiments. No verdict should be treated as a definitive factual judgment. Missing source is not proof of fabricated citation.
- Rule mode intentionally abstains on paraphrased claims. Neural mode is optional, untested here, and may also make errors. Future work: robust claim segmentation, metadata identity resolution, scientific-domain fine-tuning and calibration.
- Local prototype, not hardened for untrusted public deployment. Open only PDFs you trust.

## Files
`server.py` local HTTP API; `engine.py` PDF and retrieval/verification logic; `neural.py` optional ML backend; `setup_models.py` model installation; `static/index.html` interface; `benchmark.py` SciFact runner; `tests/` regression tests; `examples/` fixture PDFs/results; `start_windows.bat` quick start.

## References
- Wadden et al., *Fact or Fiction: Verifying Scientific Claims*, EMNLP 2020. https://aclanthology.org/2020.emnlp-main.609/
- Reimers and Gurevych, *Sentence-BERT*, EMNLP 2019. https://aclanthology.org/D19-1410/
- Cormack, Clarke and Büttcher, *Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods*, SIGIR 2009. https://doi.org/10.1145/1571941.1572114
- Model cards linked above. SciFact data: https://github.com/allenai/scifact.


