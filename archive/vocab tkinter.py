import tkinter as tk
from tkinter import messagebox
import pandas as pd
import random
import re
import pronouncing
from difflib import SequenceMatcher
from colorama import init
from nltk.corpus import wordnet, words

# Initialize colorama
init()

def load_data(file_path):
	return pd.read_excel(file_path)

def select_random_word(df):
	df['iterations'] = df['iterations'].fillna(0)
	df['avgscore'] = df['avgscore'].fillna(0)
	max_iterations = df['iterations'].max()
	df['weights'] = max_iterations - df['iterations'] + 1
	total_weight = df['weights'].sum()
	df['probabilities'] = df['weights'] / total_weight
	random_row = df.sample(n=1, weights=df['probabilities']).iloc[0]
	w = random_row['word'].lower().strip()
	syn = random_row['synonym']
	if isinstance(syn, str): 
		syn = syn.strip()
	i, a = random_row['iterations'], random_row['avgscore']
	return w, random_row['type'], random_row['meaning'], random_row['usage'], syn, i, a

def blank_out_word(sentence, word):
	return re.sub(re.escape(word), '______', sentence, flags=re.IGNORECASE)

def format_text(text):
	return ' '.join(text.split())

def is_close_match(word, guess, threshold=0.8):
	return SequenceMatcher(None, word, guess).ratio() >= threshold

def present_choices(correct_word, df):
	correct_letter = correct_word[0].lower()
	try:
		incorrect_words = df[(df['word'] != correct_word) & (df['word'].str.lower().str.startswith(correct_letter))] \
						.sample(n=3, random_state=random.randint(1, 1000))['word'].str.lower().tolist()
	except:
		print(f"Error selecting choices for word: {correct_word}")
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
		return False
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
		print(f"Close, {guess} is a synonym")
		return 0.75
	elif not is_english_word(guess):
		print(f"{guess} is not an English word")
	else:
		defn = get_definitions(guess)
		if len(defn) > 0: print(f"No, {guess} means '{defn[0]}'.")
		else: print("Incorrect.")
	return 0.5

