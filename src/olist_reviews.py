"""Offline language audit and rating-proxy benchmark. Export aggregate metrics only."""
import argparse
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
from langdetect import DetectorFactory, detect
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.pipeline import make_pipeline

from import_olist import ROOT


def evaluate(path: Path) -> dict:
    with ZipFile(path) as source:
        reviews = pd.read_csv(source.open("olist_order_reviews_dataset.csv"),
                              usecols=["review_comment_message", "review_score", "review_answer_timestamp"])
    reviews = reviews.dropna().sort_values("review_answer_timestamp")
    reviews["text"] = (reviews.review_comment_message.str.lower().str.normalize("NFC")
                       .str.replace(r"\s+", " ", regex=True).str.strip())
    reviews = reviews[reviews.text.str.len() > 0].drop_duplicates("text")
    DetectorFactory.seed = 42
    sample = reviews[reviews.text.str.len() >= 60].text.sample(300, random_state=42)
    languages = Counter(detect(text) for text in sample)
    binary = reviews[reviews.review_score.ne(3)]
    labels = binary.review_score.ge(4).astype(int)
    train = binary.review_answer_timestamp.lt("2018-05-01")
    model = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=4, strip_accents="unicode"),
                          LogisticRegression(max_iter=500, class_weight="balanced"))
    model.fit(binary.text[train], labels[train])
    predicted = model.predict(binary.text[~train])
    return {
        "language_sample": dict(languages),
        "language_sample_size": len(sample),
        "train_count": int(train.sum()),
        "test_count": int((~train).sum()),
        "proxy_macro_f1": f1_score(labels[~train], predicted, average="macro"),
        "majority_macro_f1": f1_score(labels[~train], [labels[train].mode()[0]] * int((~train).sum()), average="macro"),
        "confusion_matrix_low_high": confusion_matrix(labels[~train], predicted).tolist()
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    metrics = evaluate(parser.parse_args().archive)
    (ROOT / "web/data/olist-reviews.json").write_text(json.dumps(metrics, indent=2))
    print(metrics)
