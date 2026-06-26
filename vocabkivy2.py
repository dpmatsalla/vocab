# Vocabulary Quiz App – Kivy interface with NYT-style usage examples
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
from functools import lru_cache
from nltk.corpus import wordnet, words

SCHEDULE_COLUMNS = ("last_seen", "next_due", "ease", "streak", "interval_days")
DEFAULT_EASE = 2.0

#  Download the words corpus if not already done
#import nltk
#nltk.download('words')
#nltk.download('wordnet')

# ---------------------------------------------------------------------------
# Cache the English word list so is_english_word() doesn't rebuild it every call
# ---------------------------------------------------------------------------
_ENGLISH_WORDS: set | None = None

def _get_english_words() -> set:
	global _ENGLISH_WORDS
	if _ENGLISH_WORDS is None:
		_ENGLISH_WORDS = set(words.words())
	return _ENGLISH_WORDS


# ---------------------------------------------------------------------------
# Data helpers
# ---------------------------------------------------------------------------

def load_data(file_path: str) -> pd.DataFrame:
	"""Load the vocabulary Excel file."""
	data = pd.read_excel(file_path)
	data.attrs["persistent_columns"] = list(data.columns)
	return normalize_vocab_data(data)


def normalize_vocab_data(data: pd.DataFrame) -> pd.DataFrame:
	"""Normalize stable vocabulary columns once after loading."""
	for column in ("word", "type", "pos-neg"):
		if column in data:
			data[column] = data[column].fillna("").astype(str).str.strip().str.lower()
	if "synonym" in data:
		data["synonym"] = data["synonym"].fillna("").astype(str).str.strip().str.lower()
	if "iterations" in data:
		data["iterations"] = pd.to_numeric(data["iterations"], errors="coerce").fillna(0)
	if "avgscore" in data:
		data["avgscore"] = pd.to_numeric(data["avgscore"], errors="coerce").fillna(0.0)
	ensure_spaced_repetition_columns(data)
	build_choice_indexes(data)
	return data


def ensure_spaced_repetition_columns(data: pd.DataFrame) -> None:
	"""Add and normalize spaced repetition columns without breaking old sheets."""
	persistent_columns = list(data.attrs.get("persistent_columns", data.columns))
	for column in SCHEDULE_COLUMNS:
		if column not in data:
			data[column] = pd.NA
		if column not in persistent_columns:
			persistent_columns.append(column)

	data["last_seen"] = pd.to_datetime(data["last_seen"], errors="coerce")
	data["next_due"] = pd.to_datetime(data["next_due"], errors="coerce")
	data["ease"] = (
		pd.to_numeric(data["ease"], errors="coerce")
		.fillna(DEFAULT_EASE)
		.clip(lower=1.3, upper=3.0)
	)
	data["streak"] = pd.to_numeric(data["streak"], errors="coerce").fillna(0).astype(int)
	data["interval_days"] = (
		pd.to_numeric(data["interval_days"], errors="coerce")
		.fillna(0.0)
		.clip(lower=0)
	)
	data.attrs["persistent_columns"] = persistent_columns


def build_choice_indexes(data: pd.DataFrame) -> None:
	"""Cache stable row-index groups used for distractor choices."""
	by_first_letter = {}
	for idx, word in data["word"].items():
		if word:
			by_first_letter.setdefault(word[0], []).append(idx)
	data.attrs["by_first_letter"] = by_first_letter
	data.attrs["by_type"] = {
		word_type: group.index.tolist()
		for word_type, group in data.groupby("type", sort=False)
	}
	data.attrs["by_word"] = {
		word: idx
		for idx, word in data["word"].items()
		if word
	}
	data.attrs["all_indices"] = data.index.tolist()


def select_random_word(df: pd.DataFrame, posneg: str, pos: str) -> tuple:
	#Return a random word row weighted by how poorly / infrequently it has been practised.  
	# Higher weight → seen less / scored worse
	weights = (
		df["iterations"].max() / (df["iterations"] + 0.01)
		/ (df["avgscore"] ** 2 + 0.001)
	)
	weights *= spaced_repetition_multiplier(df)

	# Filter by sentiment
	if posneg == "Positive words":
		weights = weights.where(df["pos-neg"] == "p", 0)
	elif posneg == "Negative words":
		weights = weights.where(df["pos-neg"] == "n", 0)
	elif posneg == "Neutral words":
		weights = weights.where(~df["pos-neg"].isin(["p", "n"]), 0)

	# Filter by part-of-speech
	if pos not in ("All", "All Parts"):
		weights = weights.where(df["type"] == pos, 0)

	total_weight = weights.sum()
	if total_weight == 0:
		raise ValueError(f"No words match filters: posneg={posneg!r}, pos={pos!r}")

	probabilities = weights / total_weight
	row = df.sample(n=1, weights=probabilities).iloc[0]

	return (
		row.name,
		row["word"].lower(),
		row["type"],
		row["meaning"],
		row["usage"],
		row["synonym"],
		row["iterations"],
		row["avgscore"],
	)


