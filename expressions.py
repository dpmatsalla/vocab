import pandas as pd
import random
import sys

# Optional fuzzy matching
try:
    from rapidfuzz import fuzz
    USE_FUZZ = True
except ImportError:
    USE_FUZZ = False


# -----------------------------
# Load Data
# -----------------------------
def load_data(file_path="expressions.xlsx"):
    try:
        df = pd.read_excel(file_path)

        required_cols = ["phrase", "category"]
        for col in required_cols:
            if col not in df.columns:
                raise ValueError(f"Missing required column: {col}")

        # Optional columns
        for col in ["tone", "author", "subject", "type"]:
            if col not in df.columns:
                df[col] = "unknown"

        df = df.dropna(subset=["phrase", "category"])
        df = df.fillna("unknown")

        return df.reset_index(drop=True)

    except Exception as e:
        print(f"Error loading file: {e}")
        sys.exit(1)


# -----------------------------
# Scenario Generator
# -----------------------------
def generate_scenario(row):
    category = row["category"]
    subject = row["subject"]
    type_ = row["type"]
    tone = row["tone"]

    if type_ == "insult":
        return f"Someone is behaving poorly. Give a {tone} insult about a {subject}."

    elif type_ == "affirmation":
        return "Someone asks an obvious question. How do you respond?"

    elif type_ == "comparison":
        return f"Describe something that is '{category}' using a vivid comparison."

    elif type_ == "threat":
        return "You're jokingly escalating tension with a mate. What do you say?"

    elif type_ == "description":
        return f"Describe a {subject} that is '{category}'."

    return f"In a situation involving '{category}' and a {subject}, what would you say?"


# -----------------------------
# Matching Logic
# -----------------------------
def is_reasonable_match(user_input, correct_phrase):
    user_input = user_input.lower()
    correct_phrase = correct_phrase.lower()

    if USE_FUZZ:
        score = fuzz.partial_ratio(user_input, correct_phrase)
        return score > 60, score

    user_words = set(user_input.split())
    correct_words = set(correct_phrase.split())

    overlap = user_words.intersection(correct_words)
    return len(overlap) >= 3, len(overlap)


# -----------------------------
# MODE 1: Enhanced Scenario Recall
# -----------------------------
def scenario_multi_mode(df):
    row = df.sample(1).iloc[0]

    print("\n--- Scenario ---")
    print(generate_scenario(row))

    print("\nGive 2 different expressions:")

    answers = []
    for i in range(2):
        ans = input(f"{i+1}: ").strip()
        answers.append(ans)

    print("\n--- Example Answers ---")
    same_cat = df[df["category"] == row["category"]]["phrase"]

    for alt in same_cat.sample(min(5, len(same_cat))):
        print(f"- {alt}")


# -----------------------------
# MODE 2: Timed Recall (light pressure)
# -----------------------------
def timed_mode(df):
    row = df.sample(1).iloc[0]

    print("\n--- Timed Scenario ---")
    print(generate_scenario(row))
    print("\nYou have 5 seconds. Go.")

    input("\nYour answer: ")

    print("\nExample:")
    print(row["phrase"])


# -----------------------------
# MODE 3: Anti-Repetition
# -----------------------------
def anti_repetition_mode(df):
    row = df.sample(1).iloc[0]
    category = row["category"]

    same_cat = df[df["category"] == category]["phrase"]

    blocked = random.sample(
        same_cat.tolist(),
        min(2, len(same_cat))
    )

    print("\n--- Scenario ---")
    print(generate_scenario(row))

    print("\nDo NOT use:")
    for b in blocked:
        print(f"- {b}")

    input("\nYour answer: ")

    print("\nExample:")
    print(row["phrase"])


# -----------------------------
# MODE 4: Context Shift
# -----------------------------
def context_shift_mode(df):
    row = df.sample(1).iloc[0]

    print("\n--- Scenario ---")
    print(generate_scenario(row))

    print("\nA) Work-safe version:")
    input("> ")

    print("\nB) With mates:")
    input("> ")

    print("\nExample:")
    print(row["phrase"])


# -----------------------------
# MODE 5: Reverse Scenario
# -----------------------------
def reverse_scenario_mode(df):
    row = df.sample(1).iloc[0]

    print("\n--- Phrase ---")
    print(row["phrase"])

    print("\nDescribe a situation where you'd use this:")
    input("> ")

    print("\nCategory:", row["category"])


# -----------------------------
# MODE 6: Phrase of the Day
# -----------------------------
def phrase_of_day(df):
    row = df.sample(1).iloc[0]

    print("\n=== Phrase of the Day ===")
    print(row["phrase"])

    print("\nMission:")
    print("Use this naturally in conversation today.")


# -----------------------------
# Main CLI
# -----------------------------
def main():
    df = load_data()

    print("=== Phrase Trainer ===")

    while True:
        print("\nSelect mode:")
        print("1. Scenario Recall (Enhanced)")
        print("2. Timed Recall")
        print("3. Anti-Repetition Mode")
        print("4. Context Shift")
        print("5. Reverse Scenario")
        print("6. Phrase of the Day")
        print("7. Exit")

        choice = input("\nEnter choice: ").strip()

        if choice == "1":
            scenario_multi_mode(df)
        elif choice == "2":
            timed_mode(df)
        elif choice == "3":
            anti_repetition_mode(df)
        elif choice == "4":
            context_shift_mode(df)
        elif choice == "5":
            reverse_scenario_mode(df)
        elif choice == "6":
            phrase_of_day(df)
        elif choice == "7":
            print("Goodbye.")
            break
        else:
            print("Invalid choice.")


if __name__ == "__main__":
    main()