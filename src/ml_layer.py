"""Weak-signal baseline for the strategy agent.

The labeled history in data/signals.csv trains and evaluates the classifiers.
A second fit on all of that history scores data/new_signals.csv, which has no
labels. Category counts, high-urgency rows, and source trends for the draft
come from those predictions. Historical label counts are only a comparison,
unless the incoming file is empty and the run says it is falling back.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import train_test_split

RANDOM_STATE = 42
TEST_SIZE = 0.25
# Unigrams only: with 45 short notes, bigrams split the vocabulary so thinly
# that a holdout sat near chance and could not score a new batch.
NGRAM_RANGE = (1, 1)
# A source is anomalous only when its share of high-urgency signals is at least
# this multiple of its share of the batch, and it has several high-urgency rows.
ANOMALY_RATIO = 1.5
ANOMALY_MIN_HIGH = 3
# Floors sit above a uniform guess (0.20 for 5 categories, 0.33 for 3 urgency levels).
# A single 0.45 cutoff would mark every 5-class probability as low confidence.
CATEGORY_CONFIDENCE_FLOOR = 0.30
URGENCY_CONFIDENCE_FLOOR = 0.45

ALLOWED_SOURCES = {"slack", "support", "meeting", "metrics"}
ALLOWED_CATEGORIES = {"reliability", "onboarding", "performance", "security", "feature"}
ALLOWED_URGENCY = {"low", "medium", "high"}


def analyze_signals(history_path: Path, incoming_path: Path) -> dict[str, Any]:
    """Evaluate on labeled history, then aggregate predictions on new signals."""
    history = _load_labeled(history_path)
    texts = history["text"].tolist()
    print("[ml] historical evaluation on data/signals.csv")
    category_metrics = _train_and_evaluate(texts, history["category"].tolist(), "category")
    urgency_metrics = _train_and_evaluate(texts, history["urgency"].tolist(), "urgency")
    historical = _aggregate(history, "category", "urgency")
    historical["findings"] = _with_lead(
        "Historical baseline (labeled rows, comparison only):",
        _findings(len(history), historical),
    )

    incoming = _load_unlabeled(incoming_path)
    if incoming.empty:
        print("[ml] fallback: data/new_signals.csv is empty, so aggregates use historical labels")
        return _package(
            history=history,
            category_metrics=category_metrics,
            urgency_metrics=urgency_metrics,
            aggregates=historical,
            historical=historical,
            scored_rows=[],
            evidence_basis="historical_labels_fallback",
            evidence_rows=int(len(history)),
        )

    print("[ml] scoring fit: all labeled historical rows, then inference on data/new_signals.csv")
    category_model = _fit_text_model(texts, history["category"].tolist())
    urgency_model = _fit_text_model(texts, history["urgency"].tolist())
    scored = _score_incoming(incoming, category_model, urgency_model)
    predicted = _aggregate(scored, "predicted_category", "predicted_urgency")
    predicted["findings"] = _predicted_findings(history, historical, scored, predicted)

    _print_aggregates("ML-predicted new batch", predicted, scored)
    _print_aggregates("historical baseline (comparison only)", historical, history)
    return _package(
        history=history,
        category_metrics=category_metrics,
        urgency_metrics=urgency_metrics,
        aggregates=predicted,
        historical=historical,
        scored_rows=_scored_records(scored),
        evidence_basis="ml_predictions_on_new_signals",
        evidence_rows=int(len(scored)),
    )


def _package(
    *,
    history: pd.DataFrame,
    category_metrics: dict[str, Any],
    urgency_metrics: dict[str, Any],
    aggregates: dict[str, Any],
    historical: dict[str, Any],
    scored_rows: list[dict[str, Any]],
    evidence_basis: str,
    evidence_rows: int,
) -> dict[str, Any]:
    confidences = [row["category_confidence"] for row in scored_rows if row["category_confidence"] is not None]
    urgency_confidences = [row["urgency_confidence"] for row in scored_rows if row["urgency_confidence"] is not None]
    low_confidence = sum(1 for row in scored_rows if row["low_confidence"])
    return {
        "random_state": RANDOM_STATE,
        "test_size": TEST_SIZE,
        "historical_rows": int(len(history)),
        "incoming_rows": len(scored_rows),
        "evidence_rows": evidence_rows,
        "evidence_basis": evidence_basis,
        "scoring_fit": "all_labeled_historical_rows" if scored_rows else "not_fit",
        "confidence_floor": {
            "category": CATEGORY_CONFIDENCE_FLOOR,
            "urgency": URGENCY_CONFIDENCE_FLOOR,
        },
        "n_low_confidence": low_confidence,
        "mean_category_confidence": round(float(np.mean(confidences)), 4) if confidences else None,
        "mean_urgency_confidence": round(float(np.mean(urgency_confidences)), 4) if urgency_confidences else None,
        "models": {"category": category_metrics, "urgency": urgency_metrics},
        "scored_signals": scored_rows,
        "aggregates": aggregates,
        "historical_baseline": {
            "n_rows": int(len(history)),
            "top_categories": historical["top_categories"],
            "category_urgency": historical["category_urgency"],
            "high_urgency_count": historical["high_urgency_count"],
            "source_trends": historical["source_trends"],
            "source_anomalies": historical["source_anomalies"],
            "findings": historical["findings"],
        },
    }


def _load_labeled(csv_path: Path) -> pd.DataFrame:
    frame = pd.read_csv(csv_path, encoding="utf-8")
    required = {"id", "source", "text", "category", "urgency"}
    _require_columns(frame, required, csv_path.name)
    for column in ("source", "text", "category", "urgency"):
        frame[column] = frame[column].astype(str).str.strip()
    _reject_empty(frame, list(required), csv_path.name)
    _reject_duplicate_ids(frame, csv_path.name)
    _reject_unknown(frame, csv_path.name, categories=True, urgency=True)
    return frame


def _load_unlabeled(csv_path: Path) -> pd.DataFrame:
    if not csv_path.exists():
        print(f"[ml] fallback: {csv_path.name} is missing")
        return pd.DataFrame(columns=["id", "source", "text"])
    frame = pd.read_csv(csv_path, encoding="utf-8")
    required = {"id", "source", "text"}
    _require_columns(frame, required, csv_path.name)
    if frame.empty:
        return frame
    for column in ("source", "text"):
        frame[column] = frame[column].astype(str).str.strip()
    _reject_empty(frame, ["id", "source", "text"], csv_path.name)
    _reject_duplicate_ids(frame, csv_path.name)
    _reject_unknown(frame, csv_path.name, categories=False, urgency=False)
    return frame


def _require_columns(frame: pd.DataFrame, required: set[str], name: str) -> None:
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"{name} is missing columns: {sorted(missing)}")


def _reject_empty(frame: pd.DataFrame, columns: list[str], name: str) -> None:
    if frame[columns].astype(str).apply(lambda series: series.str.strip().eq("")).any().any():
        raise ValueError(f"{name} has empty required fields")
    if frame[columns].isna().any().any():
        raise ValueError(f"{name} has empty required fields")


def _reject_duplicate_ids(frame: pd.DataFrame, name: str) -> None:
    if frame["id"].duplicated().any():
        raise ValueError(f"{name} has duplicate ids")


def _reject_unknown(frame: pd.DataFrame, name: str, *, categories: bool, urgency: bool) -> None:
    unknown_sources = set(frame["source"].unique()) - ALLOWED_SOURCES
    unknown_categories = set(frame["category"].unique()) - ALLOWED_CATEGORIES if categories else set()
    unknown_urgency = set(frame["urgency"].unique()) - ALLOWED_URGENCY if urgency else set()
    if unknown_sources or unknown_categories or unknown_urgency:
        raise ValueError(
            f"{name} has values outside the expected sets: "
            f"sources={sorted(unknown_sources)} categories={sorted(unknown_categories)} "
            f"urgency={sorted(unknown_urgency)}"
        )


def _train_and_evaluate(texts: list[str], labels: list[str], task_name: str) -> dict[str, Any]:
    """Fit TF-IDF + logistic regression on a stratified holdout and print scores."""
    counts = pd.Series(labels).value_counts()
    rare = counts[counts < 2]
    if not rare.empty:
        names = ", ".join(f"{name} ({int(count)})" for name, count in rare.items())
        raise ValueError(f"{task_name} cannot be stratified; classes with under 2 rows: {names}")

    x_train, x_test, y_train, y_test = train_test_split(
        texts,
        labels,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=labels,
        shuffle=True,
    )
    vectorizer, classifier = _fit_text_model(x_train, y_train)
    predictions = classifier.predict(vectorizer.transform(x_test))
    label_names = sorted(set(labels))
    accuracy = round(float(accuracy_score(y_test, predictions)), 4)
    weighted_f1 = round(
        float(f1_score(y_test, predictions, labels=label_names, average="weighted", zero_division=0)),
        4,
    )
    report = classification_report(y_test, predictions, labels=label_names, zero_division=0)
    print(f"[ml] {task_name} model: TfidfVectorizer + LogisticRegression")
    print(f"[ml] {task_name} split: train {len(y_train)} / test {len(y_test)} (stratified, seed {RANDOM_STATE})")
    print(f"[ml] {task_name} accuracy: {accuracy:.4f}")
    print(f"[ml] {task_name} f1_weighted: {weighted_f1:.4f}")
    print(report.rstrip())
    return {
        "estimator": "TfidfVectorizer+LogisticRegression",
        "evaluation_set": "historical_holdout",
        "accuracy": accuracy,
        "f1_weighted": weighted_f1,
        "classification_report": report.strip(),
        "n_train": int(len(y_train)),
        "n_test": int(len(y_test)),
        "labels": label_names,
    }


def _fit_text_model(texts: list[str], labels: list[str]) -> tuple[TfidfVectorizer, LogisticRegression]:
    vectorizer = TfidfVectorizer(ngram_range=NGRAM_RANGE, min_df=1)
    classifier = LogisticRegression(max_iter=2000, random_state=RANDOM_STATE, solver="lbfgs")
    classifier.fit(vectorizer.fit_transform(texts), labels)
    return vectorizer, classifier


def _score_incoming(
    incoming: pd.DataFrame,
    category_model: tuple[TfidfVectorizer, LogisticRegression],
    urgency_model: tuple[TfidfVectorizer, LogisticRegression],
) -> pd.DataFrame:
    scored = incoming.copy()
    categories, category_confidence = _predict(category_model, scored["text"].tolist())
    urgencies, urgency_confidence = _predict(urgency_model, scored["text"].tolist())
    scored["predicted_category"] = categories
    scored["predicted_urgency"] = urgencies
    scored["category_confidence"] = category_confidence
    scored["urgency_confidence"] = urgency_confidence
    scored["low_confidence"] = (scored["category_confidence"] < CATEGORY_CONFIDENCE_FLOOR) | (
        scored["urgency_confidence"] < URGENCY_CONFIDENCE_FLOOR
    )
    return scored


def _predict(
    model: tuple[TfidfVectorizer, LogisticRegression],
    texts: list[str],
) -> tuple[list[str], list[float]]:
    vectorizer, classifier = model
    probabilities = classifier.predict_proba(vectorizer.transform(texts))
    indexes = np.argmax(probabilities, axis=1)
    labels = [str(classifier.classes_[index]) for index in indexes]
    confidence = [round(float(probabilities[row, index]), 4) for row, index in enumerate(indexes)]
    return labels, confidence


def _scored_records(scored: pd.DataFrame) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for record in scored.itertuples(index=False):
        rows.append(
            {
                "id": int(record.id),
                "source": str(record.source),
                "text": str(record.text),
                "predicted_category": str(record.predicted_category),
                "predicted_urgency": str(record.predicted_urgency),
                "category_confidence": float(record.category_confidence),
                "urgency_confidence": float(record.urgency_confidence),
                "low_confidence": bool(record.low_confidence),
            }
        )
    rows.sort(key=lambda row: row["id"])
    return rows


def _aggregate(frame: pd.DataFrame, category_column: str, urgency_column: str) -> dict[str, Any]:
    """Summarize clusters, high-urgency rows, and source concentration."""
    n_rows = int(len(frame))
    if n_rows == 0:
        return {
            "top_categories": [],
            "category_urgency": [],
            "high_urgency_count": 0,
            "global_high_rate": 0.0,
            "high_urgency_items": [],
            "source_trends": [],
            "source_anomalies": [],
            "anomaly_rule": (
                f"high_share >= {ANOMALY_RATIO} * volume_share and high_count >= {ANOMALY_MIN_HIGH}"
            ),
            "findings": [],
        }

    high_flags = frame[urgency_column].eq("high").to_numpy()
    high_total = int(np.sum(high_flags))
    global_high_rate = float(np.mean(high_flags))
    category_rows: list[dict[str, Any]] = []
    for category, group in frame.groupby(category_column, sort=True):
        count = int(len(group))
        high_count = int(group[urgency_column].eq("high").sum())
        category_rows.append(
            {
                "category": str(category),
                "count": count,
                "share": round(count / n_rows, 4),
                "high_count": high_count,
                "high_rate": round(high_count / count, 4),
            }
        )
    by_urgency = sorted(
        category_rows,
        key=lambda row: (row["high_count"], row["high_rate"], row["count"]),
        reverse=True,
    )
    by_volume = sorted(category_rows, key=lambda row: (row["count"], row["category"]), reverse=True)

    high_items: list[dict[str, Any]] = []
    for record in frame.loc[frame[urgency_column].eq("high")].itertuples(index=False):
        item = {
            "id": int(record.id),
            "source": str(record.source),
            "category": str(getattr(record, category_column)),
            "text": str(record.text),
        }
        if hasattr(record, "category_confidence"):
            item["category_confidence"] = float(record.category_confidence)
            item["urgency_confidence"] = float(record.urgency_confidence)
        high_items.append(item)
    high_items.sort(key=lambda item: item["id"])

    trends: list[dict[str, Any]] = []
    for source, group in frame.groupby("source", sort=True):
        volume = int(len(group))
        high_count = int(group[urgency_column].eq("high").sum())
        volume_share = volume / n_rows
        high_share = high_count / high_total if high_total else 0.0
        anomalous = high_count >= ANOMALY_MIN_HIGH and high_share >= volume_share * ANOMALY_RATIO
        trends.append(
            {
                "source": str(source),
                "volume": volume,
                "volume_share": round(volume_share, 4),
                "high_count": high_count,
                "high_share": round(high_share, 4),
                "gap": round(high_share - volume_share, 4),
                "anomalous": bool(anomalous),
            }
        )
    trends.sort(key=lambda row: row["gap"], reverse=True)
    return {
        "top_categories": by_volume,
        "category_urgency": by_urgency,
        "high_urgency_count": high_total,
        "global_high_rate": round(global_high_rate, 4),
        "high_urgency_items": high_items,
        "source_trends": trends,
        "source_anomalies": [row for row in trends if row["anomalous"]],
        "anomaly_rule": (
            f"high_share >= {ANOMALY_RATIO} * volume_share and high_count >= {ANOMALY_MIN_HIGH}"
        ),
        "findings": _findings(n_rows, {
            "top_categories": by_volume,
            "category_urgency": by_urgency,
            "high_urgency_count": high_total,
            "source_anomalies": [row for row in trends if row["anomalous"]],
        }),
    }


def _findings(n_rows: int, aggregates: dict[str, Any]) -> list[str]:
    findings: list[str] = []
    by_volume = aggregates["top_categories"]
    by_urgency = aggregates["category_urgency"]
    high_total = aggregates["high_urgency_count"]
    if by_volume:
        largest = by_volume[0]
        findings.append(
            f"{largest['category']} is the largest category at {largest['count']} of {n_rows} signals "
            f"({_percent(largest['share'])})."
        )
    if by_urgency:
        strongest = by_urgency[0]
        findings.append(
            f"{strongest['category']} has the strongest high-urgency cluster: {strongest['high_count']} of "
            f"{strongest['count']} signals in that category are high urgency."
        )
    findings.append(
        f"{high_total} of {n_rows} signals are high urgency. Strategy changes should cite these aggregates, "
        "not a single row."
    )
    anomalies = aggregates["source_anomalies"]
    if not anomalies:
        findings.append("No source concentration crossed the anomaly threshold.")
        return findings
    for anomaly in anomalies:
        findings.append(
            f"Source anomaly on {anomaly['source']}: {anomaly['high_count']} of {high_total} high-urgency "
            f"signals ({_percent(anomaly['high_share'])}) versus {_percent(anomaly['volume_share'])} of sample volume."
        )
    return findings


def _predicted_findings(
    history: pd.DataFrame,
    historical: dict[str, Any],
    scored: pd.DataFrame,
    predicted: dict[str, Any],
) -> list[str]:
    low_confidence = int(scored["low_confidence"].sum())
    hist_largest = historical["top_categories"][0]
    new_largest = predicted["top_categories"][0]
    lead = (
        "Evidence basis: ML-predicted labels on the new unlabeled batch (data/new_signals.csv). "
        f"The scoring model was refit on all {len(history)} labeled historical rows. "
        "Holdout metrics measure that model; they are not labels for this batch."
    )
    comparison = (
        f"Historical baseline comparison: labeled history has {hist_largest['category']} as its largest "
        f"category ({hist_largest['count']} of {len(history)}, {_percent(hist_largest['share'])}). "
        f"The largest ML-predicted category on the new batch is {new_largest['category']} "
        f"({new_largest['count']} of {len(scored)})."
    )
    confidence = (
        f"{low_confidence} of {len(scored)} scored rows sit below a floor of "
        f"{CATEGORY_CONFIDENCE_FLOOR:.2f} for category or {URGENCY_CONFIDENCE_FLOOR:.2f} for urgency. "
        "Rows under the floor stay inside the ML-predicted counts and are flagged rather than relabeled."
    )
    body = _findings(len(scored), predicted)
    return [lead, comparison, confidence, *body]


def _with_lead(lead: str, findings: list[str]) -> list[str]:
    return [lead, *findings]


def _print_aggregates(title: str, aggregates: dict[str, Any], frame: pd.DataFrame) -> None:
    print(f"[ml] {title}: {len(frame)} rows")
    for row in aggregates["top_categories"]:
        print(f"[ml]   category {row['category']}: {row['count']} ({_percent(row['share'])})")
    print(f"[ml]   high-urgency items: {aggregates['high_urgency_count']}")
    for item in aggregates["high_urgency_items"][:3]:
        confidence = ""
        if "category_confidence" in item:
            confidence = f" p={item['category_confidence']:.2f}/{item['urgency_confidence']:.2f}"
        print(f"[ml]     #{item['id']} {item['source']} {item['category']}{confidence}: {item['text']}")
    remaining = aggregates["high_urgency_count"] - min(3, aggregates["high_urgency_count"])
    if remaining > 0:
        print(f"[ml]     ... {remaining} more high-urgency rows are in the audit log")
    print("[ml]   source trends (high-urgency share minus volume share)")
    for row in aggregates["source_trends"]:
        marker = " anomaly" if row["anomalous"] else ""
        print(
            f"[ml]     {row['source']}: gap {row['gap'] * 100:+.1f} pp "
            f"(high {_percent(row['high_share'])}, volume {_percent(row['volume_share'])}){marker}"
        )
    for finding in aggregates["findings"]:
        print(f"[ml]   finding: {finding}")


def _percent(value: float) -> str:
    return f"{value * 100:.1f}%"