def spaced_repetition_multiplier(df: pd.DataFrame) -> pd.Series:
	"""Boost due words and greatly reduce not-yet-due words."""
	now = pd.Timestamp.now()
	due = df["next_due"].isna() | (df["next_due"] <= now)
	overdue_days = (
		(now - df["next_due"])
		.dt.total_seconds()
		.div(86400)
		.fillna(7)
		.clip(lower=0, upper=14)
	)
	multiplier = pd.Series(0.2, index=df.index, dtype=float)
	multiplier.loc[due] = 8.0 + overdue_days.loc[due]
	return multiplier


def filtered_vocab(df: pd.DataFrame, posneg: str, pos: str) -> pd.DataFrame:
	"""Apply the same filters used by word selection."""
	filtered = df
	if posneg == "Positive words":
		filtered = filtered[filtered["pos-neg"] == "p"]
	elif posneg == "Negative words":
		filtered = filtered[filtered["pos-neg"] == "n"]
	elif posneg == "Neutral words":
		filtered = filtered[~filtered["pos-neg"].isin(["p", "n"])]
	if pos not in ("All", "All Parts"):
		filtered = filtered[filtered["type"] == pos]
	return filtered


def due_count(df: pd.DataFrame, posneg: str, pos: str) -> int:
	"""Count due or never-seen words under the current filters."""
	filtered = filtered_vocab(df, posneg, pos)
	now = pd.Timestamp.now()
	return int((filtered["next_due"].isna() | (filtered["next_due"] <= now)).sum())


def update_spaced_repetition(df: pd.DataFrame, idx, score: float) -> tuple:
	"""Update review schedule for a word and return interval/ease/streak/next_due."""
	now = pd.Timestamp.now().replace(microsecond=0)
	ease = float(df.at[idx, "ease"])
	streak = int(df.at[idx, "streak"])
	current_interval = float(df.at[idx, "interval_days"])

	if score >= 0.85:
		streak += 1
		ease = min(3.0, ease + 0.15)
		interval_days = 1.0 if current_interval < 1 else current_interval * ease
	elif score >= 0.5:
		streak += 1
		interval_days = 1.0 if current_interval < 1 else current_interval * 1.5
	elif score > 0:
		streak = 0
		ease = max(1.3, ease - 0.15)
		interval_days = 1.0
	else:
		streak = 0
		ease = max(1.3, ease - 0.3)
		interval_days = 0.25

	interval_days = min(interval_days, 120.0)
	next_due = now + pd.Timedelta(days=interval_days)
	df.at[idx, "last_seen"] = now
	df.at[idx, "next_due"] = next_due
	df.at[idx, "ease"] = ease
	df.at[idx, "streak"] = streak
	df.at[idx, "interval_days"] = interval_days
	return interval_days, ease, streak, next_due


def format_due_time(value) -> str:
	"""Human-friendly compact due timestamp."""
	if pd.isna(value):
		return "now"
	due = pd.Timestamp(value)
	now = pd.Timestamp.now()
	if due <= now:
		return "now"
	delta = due - now
	if delta < pd.Timedelta(days=1):
		hours = max(1, round(delta.total_seconds() / 3600))
		return f"in {hours}h"
	return f"in {round(delta.total_seconds() / 86400)}d"

def blank_out_word(text, word):
	word = word.lower()
	last = word[-1]
	escaped_word = re.escape(word)
	
	def replacer(match):
		matched = match.group(0)
		lower = matched.lower()
		# --- y → ies (plural) ---
		if word.endswith('y') and lower == word[:-1] + 'ies':
			return '_____s'
		# --- y → ied (past tense) ---
		if word.endswith('y') and lower == word[:-1] + 'ied':
			return '_____ed'
		# --- doubled consonant + ed (libelled, averred) ---
		if lower == word + last + 'ed':
			return '_____ed'
		# --- doubled consonant + ing (running, stopping) ---
		if lower == word + last + 'ing':
			return '_____ing'
		# --- simple plural ---
		if lower == word + 's':
			return '_____s'
		# --- past tense ---
		if lower == word + 'ed':
			return '_____ed'
		# --- past tense (drop-e words like "love → loved") ---
		if lower == word + 'd':
			return '_____ed'
		# --- present participle ---
		if lower == word + 'ing':
			return '_____ing'
		# --- base word ---
		if lower == word:
			return '_____'
		return matched
	pattern = re.compile(rf'\b{escaped_word}\w*\b', re.IGNORECASE)
	return pattern.sub(replacer, text)

