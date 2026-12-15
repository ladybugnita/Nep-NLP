# NepNLP: A Nepali Language Toolkit with a Hand-Labelled Evaluation Set

**Nita Dangol** 


## Abstract

Nepali is my language, and about 33 million people speak it, yet it has very few open datasets
and ready-to-use language tools. NepNLP is my attempt to help with that: an open-source toolkit
that brings four core NLP tools to Nepali. The four core NLP tools are news classification, sentiment analysis,
spell-checking and Nepali–English translation. Each tool has a lightweight baseline that runs on
any laptop without a GPU, and a path to a fine-tuned transformer for better accuracy. To measure
the news classifier honestly, I built a hand-labelled test set of 100 real news articles and
labelled each one twice, 12 days apart (intra-annotator Cohen's κ = 0.62). On this set, a
fine-tuned Nepali DistilBERT reaches 74.3% accuracy (macro-F1 0.718), slightly above a TF-IDF
baseline (73.0%, macro-F1 0.683). Most of the mistakes come from economy and technology news being
predicted as politics.

## 1. Introduction

Nepali is my language, and about 33 million people speak it. Yet when I started exploring natural
language processing, I noticed how little open data and tooling existed for it. Most NLP tools
assume English or a small number of high-resource languages, so I decided to build something
myself.

Honestly, the hardest part was not the code. It was finding enough labelled Nepali text to train
and test on, because most of what exists is scattered, small or not openly available. That shaped
how I built NepNLP. Every tool has a lightweight baseline that runs instantly on an ordinary
laptop, plus a path to a fine-tuned Hugging Face transformer for better accuracy. The whole system
runs with a single Docker command and works offline with sample data, so anyone can try it in
minutes.

I built it for researchers, developers and organizations working on Nepali language technology,
and for anyone who simply wants to try these tools without special hardware.

In this report I share three things:
1. **NepNLP**, an open-source toolkit with four Nepali NLP tools, romanized Nepali input and a
   text-normalization library (nepnorm).
2. **A hand-labelled gold test set** of 100 real Nepali news articles, which I labelled twice to
   check how consistent my own labels are.
3. **An honest evaluation** of a baseline and a fine-tuned transformer on that gold set, including
   where the models go wrong.

## 2. Related work

**Multilingual pre-trained models.** XLM-RoBERTa (Conneau et al., 2019) is a transformer
pre-trained on text in about 100 languages, including Nepali, and showed that one model can learn
useful representations across many languages. DistilBERT (Sanh et al., 2019) is a smaller, faster
version of BERT trained by knowledge distillation, which keeps most of the accuracy at a fraction
of the size. Sakonii/distilbert-base-nepali builds on both ideas: a DistilBERT-style model
pre-trained on Nepali text, which makes fine-tuning practical on ordinary hardware. I use it for
news classification.

**Machine translation.** NLLB-200 (NLLB Team et al., 2022) is a translation model for 200
languages, built to improve quality for low-resource languages, including Nepali. I use its
distilled 600M-parameter version for Nepali–English translation without further training.

**Resources for Nepali text.** Open word lists, such as the Nepali language data of the Tesseract
OCR project, are among the few freely licensed Nepali resources. I use it to build the
spell-checker's dictionary.

## 3. System overview

NepNLP offers four tools for Nepali text written in Devanagari: a news topic classifier, a
sentiment analyzer, a spell-checker and a Nepali–English translator. Because so much Nepali online
is typed in Latin letters, every tool also accepts romanized Nepali (for example, "timro naam ke
ho"), which a rule-based transliterator turns into Devanagari (तिम्रो नाम के हो).

The system is split into three services. A React web interface sends requests to a Java Spring Boot
API, which stores requests, results and user feedback in MongoDB. The API passes the text to a
Python FastAPI service that runs the language models. Keeping the models in their own Python
service lets the web application stay in Java while the models use the Python machine-learning
ecosystem. Users can mark a prediction as right or wrong, and I store this feedback so it can be
used for retraining later.

A standalone package, **nepnorm**, cleans real-world Nepali text before it reaches a model. It
runs five steps in order: Unicode normalization (NFC, removing zero-width characters, mapping `|`
to `।`), conversion of text typed in the legacy Preeti font, detecting the script of each word
(Devanagari, romanized Nepali, English or other), transliterating romanized Nepali, and spelling
correction based on aksharas (Devanagari syllable units). Each step records what it changed, so
the output can always be explained. nepnorm uses only the Python standard library.

The spell-checker uses a 15,000-word dictionary taken from the most frequent words in the
Tesseract OCR Nepali word list. Translation uses Meta's NLLB-200 (distilled, 600M parameters).

## 4. Data

### 4.1 Training data
Because labelled Nepali data is so limited, I gathered text from several openly available sources
and credit each of them in the acknowledgements. The news classifier was trained on two sources.
The first is 653 real articles collected from the public RSS feeds of two Nepali news sites,
Onlinekhabar and Ratopati. The scraper follows each site's robots.txt and crawl delay. These
articles were labelled automatically from the site's category and topic keywords (distant
supervision), not by hand, so some training labels are wrong. The collection is also unbalanced,
with far more politics than other topics. The second source is 560 seed sentences built from
templates, which add examples for the smaller topics. Together they form a training set of 1,213
examples across five topics.

### 4.2 Gold evaluation set
To get a number I could trust, I built a small test set by hand:
- I sampled 100 articles at random from a pool of 1,122 scraped articles, before any labels were
  attached, so the sample is not biased by the automatic labels.
- I labelled all 100 twice, 12 days apart (3 and 15 December 2026), in a different order, without
  looking at my first-round labels.
- Labels: राजनीति (politics), अर्थतन्त्र (economy), खेलकुद (sports), प्रविधि (technology),
  मनोरञ्जन (entertainment) and other.
- My two rounds agreed on 69 of the 100 articles (observed agreement 0.69; intra-annotator
  Cohen's κ = 0.62, 95% bootstrap CI 0.51–0.73).
- I then went back over the 31 disagreements and decided each one myself; in every case I kept
  my second-round label.
- Final gold label counts: राजनीति 28, other 26, अर्थतन्त्र 19, खेलकुद 10, प्रविधि 10, मनोरञ्जन 7.

**My labelling rules.**
- **राजनीति (politics):** politics, courts and diplomacy.
- **प्रविधि (technology):** technology, science and applications.
- **मनोरञ्जन (entertainment):** films, celebrities, music and everything else related to entertainment.
- **खेलकुद (sports):** sports, games, and news about sports people.
- **अर्थतन्त्र (economy):** the economy, tax and any other economic information.
- **other:** news with no political involvement that fits none of the topics above, such as
  weather, health and crime.

Most of my disagreements involved the "other" class. In 9 articles, a मनोरञ्जन label in my first
round became "other" in the second, and राजनीति and "other" swapped 4 times in each direction. In
contrast, I never changed a खेलकुद or अर्थतन्त्र label I had chosen in the first round. So the
boundaries were clear for sports and economy, but harder for general news such as crime,
accidents and religious events, which my rules place under "other".

Because one person (me) labelled the set twice, this is **intra-annotator** agreement, not
inter-annotator agreement.

## 5. Method

**Baseline.** Two TF-IDF feature sets are combined: word unigrams and bigrams, and character
n-grams of length 2 to 5 within word boundaries. Character n-grams help with Nepali, where one root
word appears with many suffixes. A logistic regression classifier with balanced class weights is
trained on these features.

**Transformer.** Sakonii/distilbert-base-nepali, a DistilBERT model pre-trained on Nepali text, was
fine-tuned for topic classification on a local CPU with `training/train_classifier.py`, using the
combined 1,213-article training set. Inputs are cut to 256 tokens; 20% of the data (stratified by
class, random seed 42) is held out, and the checkpoint with the best held-out macro-F1 is kept. A
Google Colab notebook (`training/notebooks/train_colab.ipynb`) is also included for anyone who
wants to train on a GPU.

**Evaluation.** Both models are tested on my gold set with the same script
(`scripts/eval_gold.py`). Articles labelled "other" are left out, because neither model has an
"other" class.

## 6. Results

Gold set, articles with one of the five topic labels ("other" excluded by the evaluation script):

| Model | Test set | n | Accuracy | Macro-F1 |
|---|---|---|---|---|
| Baseline (TF-IDF + char n-grams) | agreed only | 58 | 79.3% | 0.671 |
| Transformer (fine-tuned) | agreed only | 58 | 82.8% | 0.739 |
| Baseline (TF-IDF + char n-grams) | full adjudicated | 74 | 73.0% | 0.683 |
| Transformer (fine-tuned) | full adjudicated | 74 | 74.3% | 0.718 |

Per-class F1, full adjudicated set (n = 74):

| Class | Support | Baseline F1 | Transformer F1 |
|---|---|---|---|
| अर्थतन्त्र | 19 | 0.667 | 0.645 |
| खेलकुद | 10 | 0.800 | 0.870 |
| प्रविधि | 10 | 0.333 | 0.462 |
| मनोरञ्जन | 7 | 0.833 | 0.833 |
| राजनीति | 28 | 0.783 | 0.783 |

The transformer's main error on the full set: 9 of 19 अर्थतन्त्र and 5 of 10 प्रविधि articles were
predicted as राजनीति.

For comparison, on a random 20% held-out split of the training data (243 articles, from the same
sources and with the same automatic labels as the training data), the transformer scores 96.3%
accuracy and macro-F1 0.961.

The transformer does slightly better than the baseline on both test sets, but with only 58 and 74
test articles, a difference of 1 to 4 points is too small for me to be sure it is real.

What surprised me most is the gap between the two kinds of test. Both models score much lower on
my hand-labelled gold set than on the held-out split. The held-out articles came from the same
sources as the training data and carried the same automatic labels, so the models could do well
just by learning template patterns and keywords. The gold set is real news labelled by a person,
so I see it as the more honest measure.

Most errors are economy and technology articles predicted as politics. Many Nepali economy and
technology stories are about government decisions, ministers, bills and budgets, which use the
same words as political news, and the politics-heavy training data pulls the models towards that
class. Scores are also lower on the full adjudicated set than on the agreed-only set: the articles
I found hard to label turn out to be hard for the models too.

## 7. Limitations

I want to be open about what this work does not yet show:
- **Small test set.** The gold set has 100 articles, and only 74 have one of the five topics, so
  small differences between models are not reliable.
- **One annotator.** All gold labels are mine. I measured agreement between my own two rounds
  (intra-annotator), not between different people, so it does not show how other Nepali speakers
  would label the same articles.
- **Noisy, unbalanced training data.** Training labels were assigned automatically, and most
  training articles are about politics.
- **No "other" class.** The classifier always picks one of five topics, even for news that fits
  none of them; 26 of my 100 gold articles were of this kind.
- **Other tools not evaluated yet.** I have not yet tested the sentiment analyzer, spell-checker,
  transliterator or nepnorm on hand-labelled data.
- **Licence.** The NLLB-200 translation model may only be used for non-commercial purposes.

## 8. Conclusion and future work

Building NepNLP showed me that useful Nepali language tools can run on ordinary hardware, and that
the real obstacle for Nepali is data, not code. Testing on hand-labelled real news gave much lower
scores than the automatically labelled held-out data, which taught me why a human-labelled test
set matters so much.

This is just the beginning. Next, I would like to:
- **Grow the data:** collect and label more real Nepali text, especially economy and technology
  news, and real data for sentiment analysis.
- **Strengthen the evaluation:** invite a second annotator to measure inter-annotator agreement,
  and test the sentiment analyzer, spell-checker, transliterator and translator on hand-labelled
  data.
- **Try more models:** compare other pre-trained models (for example MuRIL, XLM-R and IndicBERT)
  and add an "other" class.
- **Share it:** publish the dataset and models, and put a live demo online.

I would love to grow NepNLP together with others who care about Nepali language technology,
especially around datasets and model evaluation. Your honest feedback, suggestions and critiques
would mean a lot to me.

## Acknowledgements

Because Nepali has so little open data, I relied on the generosity of many people and projects,
and I am grateful to all of them. This work builds on openly released models and data: NLLB-200 by
Meta AI, distilbert-base-nepali by Sakonii, and the Tesseract OCR Nepali word list. News articles
come from the public RSS feeds of Onlinekhabar and Ratopati, and all rights in that text remain
with the publishers. Thank you also to the open-source communities behind React, Vite, Spring
Boot, MongoDB, FastAPI, Hugging Face Transformers, PyTorch and scikit-learn.

The idea for NepNLP, the labelling rules and every gold-set label are my own. An AI assistant
(Claude, by Anthropic) helped me with parts of the code.

## References

- NLLB Team et al. (2022). No Language Left Behind: Scaling Human-Centered Machine Translation. arXiv:2207.04672.
- Sakonii. distilbert-base-nepali. Hugging Face model hub.
- Sanh, V. et al. (2019). DistilBERT, a distilled version of BERT. arXiv:1910.01108.
- Conneau, A. et al. (2019). Unsupervised Cross-lingual Representation Learning at Scale. arXiv:1911.02116.
- Tesseract OCR langdata (Nepali word list), Apache-2.0.
- Cohen, J. (1960). A coefficient of agreement for nominal scales. Educational and Psychological Measurement, 20(1).
