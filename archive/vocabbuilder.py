print('importing libraries')
import nltk
import random
import os
from difflib import SequenceMatcher
from colorama import init, Fore, Style

# Initialize colorama
init(autoreset=True)

# Download NLTK resources if not already downloaded
#nltk.download('wordnet')
#nltk.download('punkt')
#nltk.download('averaged_perceptron_tagger')

from nltk.corpus import wordnet

# Ensure the words.txt file exists
WORDS_FILE = 'words.txt'
if not os.path.exists(WORDS_FILE):
	with open(WORDS_FILE, 'w') as file:
		file.write('serendipity\n')

# Load words from file
def load_words():
	with open(WORDS_FILE, 'r') as file:
		words = file.read().strip().lower().splitlines()  # Convert to lowercase
	return sorted(set(words))  # Ensure uniqueness and alphabetical order

# Save words to file
def save_words(words):
	with open(WORDS_FILE, 'w') as file:
		file.write('\n'.join(words) + '\n')

# Preprocess WordNet data for quicker access
def preprocess_wordnet(word):
	word_data = {}
	synsets = wordnet.synsets(word)
	if synsets:
		word_data[word.lower()] = {
			'pos': synsets[0].pos(),
			'synonyms': list(set(lemma.name().lower() for syn in synsets for lemma in syn.lemmas())),
			'antonyms': list(set(lemma.antonyms()[0].name().lower() for syn in synsets for lemma in syn.lemmas() if lemma.antonyms())),
			'hypernyms': list(set(hypernym.lemma_names()[0].lower() for syn in synsets for hypernym in syn.hypernyms())),
			'hyponyms': list(set(hyponym.lemma_names()[0].lower() for syn in synsets for hyponym in syn.hyponyms())),
		}
	return word_data.get(word.lower(), None)

# Check if a guess is a close match to the correct word
def is_close_match(guess, word, threshold=0.8):
	return SequenceMatcher(None, guess.lower(), word.lower()).ratio() >= threshold

# Blank out occurrences of the word in text
def blank_out_word(text, word):
	return text.replace(word, '_____').replace(word.capitalize(), '_____')

# Validate if a word exists in NLTK's dictionary
def is_valid_word(word):
	return word.lower() in wordnet.words()

def get_similar_words(word):
	synsets = wordnet.synsets(word)
	if synsets:
		pos = synsets[0].pos()
		words_same_pos = [w for w in wordnet.words() if wordnet.synsets(w) and wordnet.synsets(w)[0].pos() == pos and w.startswith(word[0].lower())]
		choices_count = min(len(words_same_pos), 3)
		return random.sample(words_same_pos, choices_count) + [word.lower()]  # Ensure lowercase
	else:
		return []
			
# Quiz the user on a word
def quiz_user(word, word_data):
	word_info = preprocess_wordnet(word)
	if not word_info:
		print(f"{Fore.RED}No information available for the word '{word}'. Skipping.")
		return 0
	
	print(f"{Fore.YELLOW}Part of Speech: {word_info['pos']}")
	for definition in wordnet.synsets(word):
		if definition.definition():
			print(f"{Fore.YELLOW}Definition: {blank_out_word(definition.definition(), word)}")
	for example in wordnet.synsets(word):
		if example.examples():
			print(f"{Fore.YELLOW}Example: {blank_out_word(example.examples()[0], word)}")
	
	guess = input(f"{Fore.CYAN}Guess the word: ").strip().lower()  # Convert user input to lowercase
	score = 0

	if guess == word.lower():  # Compare lowercase versions
		score = 1
		print(f"{Fore.GREEN}Correct!")
	elif is_close_match(guess, word):
		score = 0.75
		print(f"{Fore.GREEN}Correct but misspelled '{word}'")
	else:
		print(f"{Fore.RED}Incorrect. Try again.")
		
		print(f"{Fore.YELLOW}Synonyms: {', '.join(blank_out_word(synonym, word) for synonym in word_info['synonyms'])}")
		print(f"{Fore.YELLOW}Antonyms: {', '.join(blank_out_word(antonym, word) for antonym in word_info['antonyms'])}")
		print(f"{Fore.YELLOW}Hypernyms: {', '.join(blank_out_word(hypernym, word) for hypernym in word_info['hypernyms'])}")
		print(f"{Fore.YELLOW}Hyponyms: {', '.join(blank_out_word(hyponym, word) for hyponym in word_info['hyponyms'])}")
		print(f"{Fore.YELLOW}First letter: {word[0]}")
		guess = input(f"{Fore.CYAN}Guess again: ").strip().lower()  # Convert user input to lowercase
		if guess == word.lower():  # Compare lowercase versions
			score = 0.5
			print(f"{Fore.GREEN}Correct!")
		elif is_close_match(guess, word):
			score = 0.25
			print(f"{Fore.GREEN}Correct but misspelled '{word}'")
		else:
			print(f"{Fore.RED}Incorrect. Final attempt.")
			
			choices = get_similar_words(word)
			random.shuffle(choices)
			print(f"{Fore.YELLOW}Choices: {', '.join(choices)}")
			guess = input(f"{Fore.CYAN}Choose the correct word: ").strip().lower()  # Convert user input to lowercase
			
			if guess == word.lower():  # Compare lowercase versions
				score = 0.25
				print(f"{Fore.GREEN}Correct!")
			elif is_close_match(guess,word):
				score = 0.25
				print(f"{Fore.GREEN}Correct but misspelled '{word}'")
			else:
				print(f"{Fore.RED}Incorrect. The word was {word}.")

	return score

# Main function to run the quiz
def main():
	print('loading word list')
	total_score = 0
	total_words_quizzed = 0

	while True:
		words = load_words()
		if not words:
			print(f"{Fore.RED}No words left to quiz. Exiting.")
			break

		word = random.choice(words)
		score = quiz_user(word, preprocess_wordnet)
		total_score += score
		total_words_quizzed += 1
		print(f"{Fore.GREEN}Your score: {total_score}/{total_words_quizzed}")
		
		new_words = input(f"{Fore.CYAN}Enter any new words: ").strip().lower()  # Convert to lowercase
		if new_words:
			new_words_list = new_words.split()
			valid_new_words = [word for word in new_words_list if is_valid_word(word)]
			new_words_lower = [word.lower() for word in valid_new_words]  # Convert to lowercase
			existing_words = [word for word in new_words_lower if word in words]
			
			if existing_words:
				print(f"{Fore.RED}These word(s) are already in the list: {', '.join(existing_words)}")
				new_words_lower = [word for word in new_words_lower if word not in words]
			
			invalid_words = [word for word in new_words_list if word.lower() not in valid_new_words]
			if invalid_words:
				print(f"{Fore.RED}These word(s) are not in NLTK dictionary: {', '.join(invalid_words)}")
			
			words.extend(new_words_lower)
			save_words(words)
			print(f"{Fore.CYAN}Added {len(new_words_lower)} new word(s) to the list.")
		else:
			print(f"{Fore.CYAN}No additional words added.")

if __name__ == "__main__":
	main()