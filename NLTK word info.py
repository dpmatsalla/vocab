import nltk
from nltk.corpus import wordnet, brown
from nltk.stem import WordNetLemmatizer

# Download the necessary data
#nltk.download('wordnet')
#nltk.download('omw-1.4')
#nltk.download('brown')
#nltk.download('averaged_perceptron_tagger')

def get_synonyms(word):
    synonyms = set()
    for syn in wordnet.synsets(word):
        for lemma in syn.lemmas():
            synonyms.add(lemma.name())
    return synonyms

def get_antonyms(word):
    antonyms = set()
    for syn in wordnet.synsets(word):
        for lemma in syn.lemmas():
            if lemma.antonyms():
                antonyms.add(lemma.antonyms()[0].name())
    return antonyms

def get_definitions(word):
    definitions = []
    for syn in wordnet.synsets(word):
        definitions.append(syn.definition())
    return definitions

def get_examples(word):
    examples = []
    for syn in wordnet.synsets(word):
        examples.extend(syn.examples())
    return examples

def get_hypernyms(word):
    hypernyms = set()
    for syn in wordnet.synsets(word):
        for hypernym in syn.hypernyms():
            hypernyms.add(hypernym.name().split('.')[0])
    return hypernyms

def get_hyponyms(word):
    hyponyms = set()
    for syn in wordnet.synsets(word):
        for hyponym in syn.hyponyms():
            hyponyms.add(hyponym.name().split('.')[0])
    return hyponyms

def get_holonyms(word):
    holonyms = set()
    for syn in wordnet.synsets(word):
        for holonym in syn.member_holonyms() + syn.part_holonyms() + syn.substance_holonyms():
            holonyms.add(holonym.name().split('.')[0])
    return holonyms

def get_meronyms(word):
    meronyms = set()
    for syn in wordnet.synsets(word):
        for meronym in syn.member_meronyms() + syn.part_meronyms() + syn.substance_meronyms():
            meronyms.add(meronym.name().split('.')[0])
    return meronyms

def get_lemma(word):
    lemmatizer = WordNetLemmatizer()
    return lemmatizer.lemmatize(word)

def get_pos_tag(word):
    return nltk.pos_tag([word])[0][1]

def get_frequency(word):
    frequency_dist = nltk.FreqDist(brown.words())
    return frequency_dist[word]

def display_word_info(word):
    definitions = get_definitions(word)
    pos_tag = get_pos_tag(word)
    synonyms = get_synonyms(word)
    antonyms = get_antonyms(word)
    examples = get_examples(word)
    hypernyms = get_hypernyms(word)
    hyponyms = get_hyponyms(word)
    holonyms = get_holonyms(word)
    meronyms = get_meronyms(word)
    lemma = get_lemma(word)
    frequency = get_frequency(word)

    # Colors
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

    print(f"{HEADER}{BOLD}Information for '{word}':{ENDC}\n")

    if definitions:
        print(f"{BLUE}{BOLD}Definitions:{ENDC}")
        for i, definition in enumerate(definitions, 1):
            print(f"  {i}. {definition}")
    else:
        print(f"{RED}No definitions found for '{word}'.{ENDC}")

    print(f"\n{BLUE}{BOLD}Part of Speech:{ENDC} {pos_tag}")

    if synonyms:
        print(f"\n{GREEN}{BOLD}Synonyms:{ENDC} {', '.join(synonyms)}")
    else:
        print(f"\n{RED}No synonyms found for '{word}'.{ENDC}")

    if antonyms:
        print(f"\n{GREEN}{BOLD}Antonyms:{ENDC} {', '.join(antonyms)}")
    else:
        print(f"\n{RED}No antonyms found for '{word}'.{ENDC}")

    if examples:
        print(f"\n{YELLOW}{BOLD}Example Usages:{ENDC}")
        for i, example in enumerate(examples, 1):
            print(f"  {i}. {example}")
    else:
        print(f"\n{RED}No example usages found for '{word}'.{ENDC}")

    if hypernyms:
        print(f"\n{YELLOW}{BOLD}Hypernyms:{ENDC} {', '.join(hypernyms)}")
    else:
        print(f"\n{RED}No hypernyms found for '{word}'.{ENDC}")

    if hyponyms:
        print(f"\n{YELLOW}{BOLD}Hyponyms:{ENDC} {', '.join(hyponyms)}")
    else:
        print(f"\n{RED}No hyponyms found for '{word}'.{ENDC}")

    if holonyms:
        print(f"\n{YELLOW}{BOLD}Holonyms:{ENDC} {', '.join(holonyms)}")
    else:
        print(f"\n{RED}No holonyms found for '{word}'.{ENDC}")

    if meronyms:
        print(f"\n{YELLOW}{BOLD}Meronyms:{ENDC} {', '.join(meronyms)}")
    else:
        print(f"\n{RED}No meronyms found for '{word}'.{ENDC}")

    print(f"\n{BLUE}{BOLD}Lemma:{ENDC} {lemma}")
    print(f"{BLUE}{BOLD}Frequency in Brown Corpus:{ENDC} {frequency}")

def main():
    while True:
        user_word = input("Please enter a word (or press Enter to quit): ").strip()
        if not user_word:
            break
        display_word_info(user_word)
        print("\n" + "-" * 80 + "\n")

if __name__ == "__main__":
    main()