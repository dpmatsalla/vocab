print('importing libraries')
import pandas as pd
import random
import re
import pronouncing
from difflib import SequenceMatcher
from colorama import init, Fore
print('importing NLTK')
from nltk.corpus import wordnet, words

# Download the words corpus if not already done
#nltk.download('words')
#nltk.download('wordnet')

#initialising colorama
init()

def load_data(file_path):
	# Load the Excel file
	return pd.read_excel(file_path)

def select_random_word(df):
	df['word'] = df['word'].str.strip().str.lower()
	df['synonym'] = df['synonym'].str.strip().str.lower()
	# Fill NaN with a zero
	df['iterations'] = df['iterations'].fillna(0)
	df['avgscore'] = df['avgscore'].fillna(0)
	# Calculate weights based on the iterations column
	max_iterations = df['iterations'].max()
	df['weights'] = max_iterations - df['iterations'] + 1
	df.loc[df['weights'] == max_iterations + 1, 'weights'] *= 20
	df.loc[df['weights'] == max_iterations, 'weights'] *= 5
	
	if posneg == 1: #only positives
		df.loc[df['pos-neg'] != 'p', 'weights'] = 0
	elif posneg == 2: #only negatives
		df.loc[df['pos-neg'] != 'n', 'weights'] = 0
	elif posneg == 3: #no pos or negs
		df.loc[(df['pos-neg'] == 'p') | (df['pos-neg'] == 'n'), 'weights'] = 0
	
	# Normalize weights to sum to 1
	total_weight = df['weights'].sum()
	df['probabilities'] = df['weights'] / total_weight
	# Select a random row based on the calculated probabilities
	random_row = df.sample(n=1, weights=df['probabilities']).iloc[0]
	
	w = random_row['word'].lower()
	syn = random_row['synonym']
	i, a = random_row['iterations'], random_row['avgscore']
	return w, random_row['type'], random_row['meaning'], \
		   random_row['usage'], syn, i, a

def blank_out_word(sentence, word):
	# Replace the word in the sentence with blanks, ignoring case
	return re.sub(re.escape(word), '______', sentence, flags=re.IGNORECASE)

def format_text(text):
	# Ensure no line breaks divide words
	return ' '.join(text.split())

def is_close_match(word, guess, threshold=0.8):
	# Determine if the guess is close to the word based on a similarity threshold
	return SequenceMatcher(None, word, guess).ratio() >= threshold

def present_choices(correct_word, df):
	# Select three random incorrect words starting with the same letter as the correct word
	correct_letter = correct_word[0].lower()
	try:
		incorrect_words = df[(df['word'] != correct_word) & (df['word'].str.lower().str.startswith(correct_letter))] \
						.sample(n=3, random_state=random.randint(1, 1000))['word'].str.lower().tolist()
	except:
		print(f"error line 60 word= {word}")
	# Include the correct word in the choices
	choices = incorrect_words + [correct_word]
	random.shuffle(choices)
	return choices

def is_english_word(word):
	word_list = set(words.words())
	return word.lower() in word_list

def get_definitions(word):
	definitions = []
	for syn in wordnet.synsets(word):
		definitions.append(syn.definition())
	return definitions

def get_examples(word):
	examples = []
	for syn in wordnet.synsets(word):
		if syn.examples():
			examples.append(syn.examples()[0])
	return examples
	
def get_synonyms(word):
	synonyms = []
	for syn in wordnet.synsets(word):
		for lemma in syn.lemmas():
			if lemma.name().lower() != word and len(lemma.name()) > 1:
				synonyms.append(lemma.name().lower())
	synonyms = list(dict.fromkeys(synonyms))
	return synonyms

def are_synonyms(word1, word2):
	synsets1 = wordnet.synsets(word1)
	synsets2 = wordnet.synsets(word2)
	if not synsets1 or not synsets2:
		return False  # If no synsets are found for either word, they cannot be synonyms
	synonyms1 = {lemma.name() for synset in synsets1 for lemma in synset.lemmas()}
	synonyms2 = {lemma.name() for synset in synsets2 for lemma in synset.lemmas()}
	return not synonyms1.isdisjoint(synonyms2)
	
def get_rhyming_word(word):
	rhymes = pronouncing.rhymes(word)
	if rhymes:
		return random.choice(rhymes)
	else:
		return False

def get_syllable_count(word):
	pronunciations = pronouncing.phones_for_word(word)
	if pronunciations:
		return pronouncing.syllable_count(pronunciations[0])
	else:
		return False

def wrong_guess(word, guess):
	if len(guess) == 0: 
		return 0.5
	elif are_synonyms(word, guess):
		print(Fore.GREEN + f"Close, {guess} is a synonym")
		return 0.75
	elif not is_english_word(guess):
		print(Fore.MAGENTA + f"{guess} is not an English word")
	else:
		defn = get_definitions(guess)
		if len(defn) > 0: print(Fore.MAGENTA + f"No, {guess} means '{defn[0]}'.")
		else: print(Fore.MAGENTA + f"Incorrect.")
	return 0.5

