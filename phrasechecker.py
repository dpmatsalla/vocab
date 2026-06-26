import requests
import re

API_URL = "https://api-inference.huggingface.co/models/mistralai/Mistral-7B-Instruct-v0.2"

def heuristic_check(text):
    words = re.findall(r'\b\w+\b', text.lower())

    if len(words) < 3:
        return "Too short to judge"

    # very rough sanity checks
    verbs = {"is","are","was","were","be","have","has","do","does"}
    has_verb = any(w in verbs for w in words)

    if not has_verb:
        return "Likely incorrect ❌ (no clear verb)"

    return "Uncertain ⚠️ (fallback heuristic)"


def ai_check(phrase):
    prompt = f'Answer ONLY CORRECT or INCORRECT.\nSentence: "{phrase}"'

    try:
        response = requests.post(
            API_URL,
            json={"inputs": prompt, "parameters": {"max_new_tokens": 5, "temperature": 0}},
            timeout=10
        )

        if response.status_code != 200:
            return None

        text = response.json()[0]["generated_text"]

        if "CORRECT" in text:
            return "Correct ✅"
        if "INCORRECT" in text:
            return "Incorrect ❌"

        return None

    except requests.exceptions.RequestException:
        return None


if __name__ == "__main__":
    phrase = input("Enter a phrase to check: ")

    result = ai_check(phrase)

    if result:
        print("\nResult:")
        print(result)
    else:
        print("\nResult:")
        print(heuristic_check(phrase))