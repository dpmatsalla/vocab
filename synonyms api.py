import requests

def get_synonyms(word):
    response = requests.get(f"https://api.datamuse.com/words?rel_syn={word}")
    if response.status_code == 200:
        return [word_info['word'] for word_info in response.json()]
    else:
        return []

def are_synonyms(word1, word2):
    synonyms1 = set(get_synonyms(word1))
    synonyms2 = set(get_synonyms(word2))
    return bool(synonyms1 & synonyms2)

if __name__ == "__main__":
    while True:
        word1 = input("Enter the first word (or press Enter to quit): ")
        if not word1:
            break
        word2 = input("Enter the second word (or press Enter to quit): ")
        if not word2:
            break

        if are_synonyms(word1, word2):
            print(f"'{word1}' and '{word2}' are synonyms.")
        else:
            print(f"'{word1}' and '{word2}' are not synonyms.")
    print("Goodbye!")