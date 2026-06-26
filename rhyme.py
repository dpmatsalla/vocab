import pronouncing
import random

def get_random_rhyming_word(word):
    rhymes = pronouncing.rhymes(word)
    if rhymes:
        return random.choice(rhymes)
    else:
        return "No rhyming words found."

def get_syllable_count(word):
    pronunciations = pronouncing.phones_for_word(word)
    if pronunciations:
        return pronouncing.syllable_count(pronunciations[0])
    else:
        return "Syllable count not found."

if __name__ == "__main__":
    while True:
        word = input("Enter a word (or press Enter to quit): ")
        if not word:
            break
        rhyming_word = get_random_rhyming_word(word)
        syllable_count = get_syllable_count(word)
        print(f"A word that rhymes with '{word}' is '{rhyming_word}'.")
        print(f"The word '{word}' has {syllable_count} syllables.")
    print("Goodbye!")