def word_question():
	value = 1
	word, word_type, meaning, sentence, synonym, iterations, avgscore = select_random_word(df)
	definitions = get_definitions(word)
	examples = get_examples(word)
	blank_sentence = blank_out_word(sentence, word)
		
	# Print formatted output
	print(Fore.CYAN + "\n" + "="*20)
	print(Fore.YELLOW + f"TYPE: {word_type}")
	print(f"MEANING: {format_text(meaning)}")
	for definition in definitions:
		print(f"DEFINITION: {blank_out_word(definition, word)}")
	print(f"SENTENCE: {format_text(blank_sentence)}")
	for example in examples:
		print(f"EXAMPLE: {blank_out_word(example, word)}")
	print(Fore.CYAN + "-"*20)	
	guess = input(Fore.CYAN + "Guess the word: ").strip()
	if guess.lower() == word.lower():
		print(Fore.GREEN + f"Correct! +{value} points")
	elif is_close_match(word.lower(), guess.lower()):
		value *= 0.75
		print(Fore.GREEN + f"Close! The word is '{word}'. +{value:.2f} points")
	else:
		#not correct, but just how wrong
		value *= wrong_guess(word, guess)

		synonyms = get_synonyms(word)
		rhyme = get_rhyming_word(word)
		syllables = get_syllable_count(word)
		print(Fore.YELLOW + f"FIRST LETTER: '{word[0]}'")
		if isinstance(synonym,str): print(f"SYNONYM: '{synonym}'")
		if len(synonyms) > 0: print(f"SYNONYMS: {', '.join(synonym for synonym in synonyms)}")
		if rhyme: print(f"Rhymes with '{rhyme}'")
		if syllables: print(f"Syllables: {syllables}")
		
		guess = input(Fore.CYAN + "Guess again: ").strip()
		if guess.lower() == word.lower():
			print(Fore.GREEN + f"Correct! +{value} points")
		elif is_close_match(word.lower(), guess.lower()):
			value *= 0.75
			print(Fore.GREEN + f"Close! The word is '{word}'. +{value:.2f} points")
		else:
			#incorrect again
			value *= wrong_guess(word, guess)
				
			choices = present_choices(word, df)
			print(Fore.YELLOW + "Choose the correct word:")
			for i, choice in enumerate(choices, 1):
				print(f"{i}. {choice}")
				
			guess = input(Fore.CYAN + "Enter the number: ").strip()
				
			if guess.isdigit():
				guess = int(guess) - 1
				if 0 <= guess < len(choices):
					selected_word = choices[guess]
					if selected_word.lower() == word.lower():
						print(Fore.GREEN + f"Correct! +{value:.2f} points")
					else:
						value = 0
						incorrect_meaning = df[df['word'] == selected_word]['meaning'].values[0]
						print(Fore.MAGENTA + f"No, '{selected_word}' means {incorrect_meaning}")
						print(Fore.MAGENTA + f"The word was '{word}'")
				else:
					value = 0
					print(Fore.MAGENTA + f"No, the word was '{word}'")
			elif is_close_match(word.lower(), guess.lower()):
				value *= 0.75
				print(Fore.GREEN + f"Yes, the word is '{word}'. +{value:.2f} points")
			else:
				value = 0
				print(Fore.MAGENTA + f"Wrong, the word was '{word}'")
	iterations += 1
	avgscore = ((iterations-1)*avgscore + value)/iterations
	df.loc[df['word'] == word, 'iterations'] = iterations
	df.loc[df['word'] == word, 'avgscore'] = avgscore
	print(Fore.CYAN + f"word iterations = {iterations}; avgscore = {avgscore:.2f}")
	return value
	
def spell_question():
	value = 1
	word, word_type, meaning, sentence, synonym, iterations, avgscore = select_random_word(df)
	definitions = get_definitions(word)
	blank_sentence = blank_out_word(sentence, word)
		
	# Print formatted output
	print(Fore.CYAN + "\n" + "="*20)
	print(Fore.YELLOW + f"TYPE: {word_type}")
	print(f"MEANING: {format_text(meaning)}")
	for definition in definitions:
		print(f"DEFINITION: {blank_out_word(definition, word)}")
	if isinstance(synonym,str): print(f"SYNONYM: '{synonym}'")
	print(f"SENTENCE: {format_text(blank_sentence)}")
	
	letters = 0
	while True:
		print("WORD STRUCTURE: " + word[:letters] + "_"*(len(word)-letters))
		guess = input(Fore.CYAN + "Guess the word: ").strip()
		if guess.lower() == word.lower():
			print(Fore.GREEN + f"Correct! +{value:.2f} points")
			break
		elif is_close_match(word.lower(), guess.lower()):
			value *= 0.75
			print(Fore.GREEN + f"Close! It is '{word}'. +{value:.2f} points")
			break
		else:
			letters += 1
			if letters >= len(word):
				value = 0
				print("WORD STRUCTURE: " + word)
				break
			else:
				value *= 0.7
	iterations += 1
	avgscore = ((iterations-1)*avgscore + value)/iterations
	df.loc[df['word'] == word, 'iterations'] = iterations
	df.loc[df['word'] == word, 'avgscore'] = avgscore
	print(Fore.CYAN + f"word iterations = {iterations}; avgscore = {avgscore:.2f}")
	return value

