#interface NYT for usage examples 
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.uix.spinner import Spinner
from kivy.clock import Clock
from kivy.core.window import Window
import pandas as pd
import random
import re
import pronouncing
from difflib import SequenceMatcher
from nltk.corpus import wordnet, words

# Download the words corpus if not already done
#nltk.download('words')
#nltk.download('wordnet')

def load_data(file_path):
	# Load the Excel file
	return pd.read_excel(file_path)

def select_random_word(posneg, pos):
	df['word'] = df['word'].str.strip().str.lower()
	df['synonym'] = df['synonym'].str.strip().str.lower()
	# Fill NaN with a zero
	df['iterations'] = df['iterations'].fillna(0)
	df['avgscore'] = df['avgscore'].fillna(0)
	# Calculate weights based on the iterations and avgscore
	max_iterations = df['iterations'].max()
	#df['weights'] = (max_iterations - df['iterations'])/2 + max_iterations*(1 - df['avgscore'])*2
	df['weights'] = max_iterations/(df['iterations'] + 0.01)/(df['avgscore']**2 + 0.001)
	#df.loc[df['avgscore'] < 0.1, 'weights'] *= 10
	#df.loc[df['iterations'] == 0, 'weights'] *= 5
	
	if posneg == 'Positive words': #only positives
		df.loc[df['pos-neg'] != 'p', 'weights'] = 0
	elif posneg == 'Negative words': #only negatives
		df.loc[df['pos-neg'] != 'n', 'weights'] = 0
	elif posneg == 'Neutral words': #no pos or negs
		df.loc[(df['pos-neg'] == 'p') | (df['pos-neg'] == 'n'), 'weights'] = 0

	if pos != 'All': #a specific part of speech
		df.loc[df['type'] != pos, 'weights'] = 0
			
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
	return re.sub(re.escape(word.strip().lower()), '______', sentence, flags=re.IGNORECASE)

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
		alert(f"error line 60 word= {word}")
	# Include the correct word in the choices
	choices = incorrect_words + [correct_word]
	random.shuffle(choices)
	return choices

def is_english_word(word):
	word_list = set(words.words())
	return word.lower() in word_list

def get_definitions(word):
	definitions = []
	for syn in wordnet.synsets(word.strip().lower()):
		definitions.append(syn.definition())
	return definitions

def get_examples(word):
	examples = []
	for syn in wordnet.synsets(word.strip().lower()):
		if syn.examples():
			examples.append(syn.examples()[0])
	return examples

def get_synonyms(word):
	synonyms = []
	word = word.strip().lower()
	for syn in wordnet.synsets(word):
		for lemma in syn.lemmas():
			if lemma.name().lower() != word and len(lemma.name()) > 1:
				synonyms.append(lemma.name().lower())
	synonyms = list(dict.fromkeys(synonyms))
	return synonyms

def are_synonyms(word1, word2):
	synsets1 = wordnet.synsets(word1.strip().lower())
	synsets2 = wordnet.synsets(word2.strip().lower())
	if not synsets1 or not synsets2:
		return False  # If no synsets are found for either word, they cannot be synonyms
	synonyms1 = {lemma.name() for synset in synsets1 for lemma in synset.lemmas()}
	synonyms2 = {lemma.name() for synset in synsets2 for lemma in synset.lemmas()}
	return not synonyms1.isdisjoint(synonyms2)
	
def get_rhyming_word(word):
	rhymes = pronouncing.rhymes(word.strip().lower())
	if rhymes:
		return random.choice(rhymes)
	else:
		return False

def get_syllable_count(word):
	pronunciations = pronouncing.phones_for_word(word.strip().lower())
	if pronunciations:
		return pronouncing.syllable_count(pronunciations[0])
	else:
		return False

