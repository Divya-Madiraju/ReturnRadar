"""Section 11: Locally executable hybrid TF-IDF + lexicon NLP sentiment & complaint classifier."""

import re
import uuid
from collections import Counter, defaultdict
from datetime import UTC
from decimal import Decimal
from functools import lru_cache
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.catalog import Product, ProductCategory
from app.models.intelligence import CustomerFeedback, ProductReview

_POSITIVE_LEXICON: dict[str, float] = {
    "great": 0.8,
    "excellent": 0.9,
    "perfect": 0.9,
    "love": 0.85,
    "reliable": 0.75,
    "reliably": 0.75,
    "sturdy": 0.75,
    "accurate": 0.75,
    "comfortable": 0.75,
    "satisfied": 0.7,
    "fast": 0.55,
    "smooth": 0.65,
    "good": 0.65,
    "clean": 0.5,
    "works": 0.55,
    "matches": 0.6,
    "expectations": 0.4,
    "recommend": 0.8,
}

_NEGATIVE_LEXICON: dict[str, float] = {
    "broken": -0.95,
    "defective": -0.95,
    "damaged": -0.9,
    "cracked": -0.9,
    "shattered": -0.95,
    "crushed": -0.85,
    "torn": -0.8,
    "leaked": -0.85,
    "dead": -0.9,
    "failure": -0.9,
    "failed": -0.85,
    "distortion": -0.75,
    "poor": -0.8,
    "flimsy": -0.85,
    "frayed": -0.8,
    "weak": -0.7,
    "wrong": -0.75,
    "tight": -0.55,
    "smaller": -0.5,
    "larger": -0.45,
    "mismatch": -0.8,
    "differed": -0.65,
    "late": -0.75,
    "delayed": -0.75,
    "incompatible": -0.85,
    "missing": -0.75,
    "stopped": -0.75,
    "unusable": -0.9,
    "disappointed": -0.85,
    "issues": -0.65,
    "problem": -0.65,
    "terrible": -0.95,
    "awful": -0.95,
    "cheap": -0.7,
}

_NEGATORS = {
    "not", "never", "no", "didnt", "didn't", "doesnt", "doesn't", "hardly", "lack", "lacked",
}
_INTENSIFIERS = {"very", "extremely", "noticeably", "far", "completely", "severely", "repeatedly"}

_COMPLAINT_RULES: list[tuple[str, tuple[str, ...]]] = [
    (
        "packaging_damage",
        (
            "cracked",
            "shattered",
            "crushed",
            "torn",
            "leaked",
            "cushioning",
            "packaging",
            "carton",
            "parcel",
            "box",
            "damaged",
        ),
    ),
    (
        "sizing_fit",
        ("size", "sizing", "tight", "loose", "fit", "smaller", "larger", "shoulders", "waist"),
    ),
    (
        "delivery_delay",
        ("late", "delayed", "carrier", "window", "promised", "days past", "arrived late"),
    ),
    (
        "description_mismatch",
        ("description", "described", "photos", "specifications", "listing", "differed", "color"),
    ),
    (
        "compatibility",
        ("incompatible", "compatible", "recognize", "connector", "voltage", "port", "workstation"),
    ),
    (
        "product_quality",
        (
            "defective",
            "broken",
            "stopped",
            "failure",
            "distortion",
            "flimsy",
            "frayed",
            "stitching",
            "poor",
            "quality",
            "dead",
        ),
    ),
]

_STOPWORDS = {
    "the",
    "and",
    "was",
    "for",
    "with",
    "after",
    "that",
    "this",
    "from",
    "into",
    "synthetic",
    "test",
    "data",
    "item",
    "product",
}


@lru_cache(maxsize=1)
def _get_tfidf_classifier() -> tuple[TfidfVectorizer, LogisticRegression]:
    """Train a lightweight local TF-IDF logistic model on curated return/review anchors."""
    corpus = [
        ("Item arrived shattered cracked box crushed packaging damaged", -1),
        ("Defective unit stopped powering on audio distortion failure", -1),
        ("Size ran too tight smaller sizing chart missing wrong fit", -1),
        ("Specifications differed from listing photos not as described", -1),
        ("Carrier delayed delivery six days late past window", -1),
        ("Incompatible connector voltage failed to recognize monitor", -1),
        ("Stitching frayed flimsy poor build quality disappointed", -1),
        ("No longer needed item ordered duplicate alternative", 0),
        ("Changed mind about style color okay overall", 0),
        ("Average performance works fine as expected", 0),
        ("Excellent sturdy build works reliably accurate sizing love it", 1),
        ("Perfect fit fast delivery matches description great quality", 1),
        ("Clean packaging reliable performance very satisfied recommend", 1),
    ]
    texts = [t for t, _ in corpus]
    labels = [y for _, y in corpus]
    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=1)
    x = vec.fit_transform(texts)
    clf = LogisticRegression(max_iter=500, random_state=42)
    clf.fit(x, labels)
    return vec, clf


