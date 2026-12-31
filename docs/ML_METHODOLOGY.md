# ReturnRadar Machine Learning & Analytics Methodology

ReturnRadar executes all machine learning, forecasting, anomaly detection, risk scoring, and natural language processing locally with open-source Python scientific libraries (`scikit-learn`, `xgboost`, `statsmodels`, `pandas`, `numpy`, `scipy`, `matplotlib`, `joblib`), requiring zero external commercial AI keys.

## 1. Return Probability Prediction (`app/ml/return_predictor.py`, `app/ml/feature_engineering.py`)

### Leak-Free Feature Engineering
Order-item observations are transformed into point-in-time historical features without future leakage:
- **16 Numeric Features (`NUMERIC_FEATURES`)**: `unit_price`, `order_quantity`, `discount_ratio`, `delivery_duration_days`, `product_rating`, `description_accuracy_score`, `has_sizing_chart`, `supplier_reliability_score`, `customer_account_age_days`, `customer_prior_orders`, `customer_prior_return_rate`, `product_prior_orders`, `product_prior_return_rate`, `product_prior_defect_rate`, `category_prior_return_rate`, `shipping_cost`.
- **5 Categorical Features (`CATEGORICAL_FEATURES`)**: `category`, `sales_channel`, `shipping_carrier`, `customer_segment`, `payment_method`.
- **Preprocessing**: `ColumnTransformer` applying `StandardScaler` to numeric features and `OneHotEncoder(handle_unknown="ignore", sparse_output=False)` to categorical features.

### Multi-Model Training & Selection
Four candidate binary classifiers are trained and evaluated on chronologically split validation holdouts:
1. `LogisticRegression`
2. `RandomForestClassifier`
3. `GradientBoostingClassifier`
4. `XGBClassifier`

Models are compared across **ROC-AUC**, **PR-AUC**, **F1**, **Precision**, **Recall**, **Accuracy**, and **Brier Score**. The winning pipeline is persisted as `return_probability_bundle.joblib` with benchmark metadata in `return_probability_benchmark.json`. Explanations report top per-request contributing factors and confidence interval bounds.

## 2. Return Volume Forecasting (`app/ml/forecasting_engine.py`)

- **Scopes**: `global`, `category`, and `product`.
- **Granularities**: Daily (`D`), Weekly (`W-MON`), Monthly (`MS`).
- **Models**: `statsmodels.tsa.holtwinters.ExponentialSmoothing` combined with seasonal linear `Ridge` (`_seasonal_ridge_forecast`) fallback/comparison.
- **Outputs**: Persisted into `forecasting_results` with prediction intervals (`lower_bound`, `upper_bound`) and actual-vs-predicted backtesting series.

## 3. Anomaly Detection (`app/ml/anomaly_detector.py`)

Detects abnormal operational patterns across orders, SKUs, suppliers, refunds, and batches using:
- Multivariate unsupervised `IsolationForest` scoring.
- Statistical deviation thresholds classifying alerts into `medium`, `high` (`score >= 2.5`), and `critical` (`score >= 3.5`).
- Explainable persistence (`expected_value`, `observed_value`, structured `details`) inside `anomaly_records`.

## 4. Explainable Return Risk Analysis (`app/ml/fraud_risk_engine.py`)

Computes transparent, advisory-only risk indicators (`low` < 35, `elevated` 35–64.9, `high` >= 65) across return velocity, high-value return concentration, duplicate/repeat patterns, replacement spikes, and irregular operational behavior.

> [!IMPORTANT]
> **Non-Punitive Governance Notice (`NON_PUNITIVE_NOTICE`)**: Risk scores are strictly advisory indicators requiring authorized human investigation. ReturnRadar never automatically accuses, penalizes, or blocks customers based on ML predictions.

## 5. Offline Feedback & Review NLP (`app/ml/sentiment_nlp.py`)

Combines a domain-specific sentiment lexicon (`_POSITIVE_LEXICON`, `_NEGATIVE_LEXICON`) with negation awareness, `TfidfVectorizer`, and `LogisticRegression` classification to score customer sentiment polarity (`positive`, `neutral`, `negative`) and classify complaint categories offline.

## 6. Root Cause Analysis & Recommendations (`root_cause_service.py`, `recommendation_service.py`)

Correlates 8 failure dimensions across transactional orders, returns, QC inspections, carrier delivery times, SKU metadata (`has_sizing_chart`, `description_accuracy_score`), supplier reliability scores, and customer feedback to generate prioritized, evidence-backed recommendations without fabricated ROI guarantees.

## 7. Financial & Evaluation Charts (`evaluation_charts.py`, `financial_analytics.py`)

- **Matplotlib Plots**: Generates PNG diagnostics (`model_comparison`, `roc_and_calibration`, `feature_importance`, `forecast_residuals`) served via `/api/v1/ml/charts/{name}`.
- **Financial Attribution**: Explicitly distinguishes gross returned value, net refund disbursements, recoverable inventory offsets, shipping/reverse logistics costs, processing overhead, and net economic impact.
