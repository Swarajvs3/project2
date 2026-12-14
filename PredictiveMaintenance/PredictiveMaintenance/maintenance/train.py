import json

import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import precision_score, recall_score, roc_auc_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline

from .config import ALERT_THRESHOLD, MODEL_PATH
from .features import FEATURE_COLUMNS, add_features
from .simulator import generate_history


def train() -> dict:
    data = add_features(generate_history())
    features, target = data[FEATURE_COLUMNS], data["failure_24h"]

    # Split by machine so the test set only contains machines the model has never seen.
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=7)
    train_rows, test_rows = next(splitter.split(features, target, groups=data["machine_id"]))

    model = make_pipeline(
        SimpleImputer(strategy="median"),
        RandomForestClassifier(
            n_estimators=150,
            min_samples_leaf=5,
            class_weight="balanced_subsample",
            n_jobs=-1,
            random_state=7,
        ),
    )
    model.fit(features.iloc[train_rows], target.iloc[train_rows])

    probabilities = model.predict_proba(features.iloc[test_rows])[:, 1]
    flagged = probabilities >= ALERT_THRESHOLD
    actual = target.iloc[test_rows]

    forest = model.steps[-1][1]
    importance = sorted(zip(FEATURE_COLUMNS, forest.feature_importances_), key=lambda x: -x[1])

    metrics = {
        "roc_auc": round(float(roc_auc_score(actual, probabilities)), 4),
        "precision_at_threshold": round(float(precision_score(actual, flagged, zero_division=0)), 4),
        "recall_at_threshold": round(float(recall_score(actual, flagged, zero_division=0)), 4),
        "threshold": ALERT_THRESHOLD,
        "failure_rate": round(float(target.mean()), 4),
        "train_rows": int(len(train_rows)),
        "test_rows": int(len(test_rows)),
        "top_features": [name for name, _ in importance[:5]],
    }

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    MODEL_PATH.with_suffix(".json").write_text(json.dumps(metrics, indent=2))
    return metrics


if __name__ == "__main__":
    print(json.dumps(train(), indent=2))
