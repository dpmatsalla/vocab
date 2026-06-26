import difflib

def get_similarity(word1, word2):
    """Calculate the similarity ratio between two words using SequenceMatcher."""
    return difflib.SequenceMatcher(None, word1, word2).ratio()

def main():
    """Main function to run the similarity checker in a loop."""
    print("Word Similarity Checker")
    while True:
        word1 = input("first word ('exit' to quit): ").strip()
        if word1.lower() == 'exit':
            break
        word2 = input("second word: ").strip()

        similarity = get_similarity(word1, word2)
        print(f"Between '{word1}' and '{word2}': {similarity:.2f}\n")

if __name__ == "__main__":
    main()