class VocabularyQuizApp:
	def __init__(self, root, df):
		self.root = root
		self.df = df
		self.totalscore = 0
		self.question_count = 0

		self.setup_ui()

	def setup_ui(self):
		self.root.title("Vocabulary Quiz")
		self.root.geometry("600x400")

		self.score_label = tk.Label(self.root, text=f"Score: {self.totalscore}/{self.question_count}")
		self.score_label.pack()

		self.question_frame = tk.Frame(self.root)
		self.question_frame.pack()

		self.answer_frame = tk.Frame(self.root)
		self.answer_frame.pack()

		self.next_button = tk.Button(self.root, text="Next Question", command=self.next_question)
		self.next_button.pack()

		self.exit_button = tk.Button(self.root, text="Exit", command=self.root.quit)
		self.exit_button.pack()

		self.next_question()

	def update_score(self, value):
		self.totalscore += value
		self.question_count += 1
		self.score_label.config(text=f"Score: {self.totalscore}/{self.question_count}")

	def clear_frames(self):
		for widget in self.question_frame.winfo_children():
			widget.destroy()
		for widget in self.answer_frame.winfo_children():
			widget.destroy()

	def next_question(self):
		self.clear_frames()
		questions = [self.word_question, self.spell_question, self.example_question, self.meaning_question, self.synonym_question]
		random.choice(questions)()

	def word_question(self):
		value = 1
		word, word_type, meaning, sentence, synonym, iterations, avgscore = select_random_word(self.df)

		definitions = get_definitions(word)
		examples = get_examples(word)
		blank_sentence = blank_out_word(sentence, word)

		tk.Label(self.question_frame, text=f"TYPE: {word_type}").pack()
		tk.Label(self.question_frame, text=f"MEANING: {format_text(meaning)}").pack()
		for definition in definitions:
			tk.Label(self.question_frame, text=f"DEFINITION: {blank_out_word(definition, word)}").pack()
		tk.Label(self.question_frame, text=f"SENTENCE: {format_text(blank_sentence)}").pack()
		for example in examples:
			tk.Label(self.question_frame, text=f"EXAMPLE: {blank_out_word(example, word)}").pack()

		guess_entry = tk.Entry(self.answer_frame)
		guess_entry.pack()
		guess_button = tk.Button(self.answer_frame, text="Guess", command=lambda: self.check_word_answer(guess_entry.get(), word, value, word_type, meaning, sentence, synonym, iterations, avgscore))
		guess_button.pack()

	def check_word_answer(self, guess, word, value, word_type, meaning, sentence, synonym, iterations, avgscore):
		guess = guess.strip()
		if guess.lower() == word.lower():
			messagebox.showinfo("Result", f"Correct! +{value} points")
			self.update_score(value)
		elif is_close_match(word.lower(), guess.lower()):
			value *= 0.75
			messagebox.showinfo("Result", f"Close! The word is '{word}'. +{value:.2f} points")
			self.update_score(value)
		else:
			value *= wrong_guess(word, guess)
			self.hint_word(word, value, word_type, meaning, sentence, synonym, iterations, avgscore)

	def hint_word(self, word, value, word_type, meaning, sentence, synonym, iterations, avgscore):
		self.clear_frames()
		tk.Label(self.question_frame, text=f"HINT: First letter is '{word[0]}'").pack()
		if isinstance(synonym, str):
			tk.Label(self.question_frame, text=f"SYNONYM: '{synonym}'").pack()
		synonyms = get_synonyms(word)
		if len(synonyms) > 0:
			tk.Label(self.question_frame, text=f"SYNONYMS: {', '.join(synonyms)}").pack()
		rhyme = get_rhyming_word(word)
		if rhyme:
			tk.Label(self.question_frame, text=f"Rhymes with '{rhyme}'").pack()
		syllables = get_syllable_count(word)
		if syllables:
			tk.Label(self.question_frame, text=f"Syllables: {syllables}").pack()

		guess_entry = tk.Entry(self.answer_frame)
		guess_entry.pack()
		guess_button = tk.Button(self.answer_frame, text="Guess Again", command=lambda: self.check_word_answer(guess_entry.get(), word, value, word_type, meaning, sentence, synonym, iterations, avgscore))
		guess_button.pack()

	def spell_question(self):
		value = 1
		word, word_type, meaning, sentence, synonym, iterations, avgscore = select_random_word(self.df)

		tk.Label(self.question_frame, text=f"TYPE: {word_type}").pack()
		tk.Label(self.question_frame, text=f"MEANING: {format_text(meaning)}").pack()
		tk.Label(self.question_frame, text=f"SENTENCE: {format_text(blank_out_word(sentence, word))}").pack()

		guess_entry = tk.Entry(self.answer_frame)
		guess_entry.pack()
		guess_button = tk.Button(self.answer_frame, text="Spell", command=lambda: self.check_spell_answer(guess_entry.get(), word, value, word_type, meaning, sentence, synonym, iterations, avgscore))
		guess_button.pack()

	def check_spell_answer(self, guess, word, value, word_type, meaning, sentence, synonym, iterations, avgscore):
		guess = guess.strip()
		if guess.lower() == word.lower():
			messagebox.showinfo("Result", f"Correct! +{value} points")
			self.update_score(value)
		elif is_close_match(word.lower(), guess.lower()):
			value *= 0.75
			messagebox.showinfo("Result", f"Close! The correct spelling is '{word}'. +{value:.2f} points")
			self.update_score(value)
		else:
			value *= wrong_guess(word, guess)
			self.hint_word(word, value, word_type, meaning, sentence, synonym, iterations, avgscore)

	def example_question(self):
		value = 1
		word, word_type, meaning, sentence, synonym, iterations, avgscore = select_random_word(self.df)

		tk.Label(self.question_frame, text=f"Complete the sentence:").pack()
		tk.Label(self.question_frame, text=blank_out_word(sentence, word)).pack()

		choices = present_choices(word, self.df)
		for i, choice in enumerate(choices):
			choice_button = tk.Button(self.answer_frame, text=choice, command=lambda c=choice: self.check_example_answer(c, word, value, word_type, meaning, sentence, synonym, iterations, avgscore))
			choice_button.pack()

	def check_example_answer(self, guess, word, value, word_type, meaning, sentence, synonym, iterations, avgscore):
		if guess.lower() == word.lower():
			messagebox.showinfo("Result", f"Correct! +{value} points")
			self.update_score(value)
		else:
			value = 0
			incorrect_meaning = self.df[self.df['word'] == guess]['meaning'].values[0]
			messagebox.showinfo("Result", f"No, '{guess}' means '{incorrect_meaning}'. The word was '{word}'")
			self.update_score(value)
		self.update_word_stats(word, value, iterations, avgscore)
		self.next_question()

	def meaning_question(self):
		value = 1
		word, word_type, meaning, sentence, synonym, iterations, avgscore = select_random_word(self.df)

		tk.Label(self.question_frame, text=f"Meaning of '{word}':").pack()

		choices = df[(df['word'] != word) & (df['type'] == word_type)].sample(n=3, random_state=random.randint(1, 1000))['meaning'].tolist()
		choices += [meaning]
		random.shuffle(choices)

		for i, choice in enumerate(choices):
			choice_button = tk.Button(self.answer_frame, text=choice, command=lambda c=choice: self.check_meaning_answer(c, word, value, word_type, meaning, sentence, synonym, iterations, avgscore))
			choice_button.pack()

	def check_meaning_answer(self, guess, word, value, word_type, meaning, sentence, synonym, iterations, avgscore):
		if guess == meaning:
			messagebox.showinfo("Result", f"Correct! +{value} point")
			self.update_score(value)
		else:
			value = 0
			messagebox.showinfo("Result", f"No, the meaning of '{word}' is '{meaning}'")
			self.update_score(value)
		self.update_word_stats(word, value, iterations, avgscore)
		self.next_question()
	
	def synonym_question(self):
		value = 1
		while True:
			word, word_type, meaning, sentence, synonym, iterations, avgscore = select_random_word(self.df)
			synonyms = get_synonyms(word)
			if len(synonyms) > 2:
				break

		if isinstance(synonym, str):
			synonyms.append(synonym)

		tk.Label(self.question_frame, text=f"A synonym of '{word}':").pack()
		guess_entry = tk.Entry(self.answer_frame)
		guess_entry.pack()
		guess_button = tk.Button(self.answer_frame, text="Submit", command=lambda: self.check_synonym_answer(guess_entry.get(), word, synonyms, value, word_type, meaning, sentence, synonym, iterations, avgscore))
		guess_button.pack()

	def check_synonym_answer(self, guess, word, synonyms, value, word_type, meaning, sentence, synonym, iterations, avgscore):
		guess = guess.strip().lower()
		correct_syn = False
		for syn in synonyms:
			if is_close_match(syn, guess):
				correct_syn = syn
				break

		if correct_syn:
			messagebox.showinfo("Result", f"Correct! +{value} point")
			self.update_score(value)
		else:
			value *= 0.5
			if pd.isna(synonym):
				syn = random.choice(synonyms)
				synonyms.remove(syn)
			else:
				syn = synonym
				synonyms.remove(syn)
			messagebox.showinfo("Result", f"No, HINT: a synonym is '{syn}'")
		
			guess_entry = tk.Entry(self.answer_frame)
			guess_entry.pack()
			guess_button = tk.Button(self.answer_frame, text="Submit", command=lambda: self.check_synonym_answer_step2(guess_entry.get(), word, synonyms, value, word_type, meaning, sentence, iterations, avgscore))
			guess_button.pack()

	def check_synonym_answer_step2(self, guess, word, synonyms, value, word_type, meaning, sentence, iterations, avgscore):
		guess = guess.strip().lower()
		correct_syn = False
		for syn in synonyms:
			if is_close_match(syn, guess):
				correct_syn = syn
				break

		if correct_syn:
			messagebox.showinfo("Result", f"Correct! +{value} point")
			self.update_score(value)
		else:
			value = 0
			messagebox.showinfo("Result", f"No, synonyms are: {', '.join(synonyms)}")
			self.update_score(value)
		self.update_word_stats(word, value, iterations, avgscore)
		self.next_question()

	def update_score(self, value):
		self.total_score += value
		self.score_label.config(text=f"Score: {self.total_score:.2f}")

	def update_word_stats(self, word, value, iterations, avgscore):
		iterations += 1
		avgscore = ((iterations - 1) * avgscore + value) / iterations
		self.df.loc[self.df['word'] == word, 'iterations'] = iterations
		self.df.loc[self.df['word'] == word, 'avgscore'] = avgscore
	
	# Similarly, add the other question methods here...

def main():
	file_path = 'difficult words.xlsx'
	df = load_data(file_path)
	root = tk.Tk()
	app = VocabularyQuizApp(root, df)
	root.mainloop()

if __name__ == "__main__":
	main()