def meaning_question():
	value = 1
	print(Fore.CYAN + "\n" + "="*20)
	word, word_type, meaning, sentence, synonym, iterations, avgscore = select_random_word(df)
	print(Fore.YELLOW + f"Meaning of '{word}' is:")
	try:
		choices = df[(df['word'] != word) & (df['type'] == word_type)] \
					.sample(n=3, random_state=random.randint(1, 1000))['meaning'].tolist()
	except:
		print(f"error line 262 word= {word} word_type= {word_type}")
		return 0
	choices += [meaning]
	random.shuffle(choices)
	for i, choice in enumerate(choices, 1):
		print(f"{i}. {choice}")
	while True:
		guess = input(Fore.CYAN + "Enter the number: ").strip()
		if guess.isdigit():
			guess = int(guess) - 1
			if 0 <= guess < len(choices):
				break				
	selected_word = choices[guess]
	if selected_word == meaning:
		print(Fore.GREEN + f"Correct! +{value} point")
	else:
		value = 0
		print(Fore.MAGENTA + f"No, '{word}' means '{meaning}'")
	iterations += 1
	avgscore = ((iterations-1)*avgscore + value)/iterations
	df.loc[df['word'] == word, 'iterations'] = iterations
	df.loc[df['word'] == word, 'avgscore'] = avgscore
	print(Fore.CYAN + f"word iterations = {iterations}; avgscore = {avgscore:.2f}")
	return value

def example_question():
	value = 1
	print(Fore.CYAN + "\n" + "="*20)
	word, word_type, meaning, sentence, synonym, iterations, avgscore = select_random_word(df)
	print(Fore.YELLOW + blank_out_word(sentence,word))
	try:
		choices = df[(df['word'] != word) & (df['type'] == word_type)] \
					.sample(n=3, random_state=random.randint(1, 1000))['word'].tolist()
	except:
		print(f"error line 296 word= {word} word_type= {word_type}")
		return 0
	choices += [word]
	random.shuffle(choices)
	for i, choice in enumerate(choices, 1):
		print(f"{i}. {choice}")
	while True:
		guess = input(Fore.CYAN + "Enter the number: ").strip()
		if guess.isdigit():
			guess = int(guess) - 1
			if 0 <= guess < len(choices):
				break				
	selected_word = choices[guess]
	if selected_word == word:
		print(Fore.GREEN + f"Correct, '{word}' means '{meaning}'. +{value} point")
	else:
		value = 0
		print(Fore.MAGENTA + f"No, '{choices[guess]}' means {df.loc[df['word'] == choices[guess], 'meaning'].values[0]}")
		print(Fore.MAGENTA + f"The word '{word}' means {meaning}")
	iterations += 1
	avgscore = ((iterations-1)*avgscore + value)/iterations
	df.loc[df['word'] == word, 'iterations'] = iterations
	df.loc[df['word'] == word, 'avgscore'] = avgscore
	print(Fore.CYAN + f"word iterations = {iterations}; avgscore = {avgscore:.2f}")
	return value

