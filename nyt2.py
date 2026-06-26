import sqlite3
import re

DB_FILE = "nyt.db"

conn = sqlite3.connect(DB_FILE)
cur = conn.cursor()

RESET = "\033[0m"
SENTENCE_COLOUR = "\033[97m"
WORD_COLOUR = "\033[93m"
URL_COLOUR = "\033[96m"
DATE_COLOUR = "\033[90m"


def split_sentences(text):
    return re.split(r'(?<=[.!?])\s+', text)


def highlight_word(sentence, word):
    return re.sub(
        rf"({re.escape(word)})",
        WORD_COLOUR + r"\1" + RESET + SENTENCE_COLOUR,
        sentence,
        flags=re.IGNORECASE
    )


def find_sentences(word):
    pattern = f"%{word.lower()}%"
    cur.execute("""
        SELECT pub_date, url, text
        FROM articles
        WHERE lower(text) LIKE ?
    """, (pattern,))

    seen_sentences = set()  # global deduplication
    results = []

    for pub_date, url, text in cur.fetchall():
        article_sentences = set()  # per-article deduplication
        sentences = split_sentences(text)
        for s in sentences:
            s_clean = s.strip()
            if word.lower() in s_clean.lower() and s_clean not in article_sentences:
                article_sentences.add(s_clean)
                if s_clean not in seen_sentences:
                    results.append((pub_date, url, s_clean))
                    seen_sentences.add(s_clean)

    return results


print("\nSearch articles for words. Type 'exit' to quit.\n")

while True:
    word = input("Enter a word to search for: ").strip()
    if word.lower() == "exit":
        break

    matches = find_sentences(word)

    if not matches:
        print(f"No sentences found containing '{word}'.\n")
        continue

    print(f"\nFound {len(matches)} sentences containing '{word}':\n")

    for pub_date, url, sentence in matches:
        coloured_sentence = highlight_word(sentence, word)
        print(f"- {DATE_COLOUR}({pub_date}){RESET} {SENTENCE_COLOUR}{coloured_sentence}{RESET}")