def analyze_sentiment_text(text: str, *, rating: int | None = None) -> dict[str, Any]:
    """Classify text sentiment, complaint theme, and salient keywords offline."""
    cleaned = re.sub(r"\[?SYNTHETIC[_ ]TEST[_ ]DATA\]?:?", " ", text, flags=re.IGNORECASE)
    tokens = re.findall(r"[a-zA-Z']+", cleaned.lower())

    lex_sum = 0.0
    hits = 0
    keywords: list[str] = []
    for idx, tok in enumerate(tokens):
        negated = idx > 0 and tokens[idx - 1] in _NEGATORS
        if not negated and idx > 1 and tokens[idx - 2] in _NEGATORS:
            negated = True
        boost = 1.3 if (idx > 0 and tokens[idx - 1] in _INTENSIFIERS) else 1.0

        val = 0.0
        if tok in _POSITIVE_LEXICON:
            val = _POSITIVE_LEXICON[tok]
            keywords.append(tok)
        elif tok in _NEGATIVE_LEXICON:
            val = _NEGATIVE_LEXICON[tok]
            keywords.append(tok)

        if val != 0.0:
            if negated:
                val = -val * 0.75
            lex_sum += val * boost
            hits += 1

    lex_score = float(np.tanh(lex_sum / max(1.0, hits * 0.75))) if hits else 0.0

    vec, clf = _get_tfidf_classifier()
    probs = clf.predict_proba(vec.transform([cleaned]))[0]
    classes = list(clf.classes_)
    # Expected class score in [-1, 1]
    ml_score = sum(float(c) * float(p) for c, p in zip(classes, probs, strict=False))

    combined = 0.62 * lex_score + 0.38 * ml_score
    if rating is not None:
        rating_norm = (rating - 3) / 2.0
        combined = 0.7 * combined + 0.3 * rating_norm

    score = max(-0.99, min(0.99, round(combined, 4)))
    if score <= -0.18:
        label = "negative"
    elif score >= 0.20:
        label = "positive"
    else:
        label = "neutral"

    lower_txt = cleaned.lower()
    complaint_cat = "positive_experience" if label == "positive" else "general_dissatisfaction"
    best_matches = 0
    for cat_name, kws in _COMPLAINT_RULES:
        m = sum(1 for kw in kws if kw in lower_txt)
        if m > best_matches:
            best_matches = m
            complaint_cat = cat_name

    dedup_kw = list(
        dict.fromkeys(
            [
                t
                for t in keywords
                if t not in _STOPWORDS
            ]
            + [
                t
                for t in tokens
                if len(t) >= 5 and t not in _STOPWORDS and t not in keywords
            ]
        )
    )[:6]

    return {
        "sentiment_label": label,
        "sentiment_score": score,
        "complaint_category": complaint_cat,
        "keywords": dedup_kw,
    }


