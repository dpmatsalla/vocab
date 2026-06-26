import nltk
from nltk import word_tokenize, pos_tag
from nltk.corpus import words, wordnet

#nltk.download('punkt_tab')
#nltk.download('averaged_perceptron_tagger_eng')

english_vocab = set(w.lower() for w in words.words())

POS_TAGS_FULL = {
    'DT': 'Determiner',
    'JJ': 'Adjective',
    'NN': 'Noun, singular',
    'NNS': 'Noun, plural',
    'NNP': 'Proper noun',
    'PRP': 'Pronoun',
    'PRP$': 'Possessive pronoun',
    'RB': 'Adverb',
    'VB': 'Verb (base form)',
    'VBD': 'Verb (past tense)',
    'VBG': 'Verb (gerund)',
    'VBN': 'Verb (past participle)',
    'VBP': 'Verb (present)',
    'VBZ': 'Verb (3rd person singular present)'
}

def is_english_word(word):
    w = word.lower()
    return w in english_vocab or wordnet.synsets(w)

def is_likely_verb(word):
    return any(s.pos() == 'v' for s in wordnet.synsets(word.lower()))

def looks_like_verb_form(word):
    w = word.lower()
    return (
        w.endswith('s') or   # loves, runs
        w.endswith('ed') or  # walked
        w.endswith('ing')    # running
    )

def correct_tags(tagged_words):
    corrected = list(tagged_words)

    for i, (word, tag) in enumerate(tagged_words):

        if not word.isalpha():
            continue

        # Only consider nouns that might be wrong
        if tag.startswith('NN'):

            # Check context: noun between noun/pronoun and something else
            prev_tag = tagged_words[i-1][1] if i > 0 else None

            # Heuristic: subject + "noun" → probably verb
            if prev_tag and (prev_tag.startswith('NN') or prev_tag.startswith('PRP')):

                if is_likely_verb(word) and looks_like_verb_form(word):
                    corrected[i] = (word, 'VBZ')  # assume present tense verb

    return corrected

def analyze_phrase(phrase):
    tokens = word_tokenize(phrase)
    tagged = pos_tag(tokens)

    # 🔥 Apply correction layer
    tagged = correct_tags(tagged)

    print("\n--- Word Analysis ---")
    for word, tag in tagged:
        if not word.isalpha():
            print(f"{word}: Punctuation/Symbol")
            continue

        if not is_english_word(word):
            print(f"{word}: ⚠ Not recognised as an English word")
        else:
            full = POS_TAGS_FULL.get(tag, tag)
            print(f"{word}: {full} ({tag})")

    print("\n--- Grammar Analysis ---")

    tags = [tag for _, tag in tagged]

    if not any(tag.startswith('VB') for tag in tags):
        print("⚠ No verb detected — sentence may be incomplete.")
    else:
        print("No obvious structural issues detected.")

def main():
    while True:
        phrase = input("\nEnter a phrase (or 'exit'): ").strip()
        if phrase.lower() == 'exit':
            print("Goodbye.")
            break

        analyze_phrase(phrase)

if __name__ == "__main__":
    main()