def synonym_question():
	value = 1
	print(Fore.CYAN + "\n" + "="*20)
	while True:
		word, word_type, meaning, sentence, synonym, iterations, avgscore = select_random_word(df)
		synonyms = get_synonyms(word)
		if len(synonyms) > 2: break
	if isinstance(synonym,str):
		synonyms.append(synonym)
	guess = input(Fore.YELLOW + f"A synonym of '{word}': ").strip().lower()
	correct_syn = False
	for i, syn in enumerate(synonyms, 1):
		if is_close_match(syn, guess):
			correct_syn = syn
			break
	if correct_syn:
		print(Fore.GREEN + f"Correct! +{value} point")
	else:
		value *= 0.5
		defn = get_definitions(guess)
		if len(defn) > 0: print(Fore.MAGENTA + f"No, {guess} means '{defn[0]}'.")
		if pd.isna(synonym):
			syn = random.choice(synonyms)
			synonyms.remove(syn)
		else:
			syn = synonym
			synonyms.remove(syn)
		print(Fore.MAGENTA + f"HINT: a synonym is '{syn}'")
		guess = input(Fore.YELLOW + "Guess again: ").strip().lower()
		correct_syn = False
		for i, syn in enumerate(synonyms, 1):
			if is_close_match(syn, guess):
				correct_syn = syn
				break
		if correct_syn:
			print(Fore.GREEN + f"Correct! +{value} point")
		else:
			value = 0
			defn = get_definitions(guess)
			if len(defn) > 0: print(Fore.MAGENTA + f"No, {guess} means '{defn[0]}'.")
			print(Fore.MAGENTA + "Synonyms are: " + ", ".join(synonyms))
	iterations += 1
	avgscore = ((iterations-1)*avgscore + value)/iterations
	df.loc[df['word'] == word, 'iterations'] = iterations
	df.loc[df['word'] == word, 'avgscore'] = avgscore
	print(Fore.CYAN + f"word iterations = {iterations}; avgscore = {avgscore:.2f}")
	return value

def synonym2_question():
	value = 1
	print(Fore.CYAN + "\n" + "="*20)
	while True:
		word, word_type, meaning, sentence, synonym, iterations, avgscore = select_random_word(df)
		if isinstance(synonym,str): break
	synonyms = get_synonyms(word)
	sentence = sentence.replace(word, "\033[4m"+synonym+"\033[0m"+Fore.YELLOW)
	print(Fore.YELLOW +f"SENTENCE: {sentence}")
				
	guess = input(Fore.CYAN + f"Guess the word: ").strip().lower()
	
	if guess.lower() == word.lower():
		print(Fore.GREEN + f"Correct! +{value} points")
	elif is_close_match(word.lower(), guess.lower()):
		value *= 0.75
		print(Fore.GREEN + f"Close! The word is '{word}'. +{value:.2f} points")
	else:
		#not correct, but just how wrong
		value *= wrong_guess(word, guess)
	
		if len(synonyms) > 0:
			print(Fore.YELLOW + "SYNONYMS: " + ", ".join(synonyms))
		print(Fore.YELLOW + f"FIRST LETTER: '{word[0]}'")
		guess = input(Fore.CYAN + f"Guess again: ").strip().lower()
		if guess.lower() == word.lower():
			print(Fore.GREEN + f"Correct! +{value} points")
		elif is_close_match(word.lower(), guess.lower()):
			value *= 0.75
			print(Fore.GREEN + f"Close! The word is '{word}'. +{value:.2f} points")
		else:
			value *= wrong_guess(word, guess)
			print(Fore.YELLOW + f"MEANING: {meaning}")
			half_length = len(word)*2 // 3
			print("WORD HINT: " + word[0] + "_" * (half_length-1) + word[half_length:])
			
			guess = input(Fore.CYAN + f"Guess again: ").strip().lower()
			if guess.lower() == word.lower():
				print(Fore.GREEN + f"Correct! +{value} points")
			elif is_close_match(word.lower(), guess.lower()):
				value *= 0.75
				print(Fore.GREEN + f"Close! The word is '{word}'. +{value:.2f} points")
			else:
				value = 0
				print(Fore.MAGENTA + f"Wrong, the word was '{word}'")
	iterations += 1
	avgscore = ((iterations-1)*avgscore + value)/iterations
	df.loc[df['word'] == word, 'iterations'] = iterations
	df.loc[df['word'] == word, 'avgscore'] = avgscore
	print(Fore.CYAN + f"word iterations = {iterations}; avgscore = {avgscore:.2f}")
	return value

def quiz_user(df):
	totalscore = 0
	question_count = 0
	while True:
		questions = [word_question, spell_question, example_question, 
							meaning_question, synonym_question, synonym2_question]
		totalscore += random.choice(questions)()
		#totalscore += synonym2_question()
		question_count += 1
		print(f"Word count = 0:{df[df['iterations'] == 0].shape[0]}, 1:{df[df['iterations'] == 1].shape[0]}, >1:{df[~df['iterations'].isin([0,1])].shape[0]}")
		a = input(Fore.WHITE + f"\nScore: {totalscore:.2f}/{question_count}  (S)ave or (Q)uit? ").lower()
		if a == 's' or a == 'q':
			dft = df.drop(columns=['weights', 'probabilities'])
			dft.to_excel(file_path, index=False)
			print(f"Saved {file_path}")
		if a == 'q':
			break
		
if __name__ == "__main__":
	file_path = 'difficult words.xlsx' 
	print(f"Loading {file_path}")
	df = load_data(file_path)
	
	a = input('1=positive, 2=negative, 3=neutral: ')
	if a.isdigit(): posneg = int(a)
	else: posneg = 0
		
	quiz_user(df)