def format_text(text: str) -> str:
	"""Collapse whitespace / newlines so Kivy wraps cleanly."""
	return " ".join(str(text).split())

def is_close_match(word: str, guess: str, threshold: float = 0.8) -> bool:
	"""True when *guess* is similar enough to *word*."""
	return SequenceMatcher(None, word, guess).ratio() >= threshold

def present_choices(correct_word: str, df: pd.DataFrame) -> list:
	#Return a shuffled list of four words: the correct answer plus three
	#distractors that start with the same letter.
	correct_letter = correct_word[0].lower()
	pool_indices = [
		idx for idx in df.attrs["by_first_letter"].get(correct_letter, [])
		if df.at[idx, "word"] != correct_word
	]
	if len(pool_indices) < 3:
		# Fall back to any other word if not enough same-letter choices.
		pool_indices = [
			idx for idx in df.attrs["all_indices"]
			if df.at[idx, "word"] != correct_word
		]
	incorrect_indices = random.sample(pool_indices, min(3, len(pool_indices)))
	incorrect_words = df.loc[incorrect_indices, "word"].str.lower().tolist()

	choices = incorrect_words + [correct_word]
	random.shuffle(choices)
	return choices


def multiple_choice_values(
	df: pd.DataFrame,
	correct_index,
	correct_value,
	value_column: str,
	word_type: str,
) -> list:
	"""Return three distractors plus the correct value for a multiple-choice prompt."""
	pool_indices = [
		idx for idx in df.attrs["by_type"].get(word_type, [])
		if idx != correct_index
	]
	if len(pool_indices) < 3:
		pool_indices = [
			idx for idx in df.attrs["all_indices"]
			if idx != correct_index
		]
	if len(pool_indices) < 3:
		raise ValueError("not enough rows to build multiple-choice answers")

	choices = df.loc[random.sample(pool_indices, 3), value_column].tolist()
	choices.append(correct_value)
	random.shuffle(choices)
	return choices

def is_english_word(word: str) -> bool:
	return word.lower() in _get_english_words()

@lru_cache(maxsize=4096)
def _get_synsets(word: str) -> tuple:
	return tuple(wordnet.synsets(word.strip().lower()))

def get_definitions(word: str) -> list:
	return [syn.definition() for syn in _get_synsets(word)]

def get_examples(word: str) -> list:
	examples = []
	for syn in _get_synsets(word):
		if syn.examples():
			examples.append(syn.examples()[0])
	return examples

def get_synonyms(word: str) -> list:
	word = word.strip().lower()
	synonyms = []
	for syn in _get_synsets(word):
		for lemma in syn.lemmas():
			name = lemma.name().lower()
			if name != word and len(name) > 1:
				synonyms.append(name)
	return list(dict.fromkeys(synonyms))   # deduplicate while preserving order

def are_synonyms(word1: str, word2: str) -> bool:
	synsets1 = _get_synsets(word1)
	synsets2 = _get_synsets(word2)
	if not synsets1 or not synsets2:
		return False
	synonyms1 = {lemma.name() for s in synsets1 for lemma in s.lemmas()}
	synonyms2 = {lemma.name() for s in synsets2 for lemma in s.lemmas()}
	return not synonyms1.isdisjoint(synonyms2)

@lru_cache(maxsize=4096)
def _get_rhymes(word: str) -> tuple:
	return tuple(pronouncing.rhymes(word.strip().lower()))

def get_rhyming_word(word: str):
	rhymes = _get_rhymes(word)
	return random.choice(rhymes) if rhymes else None

@lru_cache(maxsize=4096)
def _get_pronunciations(word: str) -> tuple:
	return tuple(pronouncing.phones_for_word(word.strip().lower()))

def get_syllable_count(word: str):
	pronunciations = _get_pronunciations(word)
	return pronouncing.syllable_count(pronunciations[0]) if pronunciations else None

# App

