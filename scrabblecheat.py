import nltk
from nltk.corpus import words as nltk_words
from nltk.corpus import wordnet

# Download NLTK resources (if not already downloaded)
#nltk.download('words')
#nltk.download('wordnet')

# Load words from NLTK's corpus and filter out one-letter words
english_words = set(word.lower() for word in nltk_words.words() if len(word) > 1)

# Function to fetch definition of a word using NLTK WordNet
def fetch_definition(word):
    synsets = wordnet.synsets(word)
    if synsets:
        return synsets[0].definition()
    return None

# Function to find valid words from a given set of letters and check for definitions
def find_valid_words(letters, english_words):
    valid_words = set()
    for word in english_words:
        if len(word) > len(letters):
            continue
        if all(word.count(char) <= letters.count(char) for char in word):
            definition = fetch_definition(word)
            if definition:
                valid_words.add((word, definition))
    return valid_words

# Main function to run the program
def main():
    print("Welcome to the English word finder and definition program!")

    while True:
        letters = input("\nEnter a series of letters (or 'exit' to quit): ").strip().lower()

        if letters == 'exit':
            break

        valid_words = find_valid_words(letters, english_words)

        if not valid_words:
            print("No valid words found for the given letters.")
            continue

        # Menu for user selection
        print("\nChoose an option:")
        print("1. View definitions for all valid words.")
        print("2. View lists of words by size (separated by commas).")
        choice = input("Enter your choice (1 or 2): ")

        if choice == '1':
            print("\nValid English words and their definitions:")
            for word, definition in sorted(valid_words, key=lambda x: len(x[0]), reverse=True):
                print(f"{word.capitalize()}: {definition}")

        elif choice == '2':
            # Prepare lists of words by size
            size_to_words = {}
            for word, _ in valid_words:
                size = len(word)
                if size not in size_to_words:
                    size_to_words[size] = []
                size_to_words[size].append(word)

            print("\nLists of words by size:")
            for size in sorted(size_to_words.keys(), reverse=True):
                words_list = ", ".join(sorted(size_to_words[size]))
                print(f"Words of length {size}: {words_list}")

        else:
            print("Invalid choice. Please enter '1' or '2'.")

# Entry point of the script
if __name__ == "__main__":
    main()