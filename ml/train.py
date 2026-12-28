"""Train: python ml/train.py --data ml/data/fake_job_postings.csv  (EMSCAD CSV from Kaggle, not committed)"""
import argparse, json, time
import joblib, pandas as pd
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from features import clean, extra
ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); a = ap.parse_args()
df = pd.read_csv(a.data).fillna("")
text = (df["title"] + " " + df["company_profile"] + " " + df["description"] + " " + df["requirements"] + " " + df["benefits"]).map(clean)
Xt, Xe, yt, ye = train_test_split(text, df["fraudulent"], test_size=0.2, stratify=df["fraudulent"], random_state=42)
tf = TfidfVectorizer(max_features=12000, ngram_range=(1, 2), stop_words="english", min_df=3)
X = hstack([tf.fit_transform(Xt), extra(list(Xt))], format="csr")
clf = LogisticRegression(class_weight="balanced", max_iter=2000).fit(X, yt)
pred = clf.predict(hstack([tf.transform(Xe), extra(list(Xe))], format="csr"))
rep = classification_report(ye, pred, output_dict=True); print(classification_report(ye, pred)); print(confusion_matrix(ye, pred))
ver = "tfidf-lr-" + time.strftime("%Y%m%d")
joblib.dump({"tfidf": tf, "clf": clf, "version": ver}, "ml/model.joblib")
json.dump({"model_version": ver, "fake": rep["1"], "confusion": confusion_matrix(ye, pred).tolist()}, open("ml/metrics.json", "w"), indent=2)
print("Saved ml/model.joblib")