class VocabQuizApp(App):

	def build(self):
		self.totalscore = 0.0
		self.question_count = 0
		self._answered = False		  # replaces the fragile text[0]=='E' hack

		Window.clearcolor = (0.0, 0.0, 0.0, 1)

		self.main_layout = BoxLayout(orientation="vertical", padding=10, spacing=10)

		# Question area
		self.question_layout = BoxLayout(orientation="vertical", padding=10, spacing=10)
		self.main_layout.add_widget(self.question_layout)

		# Next-question button
		self.next_button = Button(
			text="Next Question",
			size_hint=(1, 0.2),
			halign="center",
			markup=True,
			background_color=(0.3, 0.2, 0.6, 1),
			color=(0.9, 0.9, 0.9, 1),
		)
		self.next_button.on_release = self.next_question
		self.main_layout.add_widget(self.next_button)

		# Controls row
		menu_layout = GridLayout(cols=2, padding=10, spacing=10, size_hint=(1, 0.35))

		self.value_label = Label(text="", markup=True,
								 size_hint=(1, 0.1), color=(0.9, 0.9, 0.9, 1))
		menu_layout.add_widget(self.value_label)

		self.score_label = Label(
			text=f"Score={self.totalscore:.2f}/{self.question_count}",
			markup=True, size_hint=(1, 0.1), color=(0.9, 0.9, 0.9, 1),
		)
		menu_layout.add_widget(self.score_label)

		self.posneg_field = Spinner(
			text="All words",
			size_hint=(1, 0.1),
			background_color=(0.3, 0.4, 0.6, 1),
			color=(0.9, 0.9, 0.9, 1),
			values=("All words", "Positive words", "Negative words", "Neutral words"),
		)
		self.posneg_field.bind(text=self.update_posneg)
		menu_layout.add_widget(self.posneg_field)

		self.pos_field = Spinner(
			text="All Parts",
			size_hint=(1, 0.1),
			background_color=(0.3, 0.6, 0.4, 1),
			color=(0.9, 0.9, 0.9, 1),
			values=("All Parts", "noun", "verb", "adjective", "adverb"),
		)
		self.update_pos_values()
		menu_layout.add_widget(self.pos_field)
		self.update_score_label()

		self.save_button = Button(
			text="Saved",
			size_hint=(1, 0.1),
			background_color=(0.5, 0.4, 0.1, 1),
			color=(0.9, 0.9, 0.9, 1),
			on_release=self.save,
		)
		menu_layout.add_widget(self.save_button)

		self.exit_button = Button(
			text="Exit",
			size_hint=(1, 0.1),
			background_color=(0.6, 0.1, 0.1, 1),
			color=(0.9, 0.9, 0.9, 1),
			on_release=self.exiting,
		)
		menu_layout.add_widget(self.exit_button)
		self.main_layout.add_widget(menu_layout)

		# Start button
		self.start_button = Button(
			text="Vocabulary Builder",
			size_hint=(1, 0.3),
			background_color=(0.2, 0.5, 0.3, 1),
			color=(0.9, 0.9, 0.9, 1),
			on_release=lambda _: self.next_question(),   # FIX: was never bound
		)
		self.question_layout.add_widget(self.start_button)
		return self.main_layout

	# Spinner helpers

	def update_pos_values(self):
		dff = df
		posneg = self.posneg_field.text
		if posneg == "Positive words":
			dff = dff[dff["pos-neg"] == "p"]
		elif posneg == "Negative words":
			dff = dff[dff["pos-neg"] == "n"]
		elif posneg == "Neutral words":
			dff = dff[~dff["pos-neg"].isin(["p", "n"])]

		pos_list = ["noun", "verb", "adjective", "adverb"]
		type_counts = dff["type"].value_counts()
		counts = {p: int(type_counts.get(p, 0)) for p in pos_list}
		total_count = len(dff)

		values = [f"All Parts ({total_count})"] + [
			f"{p} ({counts[p]})" for p in pos_list
		]
		self.pos_field.values = values

		current_pos = self.pos_field.text.split(" ")[0]
		if current_pos == "All":
			self.pos_field.text = f"All Parts ({total_count})"
		else:
			for v in values:
				if v.startswith(current_pos):
					self.pos_field.text = v
					break
		self.update_score_label()

	def update_posneg(self, spinner, text):
		self.update_pos_values()

	def update_score_label(self):
		if not hasattr(self, "score_label") or not hasattr(self, "pos_field"):
			return
		pos_clean = self.pos_field.text.split(" ")[0]
		due = due_count(df, self.posneg_field.text, pos_clean)
		self.score_label.text = (
			f"Score={self.totalscore:.2f}/{self.question_count} | Due={due}"
		)

	# Persistence

	def save(self, instance=None):
		if self.save_button.text == "Save Progress":
			columns = [
				c for c in df.attrs.get("persistent_columns", df.columns)
				if c in df.columns
			]
			df.to_excel(file_path, columns=columns, index=False)
			self.save_button.text = "Saved"

	def exiting(self, instance):
		if self.save_button.text == "Save Progress":
			content = BoxLayout(orientation="vertical")
			content.add_widget(Label(text="Save Progress?"))
			yes_btn = Button(text="Yes", size_hint=(1, 0.4))
			no_btn = Button(text="No", size_hint=(1, 0.4))
			content.add_widget(yes_btn)
			content.add_widget(no_btn)
			popup = Popup(title="Confirm", content=content, size_hint=(0.6, 0.4))
			yes_btn.bind(on_release=lambda _: (self.save(), self.stop()))
			no_btn.bind(on_release=lambda _: self.stop())
			popup.open()
		else:
			self.stop()

	# Question flow

	def next_question(self, *args):
		self.question_layout.clear_widgets()
		self.next_button.background_color = (0.3, 0.2, 0.6, 1)
		self.value = 1.0
		self._answered = False
		self.value_label.text = f"Value={self.value:.2f} points"

		pos_clean = self.pos_field.text.split(" ")[0]   # strip count suffix
		try:
			(self.current_index,
			 self.word, self.word_type, self.meaning,
			 self.sentence, self.synonym,
			 self.iterations, self.avgscore) = select_random_word(
				df, self.posneg_field.text, pos_clean
			)
		except ValueError as e:
			self._show_error(str(e))
			return

		self.next_button.text = (
			f"[size=20]\n\n[/size]"
			f"word: iterations={self.iterations}; avgscore={self.avgscore:.2f}"
			f"; due={format_due_time(df.at[self.current_index, 'next_due'])}"
			f"[size=20]\n\n[/size][b]Next Question[/b]"
		)

		question_fns = [
			self.word_question,
			self.meaning_question,
			self.sentence_question,
			self.spell_question,
		]
		synonyms = get_synonyms(self.word)
		if isinstance(self.synonym, str) and self.synonym:
			synonyms.append(self.synonym)
		if len(synonyms) >= 3:
			question_fns.append(self.synonym_question)
		question_fn = random.choice(question_fns)
		question_fn()

	def set_focus(self, dt):
		self.answer_input.focus = True
		text = self.answer_input.text
		start = text.find("_")
		end = text.rfind("_") + 1
		if start != -1 and end > start:
			self.answer_input.select_text(start, end)

	def _show_error(self, msg: str):
		#Display an error message in the question area.
		lbl = Label(text=f"[b]Error:[/b] {msg}", markup=True,
					color=(1, 0.4, 0.4, 1), size_hint=(1, 1))
		self.question_layout.add_widget(lbl)

	# Question type 1 – free-type the word

	def word_question(self):
		definitions = get_definitions(self.word)
		examples = get_examples(self.word)
		blank_sentence = blank_out_word(self.sentence, self.word)

		question = (
			f"[b]Type[/b]: {self.word_type}\n"
			f"[b]Meaning[/b]: {format_text(self.meaning)}"
		)
		for defn in definitions:
			question += f"\n[b]Definition[/b]: {blank_out_word(defn, self.word)}"
		question += f"\n[b]Sentence[/b]: {format_text(blank_sentence)}"
		for ex in examples:
			question += f"\n[b]Example[/b]: {blank_out_word(ex, self.word)}"

		scroll_view = ScrollView(size_hint=(1, 0.85), do_scroll_x=False)
		self.question_label = Label(
			text=question, markup=True,
			size_hint=(1, None), color=(0.9, 0.9, 0.9, 1),
			padding=(20, 20),
			text_size=(self.main_layout.width, None),
			halign="left", valign="top",
		)
		self.question_label.bind(texture_size=self.question_label.setter("size"))
		scroll_view.add_widget(self.question_label)
		self.question_layout.add_widget(scroll_view)

		self.answer_input = TextInput(
			hint_text="Type your answer here",
			size_hint=(1, 0.15), multiline=False,
			background_color=(0.3, 0.2, 0.3, 1),
			foreground_color=(0.9, 0.9, 0.9, 1),
			font_size="24sp", halign="center",
		)
		self.answer_input.bind(on_text_validate=self.check_word)
		self.question_layout.add_widget(self.answer_input)
		Clock.schedule_once(self.set_focus, 0.1)

	def check_word(self, instance):
		if self._answered:
			return
		guess = self.answer_input.text.strip()

		if guess.lower() == self.word.lower():
			self.update_score(True)

		elif is_close_match(self.word.lower(), guess.lower()):
			self.value *= 0.75
			self.value_label.text = f"Value={self.value:.2f} points"
			self.question_label.text += (
				f"[size=20]\n\n[/size]"
				f"[b]Close! The word is '{self.word}'. +{self.value:.2f} points[/b]"
			)
			self.update_score(True)

		elif self.value > 0.5:
			self.value *= 0.5
			self.value_label.text = f"Value={self.value:.2f} points"
			synonyms = get_synonyms(self.word)
			if isinstance(self.synonym, str) and self.synonym:
				synonyms.append(self.synonym)
			for syn in synonyms:
				if is_close_match(guess, syn):
					self.question_label.text += (
						f"[size=20]\n\n[/size][b]Close![/b] '{syn}' is a synonym."
					)
					self.value *= 1.6
					self.value_label.text = f"Value={self.value:.2f} points"
					Clock.schedule_once(self.set_focus, 0.1)
					return
			rhyme = get_rhyming_word(self.word)
			syllables = get_syllable_count(self.word)
			self.question_label.text += (
				f"[size=20]\n\n[/size][b]First letter[/b]: '{self.word[0]}'"
			)
			if synonyms:
				self.question_label.text += f"\n[b]Synonyms[/b]: {', '.join(synonyms)}"
			if rhyme:
				self.question_label.text += f"\n[b]Rhymes with[/b]: '{rhyme}'"
			if syllables:
				self.question_label.text += f"\n[b]Syllables[/b]: {syllables}"
			Clock.schedule_once(self.set_focus, 0.1)

		elif self.value > 0.25:
			self.value /= 2
			self.value_label.text = f"Value={self.value:.2f} points"
			choices = present_choices(self.word, df)
			self.question_label.text += (
				"[size=20]\n\n[/size][b]Choices[/b]: " + ", ".join(choices)
			)

		else:
			self.value = 0
			self.answer_input.text = self.word
			self.update_score(True)

	# Question type 2 – spell a partly revealed word

	def spell_question(self):
		definitions = get_definitions(self.word)
		blank_sentence = blank_out_word(self.sentence, self.word)

		question = (
			f"[b]Type[/b]: {self.word_type}\n"
			f"[b]Meaning[/b]: {format_text(self.meaning)}"
		)
		for defn in definitions:
			question += f"\n[b]Definition[/b]: {blank_out_word(defn, self.word)}"
		question += f"\n[b]Sentence[/b]: {format_text(blank_sentence)}"

		self.question_label = Label(
			text=question,
			size_hint=(1, 0.5), color=(0.9, 0.9, 0.9, 1), markup=True,
			text_size=(self.main_layout.width, None), halign="left", valign="middle",
		)
		self.question_layout.add_widget(self.question_label)

		self.letters = 0
		self.answer_input = TextInput(
			text=self.word[: self.letters] + "_" * (len(self.word) - self.letters),
			size_hint=(1, 0.1), multiline=False,
			background_color=(0.3, 0.2, 0.3, 1),
			foreground_color=(0.9, 0.9, 0.9, 1),
			font_size="24sp", halign="center",
		)
		self.answer_input.focus = True
		self.answer_input.bind(on_text_validate=self.check_spell)
		self.question_layout.add_widget(self.answer_input)
		Clock.schedule_once(self.set_focus, 0.1)

	def check_spell(self, instance):
		if self._answered:
			return
		guess = self.answer_input.text
		if guess.lower() == self.word.lower():
			self.question_label.text += (
				f"[size=20]\n\n[/size][b]Correct! +{self.value:.2f} points[/b]"
			)
			self.update_score(True)
		else:
			self.letters += 1
			if self.letters >= len(self.word):
				self.value = 0
				self.answer_input.text = self.word
				self.update_score(True)
			else:
				self.value *= 0.7
				self.value_label.text = f"Value={self.value:.2f} points"
				self.answer_input.text = (
					self.word[: self.letters] + "_" * (len(self.word) - self.letters)
				)
				Clock.schedule_once(self.set_focus, 0.1)

	# Question type 3 – pick the correct meaning

	def meaning_question(self):
		self.choice_context = "meaning"
		self.question_label = Label(
			text=f"Meaning of the {self.word_type} '[b]{self.word}[/b]' is:",
			size_hint=(1, 0.2), color=(0.9, 0.9, 0.9, 1),
			markup=True,
			text_size=(self.main_layout.width, None), font_size="18sp",
		)
		self.question_layout.add_widget(self.question_label)

		try:
			choices = multiple_choice_values(
				df, self.current_index, self.meaning, "meaning", self.word_type
			)
		except ValueError:
			print(f"meaning_question: not enough rows for word={self.word!r}")
			self.next_question()
			return

		choices_layout = GridLayout(cols=2, padding=10, spacing=10, size_hint=(1, 0.5))
		self.buttons = []
		for choice in choices:
			btn = Button(
				text=choice,
				background_color=(0.2, 0.3, 0.6, 1),
				color=(0.9, 0.9, 0.9, 1),
				font_size="18sp",
				text_size=(self.main_layout.width / 2, None),
				halign="center", valign="middle",
			)
			btn.bind(
				on_release=lambda inst, c=choice: self.on_button_release(
					inst, c, self.meaning
				)
			)
			self.buttons.append(btn)
			choices_layout.add_widget(btn)
		self.question_layout.add_widget(choices_layout)

	def on_button_release(self, instance, guess, correct_choice):
		if self._answered:
			return
		if guess == correct_choice:
			instance.background_color = (0.0, 1.0, 0.0, 1)
			if getattr(self, "choice_context", None) == "meaning":
				self.question_label.text += (
					f"[size=20]\n\n[/size]Correct. '[b]{self.word}[/b]' means "
					f"'{format_text(self.meaning)}'."
				)
			else:
				defns = get_definitions(correct_choice)
				self.question_label.text += (
					f"[size=20]\n\n[/size]Correct. '{correct_choice}' is the word."
				)
				if defns:
					self.question_label.text += f"\n'{correct_choice}' means '{defns[0]}'."
			self.update_score(False)
		else:
			self.value = 0
			instance.background_color = (1.0, 0.0, 0.0, 1)
			for btn in self.buttons:
				if btn.text == correct_choice:
					btn.background_color = (0.0, 1.0, 0.0, 1)

			if getattr(self, "choice_context", None) == "meaning":
				self.question_label.text += (
					f"[size=20]\n\n[/size]No. '[b]{self.word}[/b]' means "
					f"'{format_text(self.meaning)}'."
				)
			else:
				defns_guess = get_definitions(guess)
				if defns_guess:
					idx = df.attrs["by_word"].get(guess)
					if idx is not None:
						iters = int(df.at[idx, "iterations"]) + 1
						avg = float(df.at[idx, "avgscore"])
						df.at[idx, "iterations"] = iters
						df.at[idx, "avgscore"] = ((iters - 1) * avg) / iters
						self.question_label.text += (
							f"[size=20]\n\n[/size]No, '{guess}' means '{defns_guess[0]}'. "
							f"iterations={iters}, avgscore={avg:.2f}."
						)

				defns_correct = get_definitions(correct_choice)
				if defns_correct:
					self.question_label.text += (
						f"[size=20]\n\n[/size]'{correct_choice}' means '{defns_correct[0]}'."
					)
			self.update_score(False)

	# Question type 4 – fill-in-the-blank sentence

	def sentence_question(self):
		self.choice_context = "word"
		self.question_label = Label(
			text=blank_out_word(self.sentence, self.word),
			size_hint=(1, 0.5), color=(0.9, 0.9, 0.9, 1), markup=True,
			text_size=(self.main_layout.width, None), font_size="18sp",
		)
		self.question_layout.add_widget(self.question_label)

		try:
			choices = multiple_choice_values(
				df, self.current_index, self.word, "word", self.word_type
			)
		except ValueError:
			print(f"sentence_question: not enough rows for word={self.word!r}")
			self.next_question()
			return

		choices_layout = GridLayout(cols=2, padding=10, spacing=10, size_hint=(1, 0.3))
		self.buttons = []
		for choice in choices:
			btn = Button(
				text=choice,
				background_color=(0.3, 0.2, 0.6, 1),
				color=(0.9, 0.9, 0.9, 1),
				font_size="18sp",
				text_size=(self.main_layout.width / 2, None),
				halign="center", valign="middle",
				on_release=lambda inst, c=choice: self.on_button_release(
					inst, c, self.word
				),
			)
			self.buttons.append(btn)
			choices_layout.add_widget(btn)
		self.question_layout.add_widget(choices_layout)

	# ------------------------------------------------------------------
	# Question type 5 – type a synonym
	# ------------------------------------------------------------------

	def synonym_question(self):
		self.synonyms = get_synonyms(self.word)
		if isinstance(self.synonym, str) and self.synonym:
			self.synonyms.append(self.synonym)
		if len(self.synonyms) < 3:
			self.word_question()
			return

		self.question_label = Label(
			text=f"A synonym of the {self.word_type} '[b]{self.word}[/b]': ",
			size_hint=(1, 0.5), color=(0.9, 0.9, 0.9, 1), markup=True,
			text_size=(self.main_layout.width, None), halign="left", valign="middle",
		)
		self.question_layout.add_widget(self.question_label)

		self.answer_input = TextInput(
			hint_text="Type your answer here",
			size_hint=(1, 0.1), multiline=False,
			background_color=(0.3, 0.2, 0.3, 1),
			foreground_color=(0.9, 0.9, 0.9, 1),
			font_size="24sp", halign="center",
		)
		self.answer_input.focus = True
		self.answer_input.bind(on_text_validate=self.check_synonym)
		self.question_layout.add_widget(self.answer_input)
		Clock.schedule_once(self.set_focus, 0.1)

	def check_synonym(self, instance):
		if self._answered:
			return
		guess = self.answer_input.text.strip()
		correct_syn = next(
			(syn for syn in self.synonyms if is_close_match(syn, guess)), None
		)
		if correct_syn:
			self.question_label.text += (
				"[size=20]\n\n[/size][b]Synonyms[/b]: " + ", ".join(self.synonyms)
			)
			self.update_score(True)
		else:
			self.value *= 0.5
			self.value_label.text = f"Value={self.value:.2f} points"
			defns = get_definitions(guess)
			if defns:
				# FIX: removed stray extra quote in original ("'{guess}'' means")
				self.question_label.text += (
					f"[size=20]\n\n[/size]No, '{guess}' means '{defns[0]}'."
				)

			if self.value > 0.4:	# first incorrect – give a hint
				hint_syn = (
					self.synonym
					if isinstance(self.synonym, str) and self.synonym in self.synonyms
					else random.choice(self.synonyms)
				)
				self.synonyms.remove(hint_syn)
				self.question_label.text += (
					f"[size=20]\n\n[/size][b]Hint[/b]: One synonym is '{hint_syn}'"
				)
			else:				   # second incorrect – reveal all and move on
				self.value = 0
				self.question_label.text += (
					"[size=20]\n\n[/size][b]Synonyms[/b]: " + ", ".join(self.synonyms)
				)
				self.update_score(True)

	# ------------------------------------------------------------------
	# Score tracking
	# ------------------------------------------------------------------

	def update_score(self, lock_input: bool):
		"""
		Record result and refresh UI.
		*lock_input* – True for free-text questions (make input read-only),
					   False for multiple-choice (buttons handle themselves).
		"""
		self._answered = True

		if lock_input:
			self.answer_input.readonly = True
			# Unbind all possible check handlers safely
			for handler in (self.check_word, self.check_spell, self.check_synonym):
				try:
					self.answer_input.unbind(on_text_validate=handler)
				except Exception:
					pass

		self.iterations = int(self.iterations) + 1
		self.totalscore += self.value
		self.question_count += 1
		self.avgscore = (
			(self.iterations - 1) * self.avgscore + self.value
		) / self.iterations

		df.at[self.current_index, "iterations"] = self.iterations
		df.at[self.current_index, "avgscore"] = self.avgscore
		interval_days, ease, streak, next_due = update_spaced_repetition(
			df, self.current_index, self.value
		)

		if self.value >= 0.5:
			self.next_button.text = "[b]Correct![/b]"
			self.next_button.background_color = (0.0, 1.0, 0.0, 1)
		elif self.value > 0:
			self.next_button.text = "[b]Correct[/b]"
			self.next_button.background_color = (0.8, 0.8, 0.0, 1)
		else:
			self.next_button.text = "[b]Incorrect[/b]"
			self.next_button.background_color = (1.0, 0.0, 0.0, 1)

		self.update_score_label()
		self.value_label.text = f"Earned {self.value:.2f} points"
		self.next_button.text += (
			f"[size=20]\n\n[/size]"
			f"[b]{self.word}[/b]: iterations={self.iterations}; "
			f"avgscore={self.avgscore:.2f}; streak={streak}; "
			f"ease={ease:.2f}; next due={format_due_time(next_due)}"
			f"[size=20]\n\n[/size][b]Next Question[/b]"
		)
		self.save_button.text = "Save Progress"

# Entry point

if __name__ == "__main__":
	print("Loading vocabulary file…")
	file_path = "difficult words.xlsx"
	df = load_data(file_path)
	VocabQuizApp().run()