class VocabQuizApp(App):
	def build(self):
		self.totalscore = 0
		self.question_count = 0
		# Setting window background color
		Window.clearcolor = (0.0, 0.0, 0.0, 1)
		self.main_layout = BoxLayout(orientation='vertical', padding=10, spacing=10)
		# Add question layout
		self.question_layout = BoxLayout(orientation='vertical', padding=10, spacing=10)
		self.main_layout.add_widget(self.question_layout)
		# Add next button, with word stats
		self.next_button = Button(text=f'Next Question', size_hint=(1, 0.2), halign='center', markup=True,
									background_color=(0.3, 0.2, 0.6, 1), color=(0.9, 0.9, 0.9, 1))
		self.next_button.on_release = self.next_question
		self.main_layout.add_widget(self.next_button)
		
		menu_layout = GridLayout(cols=2, padding=10, spacing=10, size_hint=(1, 0.35))
		# Add points label
		self.value_label = Label(text=f'', markup=True,
								size_hint=(1, 0.1), color=(0.9, 0.9, 0.9, 1))
		menu_layout.add_widget(self.value_label)
		# Add totalscore label
		self.score_label = Label(text=f'Score={self.totalscore:.2f}/{self.question_count}', markup=True,
								size_hint=(1, 0.1), color=(0.9, 0.9, 0.9, 1))
		menu_layout.add_widget(self.score_label)
		#Add posneg spinner
		self.posneg_field = Spinner(text='All words', size_hint=(1, 0.1),
								background_color=(0.3, 0.4, 0.6, 1), color=(0.9, 0.9, 0.9, 1), 
								values=('All words', 'Positive words', 'Negative words', 'Neutral words'))
		self.posneg_field.bind(text=self.update_posneg)
		menu_layout.add_widget(self.posneg_field)
		#Add pos button
		self.pos_field = Spinner(text='All Parts', size_hint=(1, 0.1),
								background_color=(0.3, 0.6, 0.4, 1), color=(0.9, 0.9, 0.9, 1), 
								values=('All Parts', 'noun', 'verb', 'adjective','adverb'))
		self.update_pos_values()
		menu_layout.add_widget(self.pos_field)
		#Add save button
		self.save_button = Button(text='Saved', size_hint=(1, 0.1), 
								background_color=(0.5, 0.4, 0.1, 1), color=(0.9, 0.9, 0.9, 1), 
								on_release=self.save)
		menu_layout.add_widget(self.save_button)
		# Add exit button
		self.exit_button = Button(text='Exit', size_hint=(1, 0.1), 
									background_color=(0.6, 0.1, 0.1, 1), color=(0.9, 0.9, 0.9, 1), 
									on_release=self.exiting)
		menu_layout.add_widget(self.exit_button)
		self.main_layout.add_widget(menu_layout)
		
		# Add big start button
		self.start_button = Button(text='Vocabulary Builder', size_hint=(1, 0.3), 
									background_color=(0.2, 0.5, 0.3, 1), color=(0.9, 0.9, 0.9, 1))
		self.question_layout.add_widget(self.start_button)
		return self.main_layout

	def update_pos_values(self):
		dff = df.copy()
	
		# Apply posneg filter
		posneg = self.posneg_field.text
		if posneg == 'Positive words':
			dff = dff[dff['pos-neg'] == 'p']
		elif posneg == 'Negative words':
			dff = dff[dff['pos-neg'] == 'n']
		elif posneg == 'Neutral words':
			dff = dff[~dff['pos-neg'].isin(['p','n'])]
	
		pos_list = ['noun','verb','adjective','adverb']
		counts = {pos: len(dff[dff['type'] == pos]) for pos in pos_list}
		total_count = len(dff)
	
		# Build spinner labels
		values = [f"All Parts ({total_count})"] + [
			f"{pos} ({counts[pos]})" for pos in pos_list]
		self.pos_field.values = values
	
		# keep selection consistent if possible
		current_pos = self.pos_field.text.split(" ")[0]
		if current_pos == "All":
			self.pos_field.text = f"All Parts ({total_count})"
		else:
			for v in values:
				if v.startswith(current_pos):
					self.pos_field.text = v
					break
		
	def update_posneg(self, spinner, text):
		self.update_pos_values()

	def save(self, instance):
		if self.save_button.text == "Save Progress":
			dft = df #.drop(columns=['weights', 'probabilities'])
			dft.to_excel(file_path, index=False)
			self.save_button.text = "Saved"

	def exiting(self, instance):
		if self.save_button.text == "Save Progress":
			content = BoxLayout(orientation='vertical')
			content.add_widget(Label(text="Save Progress?"))
			yes_btn = Button(text="Yes", size_hint=(1, 0.4))
			content.add_widget(yes_btn)
			no_btn = Button(text="No", size_hint=(1, 0.4))
			content.add_widget(no_btn)
			# Create the popup
			popup = Popup(title='Confirm', content=content,
					  size_hint=(0.6, 0.4))
			# Bind the close button to dismiss the popup
			yes_btn.bind(on_release=self.savestop)
			no_btn.bind(on_release=self.stop)
			# Open the popup
			popup.open()
		else:
			self.stop()
	def savestop(self, instance):
		self.save(instance)
		self.stop()

	def next_question(self):
		self.question_layout.clear_widgets()
		self.next_button.background_color = (0.3, 0.2, 0.6, 1)
		self.value = 1
		self.value_label.text = f"Value={self.value:.2f} points"
		#self.score_label.text = f"Score={self.totalscore:.2f}/{self.question_count}"
		
		#self.word, self.word_type, self.meaning, self.sentence, self.synonym, self.iterations, self.avgscore = select_random_word(self.posneg_field.text, self.pos_field.text)			
		pos_clean = self.pos_field.text.split(" ")[0]  # extract 'noun' from 'noun (14)'
		self.word, self.word_type, self.meaning, self.sentence, self.synonym, self.iterations, self.avgscore = \
			select_random_word(self.posneg_field.text, pos_clean)
		
		self.next_button.text = f"[size=20]\n\n[/size]word: iterations = {self.iterations}; avgscore = {self.avgscore:.2f}[size=20]\n\n[/size][b]Next Question[/b]"
		questions = [self.word_question, self.meaning_question, self.sentence_question, self.spell_question, self.synonym_question]
		random.choice(questions)()
		#self.sentence_question()

	def set_focus(self, dt):
		self.answer_input.focus = True
		text = self.answer_input.text
		# Find the indices of the first and last underscores
		start_index = text.find('_')
		end_index = text.rfind('_') + 1  # Add 1 to include the last underscore
		# Select the underscore characters
		if start_index != -1 and end_index != -1:
			self.answer_input.select_text(start_index, end_index)

	#Type 1
	def word_question(self):
		definitions = get_definitions(self.word)
		examples = get_examples(self.word)
		blank_sentence = blank_out_word(self.sentence, self.word)
		question = f"[b]Type[/b]: {self.word_type}\n[b]Meaning[/b]: {format_text(self.meaning)}"
		for definition in definitions:
			question += f"\n[b]Definition[/b]: {blank_out_word(definition, self.word)}"
		question += f"\n[b]Sentence[/b]: {format_text(blank_sentence)}"
		for example in examples:
			question += f"\n[b]Example[/b]: {blank_out_word(example, self.word)}"
		
		scroll_view = ScrollView(size_hint=(1, 0.85), do_scroll_x=False, do_scroll_y=True)
		self.question_label = Label(text=question, size_hint=(1, 0.8), color=(0.9, 0.9, 0.9, 1), markup=True, 
							padding=(20, 20), text_size=(self.main_layout.width, None), halign='left', valign='top')
		self.question_label.bind(texture_size=self.question_label.setter('size'))
		scroll_view.add_widget(self.question_label)
		self.question_layout.add_widget(scroll_view)

		self.answer_input = TextInput(hint_text="Type your answer here", size_hint=(1, 0.15), multiline=False, 
							background_color=(0.3, 0.2, 0.3, 1), foreground_color=(0.9, 0.9, 0.9, 1), 
							font_size='24sp', halign='center')
		self.answer_input.bind(on_text_validate=self.check_word)
		self.question_layout.add_widget(self.answer_input)
		self.answer_input.focus = True  # Automatically focus on the text input box
		Clock.schedule_once(self.set_focus, 0.1)

	def check_word(self, instance):
		guess = self.answer_input.text
		if guess.lower() == self.word.lower():
			self.update_score(1)
		elif is_close_match(self.word.lower(), guess.lower()):
			self.value *= 0.75
			self.value_label.text = f"Value={self.value:.2f} points"
			self.question_label.text += f"[size=20]\n\n[/size][b]Close! The word is '{self.word}'. +{self.value:.2f} points[/b]"
			self.update_score(1)
		elif self.value > 0.5:
			self.value *= 0.5
			self.value_label.text = f"Value={self.value:.2f} points"
			synonyms = get_synonyms(self.word)
			if isinstance(self.synonym, str):
				synonyms.append(self.synonym)
			for syn in synonyms:
				if is_close_match(guess, syn):
					self.question_label.text += f"[size=20]\n\n[/size][b]Close![/b]  {syn} is a synonym."
					self.value *= 1.6
					self.value_label.text = f"Value={self.value:.2f} points"
					return
			rhyme = get_rhyming_word(self.word)
			syllables = get_syllable_count(self.word)
			self.question_label.text += f"[size=20]\n\n[/size][b]First letter[/b]: '{self.word[0]}'"
			if len(synonyms) > 0: self.question_label.text += f"\n[b]Synonyms[/b]: {', '.join(syn for syn in synonyms)}"
			if rhyme: self.question_label.text += f"\n[b]Rhymes with[/b]: with '{rhyme}'"
			if syllables: self.question_label.text += f"\n[b]Syllables[/b]: {syllables}"
			Clock.schedule_once(self.set_focus, 0.1)
		elif self.value > 0.25:
			self.value /= 2
			self.value_label.text = f"Value={self.value:.2f} points"
			choices = present_choices(self.word, df)
			self.question_label.text += "[size=20]\n\n[/size][b]Choices[/b]: " + ', '.join(choice for choice in choices)
			#for choice in choices:
			#	self.question_label.text += f"{choice}, "
		else:
			self.value = 0
			self.answer_input.text = f"{self.word}"
			self.update_score(1)
	
	#Type 2		
	def spell_question(self):
		definitions = get_definitions(self.word)
		blank_sentence = blank_out_word(self.sentence, self.word)
		
		question = f"[b]Type[/b]: {self.word_type}\n[b]Meaning[/b]: {format_text(self.meaning)}"
		for definition in definitions:
			question += f"\n[b]Definition[/b]: {blank_out_word(definition, self.word)}"
		question += f"\n[b]Sentence[/b]: {format_text(blank_sentence)}"
		self.question_label = Label(text=question, size_hint=(1, 0.5), color=(0.9, 0.9, 0.9, 1), markup=True,
									text_size=(self.main_layout.width, None), halign='left', valign='middle')
		self.question_layout.add_widget(self.question_label)

		self.letters = 0
		self.answer_input = TextInput(text=self.word[:self.letters] + "_"*(len(self.word)-self.letters), 
									size_hint=(1, 0.1), multiline=False, 
									background_color=(0.3, 0.2, 0.3, 1), foreground_color=(0.9, 0.9, 0.9, 1), 
									font_size='24sp', halign='center')
		self.answer_input.focus = True  # Automatically focus on the text input box
		self.answer_input.bind(on_text_validate=self.check_spell)
		self.question_layout.add_widget(self.answer_input)
		Clock.schedule_once(self.set_focus, 0.1)

	def check_spell(self, instance):
		guess = self.answer_input.text
		if guess.lower() == self.word.lower():
			self.question_label.text += f"[size=20]\n\n[/size][b]Correct! +{self.value:.2f} points[/b]"
			self.update_score(1)
		else:
			self.letters += 1
			if self.letters >= len(self.word):
				self.value = 0
				self.answer_input.text = f"{self.word}"
				self.update_score(1)
			else:
				self.value *= 0.7
				self.value_label.text = f"Value={self.value:.2f} points"
				self.answer_input.text = self.word[:self.letters] + "_"*(len(self.word)-self.letters)
				Clock.schedule_once(self.set_focus, 0.1)
	
	#Type 3
	def meaning_question(self):
		self.question_label = Label(text=f"Meaning of the {self.word_type} '{self.word}' is:", size_hint=(1, 0.2), color=(0.9, 0.9, 0.9, 1), 
					text_size=(self.main_layout.width,None), font_size='18sp')
		self.question_layout.add_widget(self.question_label)
		try:
			choices = df[(df['word'] != self.word) & (df['type'] == self.word_type)] \
					.sample(n=3, random_state=random.randint(1, 1000))['meaning'].tolist()
		except:
			print(f"error line 360 word= {self.word} word_type= {self.word_type}")
			return 0
		choices += [self.meaning]  # the right answer
		random.shuffle(choices)
		
		choices_layout = GridLayout(cols=2, padding=10, spacing=10, size_hint=(1, 0.5))
		self.buttons = []
		for choice in choices:
			button = Button(text=choice, background_color=(0.2, 0.3, 0.6, 1), color=(0.9, 0.9, 0.9, 1), font_size='18sp',
							text_size=(self.main_layout.width/2,None), halign="center", valign="middle")
			button.bind(on_release=lambda instance, choice=choice: self.on_button_release(instance, choice, self.meaning))
			self.buttons.append(button)
			choices_layout.add_widget(button)
		self.question_layout.add_widget(choices_layout)

	def on_button_release(self, instance, guess, correct_choice):
		if self.value_label.text[0] == 'E': return
		if guess == correct_choice:
			instance.background_color = (0.0, 1.0, 0.0, 1)  # Green for correct answer
			defn = get_definitions(correct_choice)
			if len(defn) > 0: self.question_label.text += f"[size=20]\n\n[/size]Yes, '{correct_choice}'' means '{defn[0]}'."
		else:
			self.value = 0
			instance.background_color = (1.0, 0.0, 0.0, 1)  # Red for incorrect answer
			# Find and highlight the correct button
			for button in self.buttons:
				if button.text == correct_choice:
					button.background_color = (0.0, 1.0, 0.0, 1)  # Green for correct answer
			defn = get_definitions(guess)
			if len(defn) > 0: 
				df.loc[df['word'] == guess, 'iterations'] += 1
				iterations = df.loc[df['word'] == guess, 'iterations'].iloc[0]
				avgscore = df.loc[df['word'] == guess, 'avgscore'].iloc[0]
				df.loc[df['word'] == guess, 'avgscore'] = ((iterations-1)*avgscore + 0)/iterations
				self.question_label.text += f"[size=20]\n\n[/size]No, '{guess}' means '{defn[0]}'. iterations={iterations}, avgscore={avgscore:.2f}."
			defn = get_definitions(correct_choice)
			if len(defn) > 0: self.question_label.text += f"[size=20]\n\n[/size]'{correct_choice}'' means '{defn[0]}'."
			
		self.update_score(0)

	#Type 4
	def sentence_question(self):
		self.question_label = Label(text=blank_out_word(self.sentence,self.word), 
					size_hint=(1, 0.5), color=(0.9, 0.9, 0.9, 1), markup=True,
					text_size=(self.main_layout.width,None), font_size='18sp')
		self.question_layout.add_widget(self.question_label)
		try:
			choices = df[(df['word'] != self.word) & (df['type'] == self.word_type)] \
						.sample(n=3, random_state=random.randint(1, 1000))['word'].tolist()
		except:
			print(f"error line 400 word= {self.word} word_type= {self.word_type}")
			return 0
		choices += [self.word]
		random.shuffle(choices)
		
		choices_layout = GridLayout(cols=2, padding=10, spacing=10, size_hint=(1, 0.3))
		self.buttons = []
		for choice in choices:
			button = Button(text=choice, background_color=(0.3, 0.2, 0.6, 1), color=(0.9, 0.9, 0.9, 1), font_size='18sp',
							text_size=(self.main_layout.width/2,None), halign="center", valign="middle",
							on_release=lambda instance, choice=choice: self.on_button_release(instance, choice, self.word))
			self.buttons.append(button)
			choices_layout.add_widget(button)
		self.question_layout.add_widget(choices_layout)
	
	#Type 5
	def synonym_question(self):
		self.synonyms = get_synonyms(self.word)
		if isinstance(self.synonym, str):
			self.synonyms.append(self.synonym)
		if len(self.synonyms) < 3:
			self.next_question()
			return
		self.question_label = Label(text=f"A synonym of the {self.word_type} '{self.word}': ", size_hint=(1, 0.5), 
								color=(0.9, 0.9, 0.9, 1), markup=True,
								text_size=(self.main_layout.width, None), halign='left', valign='middle')
		self.question_layout.add_widget(self.question_label)

		self.answer_input = TextInput(hint_text="Type your answer here", size_hint=(1, 0.1), multiline=False, 
								background_color=(0.3, 0.2, 0.3, 1), foreground_color=(0.9, 0.9, 0.9, 1), 
								font_size='24sp', halign='center')
		self.answer_input.focus = True  # Automatically focus on the text input box
		self.answer_input.bind(on_text_validate=self.check_synonym)
		self.question_layout.add_widget(self.answer_input)
		Clock.schedule_once(self.set_focus, 0.1)
		
	def check_synonym(self, instance):
		guess = self.answer_input.text
		correct_syn = False
		for i, syn in enumerate(self.synonyms, 1):
			if is_close_match(syn, guess):
				correct_syn = syn
				break
		if correct_syn:
			self.question_label.text +=  "[size=20]\n\n[/size][b]Synonyms[/b]: " + ", ".join(self.synonyms)
			self.update_score(1)
		else:  #incorrect
			self.value *= 0.5
			self.value_label.text = f"Value={self.value:.2f} points"
			defn = get_definitions(guess)
			if len(defn) > 0: self.question_label.text += f"[size=20]\n\n[/size]No, '{guess}'' means '{defn[0]}'."
				
			if self.value > 0.4: #first incorrect, give hint
				if pd.isna(self.synonym):
					syn = random.choice(self.synonyms)
					self.synonyms.remove(syn)
				else:
					syn = self.synonym
					self.synonyms.remove(syn)
				self.question_label.text += f"[size=20]\n\n[/size][b]Hint[/b]: One synonym is '{syn}'"
			else:  #second incorrect
				self.value = 0
				self.question_label.text +=  "[size=20]\n\n[/size][b]Synonyms[/b]: " + ", ".join(self.synonyms)
				self.update_score(1)
			
	def update_score(self, type):
		if type == 1:
			self.answer_input.readonly = True
			self.answer_input.unbind(on_text_validate=self.check_word)
		self.iterations += 1
		self.totalscore += self.value
		self.question_count += 1
		self.avgscore = ((self.iterations-1)*self.avgscore + self.value)/self.iterations
		df.loc[df['word'] == self.word, 'iterations'] = self.iterations
		df.loc[df['word'] == self.word, 'avgscore'] = self.avgscore
		if self.value > 0:
			self.next_button.text = f"[b]Correct![/b]"
			self.score_label.text = f"Score={self.totalscore:.2f}/{self.question_count}"
			self.next_button.background_color = (0.0, 1.0, 0.0, 1)
		else:
			self.next_button.text = f"[b]Incorrect[/b]"
			self.score_label.text = f"Score={self.totalscore:.2f}/{self.question_count}"
			self.next_button.background_color = (1.0, 0.0, 0.0, 1)
		self.value_label.text = f"Earned {self.value:.2f} points"
		self.next_button.text += f"[size=20]\n\n[/size][b]{self.word}[/b]: iterations = {self.iterations}; avgscore = {self.avgscore:.2f}[size=20]\n\n[/size][b]Next Question[/b]"
		self.save_button.text = "Save Progress"

if __name__ == '__main__':
	print("loading xlsx file")
	file_path = 'difficult words.xlsx' 
	df = load_data(file_path)
	
	VocabQuizApp().run()