def ingest_customer_feedback(
    db: Session,
    *,
    customer_id: uuid.UUID,
    product_id: uuid.UUID,
    feedback_text: str,
    return_request_id: uuid.UUID | None = None,
    channel: str = "return_portal",
) -> dict[str, Any]:
    """Classify and persist new customer feedback in PostgreSQL."""
    nlp = analyze_sentiment_text(feedback_text)
    fb = CustomerFeedback(
        return_request_id=return_request_id,
        customer_id=customer_id,
        product_id=product_id,
        feedback_text=feedback_text,
        sentiment_label=nlp["sentiment_label"],
        sentiment_score=Decimal(f"{nlp['sentiment_score']:.4f}"),
        complaint_category=nlp["complaint_category"],
        channel=channel,
        is_synthetic=False,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return {
        "id": str(fb.id),
        "customer_id": str(fb.customer_id),
        "product_id": str(fb.product_id),
        "return_request_id": str(fb.return_request_id) if fb.return_request_id else None,
        "feedback_text": fb.feedback_text,
        "sentiment_label": fb.sentiment_label,
        "sentiment_score": float(fb.sentiment_score),
        "complaint_category": fb.complaint_category,
        "channel": fb.channel,
        "keywords": nlp["keywords"],
        "created_at": fb.created_at.isoformat(),
    }


def reclassify_stored_feedback(db: Session) -> dict[str, Any]:
    """Run local NLP classifier across stored feedback & reviews."""
    fbs = db.scalars(select(CustomerFeedback)).all()
    for fb in fbs:
        nlp = analyze_sentiment_text(fb.feedback_text)
        fb.sentiment_label = nlp["sentiment_label"]
        fb.sentiment_score = Decimal(f"{nlp['sentiment_score']:.4f}")
        fb.complaint_category = nlp["complaint_category"]

    reviews = db.scalars(select(ProductReview)).all()
    for rev in reviews:
        nlp = analyze_sentiment_text(rev.review_text, rating=rev.rating)
        rev.sentiment_label = nlp["sentiment_label"]
        rev.sentiment_score = Decimal(f"{nlp['sentiment_score']:.4f}")

    db.commit()
    return {"feedback_reclassified": len(fbs), "reviews_reclassified": len(reviews)}


def compute_feedback_and_review_analytics(
    db: Session,
    *,
    product_id: uuid.UUID | None = None,
    sentiment_label: str | None = None,
    complaint_category: str | None = None,
) -> dict[str, Any]:
    """Aggregate sentiment distributions, complaint themes, SKU dissatisfaction, & trends."""
    fb_stmt = (
        select(
            CustomerFeedback,
            Product.sku,
            Product.name.label("product_name"),
            ProductCategory.name.label("category_name"),
        )
        .join(Product, CustomerFeedback.product_id == Product.id)
        .join(ProductCategory, Product.category_id == ProductCategory.id)
        .order_by(desc(CustomerFeedback.created_at))
    )
    if product_id:
        fb_stmt = fb_stmt.where(CustomerFeedback.product_id == product_id)
    if sentiment_label:
        fb_stmt = fb_stmt.where(CustomerFeedback.sentiment_label == sentiment_label)
    if complaint_category:
        fb_stmt = fb_stmt.where(CustomerFeedback.complaint_category == complaint_category)
    fb_rows = db.execute(fb_stmt).all()

    rev_stmt = (
        select(
            ProductReview,
            Product.sku,
            Product.name.label("product_name"),
            ProductCategory.name.label("category_name"),
        )
        .join(Product, ProductReview.product_id == Product.id)
        .join(ProductCategory, Product.category_id == ProductCategory.id)
        .order_by(desc(ProductReview.reviewed_at))
    )
    if product_id:
        rev_stmt = rev_stmt.where(ProductReview.product_id == product_id)
    if sentiment_label:
        rev_stmt = rev_stmt.where(ProductReview.sentiment_label == sentiment_label)
    rev_rows = db.execute(rev_stmt).all()

    sentiment_counts: Counter[str] = Counter()
    complaint_stats: dict[str, dict[str, Any]] = {}
    sku_stats: dict[uuid.UUID, dict[str, Any]] = {}
    monthly_buckets: dict[str, dict[str, int]] = defaultdict(
        lambda: {"negative": 0, "neutral": 0, "positive": 0}
    )
    scores: list[float] = []

    feedback_items: list[dict[str, Any]] = []
    for row in fb_rows:
        fb = row.CustomerFeedback
        sc = float(fb.sentiment_score)
        scores.append(sc)
        sentiment_counts[fb.sentiment_label] += 1

        c_entry = complaint_stats.setdefault(
            fb.complaint_category,
            {"complaint_category": fb.complaint_category, "count": 0, "score_sum": 0.0},
        )
        c_entry["count"] += 1
        c_entry["score_sum"] += sc

        s_entry = sku_stats.setdefault(
            fb.product_id,
            {
                "product_id": str(fb.product_id),
                "sku": row.sku,
                "product_name": row.product_name,
                "category": row.category_name,
                "feedback_count": 0,
                "negative_count": 0,
                "score_sum": 0.0,
                "complaints": Counter(),
                "review_ratings": [],
            },
        )
        s_entry["feedback_count"] += 1
        if fb.sentiment_label == "negative":
            s_entry["negative_count"] += 1
        s_entry["score_sum"] += sc
        s_entry["complaints"][fb.complaint_category] += 1

        dt = fb.created_at if fb.created_at.tzinfo else fb.created_at.replace(tzinfo=UTC)
        monthly_buckets[dt.strftime("%Y-%m")][fb.sentiment_label] += 1

        if len(feedback_items) < 100:
            feedback_items.append(
                {
                    "id": str(fb.id),
                    "product_id": str(fb.product_id),
                    "sku": row.sku,
                    "product_name": row.product_name,
                    "category": row.category_name,
                    "feedback_text": fb.feedback_text,
                    "sentiment_label": fb.sentiment_label,
                    "sentiment_score": round(sc, 3),
                    "complaint_category": fb.complaint_category,
                    "channel": fb.channel,
                    "created_at": fb.created_at.isoformat(),
                }
            )

    review_ratings: list[int] = []
    review_items: list[dict[str, Any]] = []
    for row in rev_rows:
        rev = row.ProductReview
        review_ratings.append(rev.rating)
        if rev.product_id in sku_stats:
            sku_stats[rev.product_id]["review_ratings"].append(rev.rating)
        if len(review_items) < 60:
            review_items.append(
                {
                    "id": str(rev.id),
                    "product_id": str(rev.product_id),
                    "sku": row.sku,
                    "product_name": row.product_name,
                    "rating": rev.rating,
                    "title": rev.title,
                    "review_text": rev.review_text,
                    "sentiment_label": rev.sentiment_label,
                    "sentiment_score": round(float(rev.sentiment_score), 3),
                    "verified_purchase": rev.verified_purchase,
                    "reviewed_at": rev.reviewed_at.isoformat(),
                }
            )

    complaint_breakdown = [
        {
            "complaint_category": k,
            "count": v["count"],
            "avg_sentiment": round(v["score_sum"] / max(1, v["count"]), 3),
        }
        for k, v in sorted(complaint_stats.items(), key=lambda kv: kv[1]["count"], reverse=True)
    ]

    product_dissatisfaction: list[dict[str, Any]] = []
    for entry in sku_stats.values():
        neg_pct = round(entry["negative_count"] / max(1, entry["feedback_count"]) * 100.0, 1)
        avg_sc = round(entry["score_sum"] / max(1, entry["feedback_count"]), 3)
        avg_rat = (
            round(sum(entry["review_ratings"]) / len(entry["review_ratings"]), 2)
            if entry["review_ratings"]
            else None
        )
        top_theme = entry["complaints"].most_common(1)[0][0] if entry["complaints"] else "general"
        product_dissatisfaction.append(
            {
                "product_id": entry["product_id"],
                "sku": entry["sku"],
                "product_name": entry["product_name"],
                "category": entry["category"],
                "feedback_count": entry["feedback_count"],
                "negative_count": entry["negative_count"],
                "negative_share_pct": neg_pct,
                "avg_sentiment": avg_sc,
                "avg_review_rating": avg_rat,
                "top_complaint_theme": top_theme,
            }
        )
    product_dissatisfaction.sort(
        key=lambda x: (x["negative_count"], x["negative_share_pct"]), reverse=True
    )

    trends = [
        {
            "month": m,
            "negative": c["negative"],
            "neutral": c["neutral"],
            "positive": c["positive"],
            "total": c["negative"] + c["neutral"] + c["positive"],
            "negative_rate_pct": round(
                c["negative"] / max(1, c["negative"] + c["neutral"] + c["positive"]) * 100.0, 1
            ),
        }
        for m, c in sorted(monthly_buckets.items())
    ]

    total_fb = len(fb_rows)
    neg_cnt = sentiment_counts.get("negative", 0)
    return {
        "summary": {
            "total_feedback": total_fb,
            "total_reviews": len(rev_rows),
            "negative_count": neg_cnt,
            "neutral_count": sentiment_counts.get("neutral", 0),
            "positive_count": sentiment_counts.get("positive", 0),
            "negative_feedback_pct": round((neg_cnt / total_fb * 100.0) if total_fb else 0.0, 1),
            "avg_sentiment_score": round(sum(scores) / len(scores), 3) if scores else 0.0,
            "avg_review_rating": (
                round(sum(review_ratings) / len(review_ratings), 2) if review_ratings else 0.0
            ),
        },
        "complaint_breakdown": complaint_breakdown,
        "product_dissatisfaction": product_dissatisfaction[:20],
        "monthly_trends": trends,
        "feedback_items": feedback_items,
        "review_items": review_items,
    }
