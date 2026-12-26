"""Manual Gemini model probe; never run as part of the automated suite."""

import unittest

raise unittest.SkipTest(
    "Manual credentialed Gemini model probe; run explicitly outside pytest"
)

import os
import time

from dotenv import load_dotenv
from google import genai

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

models = [
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
]

RUNS = 5

print("\nTesting Gemini models")
print("=" * 75)

for model in models:
    success = 0
    unavailable_503 = 0
    other_errors = 0
    times = []

    print(f"\nTesting: {model}")

    for i in range(RUNS):
        start = time.perf_counter()

        try:
            response = client.models.generate_content(
                model=model,
                contents="Reply with OK",
            )

            elapsed = time.perf_counter() - start
            times.append(elapsed)
            success += 1

            print(f"  Run {i + 1}: OK ({elapsed:.2f}s)")

        except Exception as e:
            elapsed = time.perf_counter() - start
            times.append(elapsed)

            error_text = str(e)

            if "503" in error_text or "UNAVAILABLE" in error_text:
                unavailable_503 += 1
                print(f"  Run {i + 1}: 503 UNAVAILABLE ({elapsed:.2f}s)")
            else:
                other_errors += 1
                print(f"  Run {i + 1}: ERROR ({elapsed:.2f}s)")
                print(f"           {error_text[:200]}")

    average = sum(times) / len(times)

    print(
        f"  RESULT: "
        f"OK={success} | "
        f"503={unavailable_503} | "
        f"ERR={other_errors} | "
        f"AVG={average:.2f}s"
    )

print("\n" + "=" * 75)
print("TEST COMPLETE")
