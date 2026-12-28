"""Shared feature code: used by train.py AND app.py so training and prediction match."""
import re
import numpy as np
from scipy.sparse import csr_matrix
SIGNALS = {
  "asks for a fee": r"(registration|processing|security|training|refundable)\s+(fee|deposit)|pay\s+(rs|inr|₹|\$)",
  "WhatsApp/Telegram hiring": r"(whatsapp|telegram)",
  "free email provider": r"(gmail|yahoo|outlook|hotmail)\.com",
  "fake urgency": r"(urgent|immediately|hurry|limited (seats|slots))",
  "asks for sensitive data": r"(aadhaar|aadhar|pan card|bank account|otp|cvv|password|passport)",
  "guaranteed job claim": r"guaranteed|100% (job|placement)",
}
def clean(t): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", str(t or ""))).strip()[:20000]
def extra(texts):
    return csr_matrix(np.array([[1.0 if re.search(p, t.lower()) else 0.0 for p in SIGNALS.values()] for t in texts]))
