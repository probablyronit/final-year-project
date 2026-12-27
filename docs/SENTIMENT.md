# Multilingual sentiment experiment

The pinned CobuildX Indic sentiment classifier outputs negative, neutral and positive probabilities. The code aggregates positive-minus-negative probability and class ratios. Its publisher describes support for Hindi, English, Bengali, Marathi, Tamil, Telugu, Kannada, Malayalam, Gujarati, Punjabi, Odia, Assamese and Urdu, including romanized and code-mixed text. This project's labeled evaluation covers a subset. [Publisher model card](https://huggingface.co/CobuildX-AI/cbx-indic-sentiment-classifier-36M)

```sh
source .venv/bin/activate
pip install -r requirements-sentiment.txt
python scripts/prepare_sentiment.py
PYTHONPATH=backend python scripts/score_comments.py
python scripts/evaluate_sentiment.py --codemix-zip var/research/DravidianCodeMix-2020.zip --output var/sentiment/evaluation.json
# Or evaluate independent film-domain annotations, including neutral:
python scripts/evaluate_sentiment.py --csv /path/to/labeled.csv --output var/sentiment/independent.json
```

Obtain the original DravidianCodeMix archive from [Zenodo](https://doi.org/10.5281/zenodo.4750858). The evaluator checks its SHA-256 and draws 40 positive and 40 negative human-labeled test examples per language pair with a fixed seed. The classifier got 160 of 240 correct, and predicted neutral on 40. The separate [evaluation report](sentiment-evaluation.json) contains the confusion matrices and per-language results. No neutral reference examples were sampled. Training-data overlap with the published classifier is unknown. These results do not establish performance on Hindi, Punjabi or every model-supported market.

Normalization preserves script, emoji and case for classification. Timestamp filtering precedes deduplication. Links, empty text, oversized comments, nonlinguistic strings and unsupported languages are excluded. Certain distinctive scripts can be identified automatically. Ambiguous Devanagari, Latin-only and mixed-script comments need a reliable curator language tag. Untagged live YouTube comments may therefore yield a small or empty eligible sample. Rescoring succeeds offline after the pinned, checksum-verified files have been provisioned.

Historical film evidence must link each comment to the appropriate canonical film, official trailer or review source. The classifier benchmark lacks the dated film linkage required for revenue features, so it is excluded from box-office training.
