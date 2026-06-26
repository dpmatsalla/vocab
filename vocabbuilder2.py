print('importing libraries')
import json
import random
import os
import re
from difflib import SequenceMatcher
from colorama import init, Fore
from datetime import datetime
from functools import lru_cache
from nltk.corpus import wordnet

init(autoreset=True)
			
WORDS_FILE = 'words.txt'
WORDNET_CACHE_FILE = 'wordnet_cache.json'
DEFAULT_EASE = 2.5
print(f"Reading {WORDS_FILE}")

if not os.path.exists(WORDS_FILE):
	with open(WORDS_FILE, 'w') as file:
		file.write('serendipity\n')
	print(f"Created {WORDS_FILE}")

# FILE HANDLING

def default_word_data():
	return {
		'ask_count': 0,
		'avg_score': 0.0,
		'last_time': '',
		'interval_days': 0.0,
		'ease': DEFAULT_EASE,
		'due_at': '',
		'last_score': 0.0
	}

def parse_word_line(parts):
	data = default_word_data()
	if len(parts) >= 4:
		data.update({
			'ask_count': int(parts[1]),
			'avg_score': float(parts[2]),
			'last_time': parts[3]
		})
	if len(parts) >= 8:
		data.update({
			'interval_days': float(parts[4]),
			'ease': float(parts[5]),
			'due_at': parts[6],
			'last_score': float(parts[7])
		})
	return data

def load_words():
	words = {}
	with open(WORDS_FILE, 'r') as file:
		for line in file:
			line = line.strip().lower()
			if not line:
				continue
			parts = line.split(',')
			word = parts[0]
			if len(parts) >= 4:
				try:
					words[word] = parse_word_line(parts)
				except ValueError:
					words[word] = default_word_data()
			else:
				words[word] = default_word_data()
	# Statistics
	zero_ask_count = sum(
		1 for data in words.values()
		if data['ask_count'] == 0
	)
	due_count = sum(1 for data in words.values() if is_due(data))
	print(f"- Total words: {len(words)}")
	print(f"- where ask_count = 0: {zero_ask_count}")
	print(f"- due now: {due_count}")
	return words

def save_words(words):
	with open(WORDS_FILE, 'w') as file:
		for word in sorted(words.keys()):
			d = words[word]
			if d['ask_count'] > 0:
				file.write(
					f"{word},{d['ask_count']},{d['avg_score']:.3f},{d['last_time']},"
					f"{d.get('interval_days', 0.0):.3f},{d.get('ease', DEFAULT_EASE):.3f},"
					f"{d.get('due_at', '')},{d.get('last_score', 0.0):.3f}\n"
				)
			else:
				file.write(f"{word}\n")

# WORDNET HELPERS

@lru_cache(maxsize=1)
def load_wordnet_cache():
	if not os.path.exists(WORDNET_CACHE_FILE):
		return {}
	try:
		with open(WORDNET_CACHE_FILE, 'r', encoding='utf-8') as file:
			cache = json.load(file)
	except (OSError, json.JSONDecodeError):
		return {}
	return cache if isinstance(cache, dict) else {}

def save_wordnet_cache(cache):
	try:
		with open(WORDNET_CACHE_FILE, 'w', encoding='utf-8') as file:
			json.dump(cache, file, ensure_ascii=True, indent=2, sort_keys=True)
	except OSError as exc:
		print(f"{Fore.YELLOW}Could not save WordNet cache: {exc}")

def prepare_cached_word_info(info):
	if not info:
		return None
	info = dict(info)
	info['synonym_set'] = frozenset(info.get('synonyms', []))
	return info

@lru_cache(maxsize=1)
def get_wordnet_word_set():
	return frozenset(wordnet.words())

@lru_cache(maxsize=1)
def get_wordnet_word_list():
	return tuple(get_wordnet_word_set())

@lru_cache(maxsize=None)
def get_synsets(word):
	return tuple(wordnet.synsets(word))

@lru_cache(maxsize=None)
def get_words_starting_with(first_letter):
	return tuple(
		w for w in get_wordnet_word_list()
		if w.startswith(first_letter)
	)

@lru_cache(maxsize=None)
def get_pos_words_starting_with(pos, first_letter):
	return tuple(
		w for w in get_words_starting_with(first_letter)
		if get_synsets(w) and get_synsets(w)[0].pos() == pos
	)

def sanitize_hint_list(items, target):
	#Removes the target word and simple variants from WordNet outputs.

	if not items:
		return []
	t = target.lower()
	cleaned = []
	for w in items:
		if not w:
			continue
		lw = w.lower()

		# remove exact match
		if lw == t:
			continue

		# remove simple plural/suffix variants
		if lw.rstrip('s') == t or lw == t.rstrip('s'):
			continue

		# remove substring contamination
		if t in lw or lw in t:
			continue

		cleaned.append(lw)

	# deduplicate while preserving order
	seen = set()
	result = []
	for w in cleaned:
		if w not in seen:
			seen.add(w)
			result.append(w)

	return result
	
@lru_cache(maxsize=None)
def preprocess_wordnet(word):
	word = word.lower()
	cache = load_wordnet_cache()
	if word in cache:
		return prepare_cached_word_info(cache[word])

	synsets = get_synsets(word)
	if not synsets:
		return None
	senses = {
		'noun': [],
		'verb': [],
		'adjective': [],
		'adverb': []
	}
	synonym_set = set()
	antonym_set = set()
	hypernym_set = set()
	hyponym_set = set()
	for syn in synsets:
		pos = syn.pos()
		# map WordNet POS → readable buckets
		if pos == 'n':
			bucket = 'noun'
		elif pos == 'v':
			bucket = 'verb'
		elif pos in ('a', 's'):
			bucket = 'adjective'
		elif pos == 'r':
			bucket = 'adverb'
		else:
			continue

		definition = syn.definition()
		examples = syn.examples()

		senses[bucket].append({
			'definition': definition,
			'example': examples[0] if examples else None
		})

		# collect lexical relations
		for lemma in syn.lemmas():
			synonym_set.add(lemma.name().lower())
			for ant in lemma.antonyms():
				antonym_set.add(ant.name().lower())
		for h in syn.hypernyms():
			hypernym_set.add(h.lemma_names()[0].lower())
		for h in syn.hyponyms():
			hyponym_set.add(h.lemma_names()[0].lower())

	synonyms = sanitize_hint_list(list(synonym_set), word)
	info = {
		'senses': senses,
		'synonyms': synonyms,
		'antonyms': sanitize_hint_list(list(antonym_set), word),
		'hypernyms': sanitize_hint_list(list(hypernym_set), word),
		'hyponyms': sanitize_hint_list(list(hyponym_set), word),
	}
	cache[word] = info
	save_wordnet_cache(cache)
	return prepare_cached_word_info(info)

def show_incorrect_with_definition(guess):
	if guess == '':
		return
	synsets = get_synsets(guess)
	if synsets:
		# show top 1–2 definitions only
		print(f"{Fore.RED}Incorrect. Meaning of '{guess}':")
		for s in synsets[:2]:
			print(f"{Fore.RED}- {s.definition()}")
	else:
		print(f"{Fore.RED}Incorrect. No definition for '{guess}'.")

def is_close_match(guess, word, threshold=0.8):
	return SequenceMatcher(None, guess.lower(), word.lower()).ratio() >= threshold

#def blank_out_word(text, word):
#	return text.replace(word, '_____').replace(word.capitalize(), '_____')

def blank_out_word(text, word):
	word = word.lower()

	def replacer(match):
		matched = match.group(0)
		lower = matched.lower()
		# --- y → ies (plural) ---
		if word.endswith('y') and lower == word[:-1] + 'ies':
			return '_____s'
		# --- y → ied (past tense) ---
		if word.endswith('y') and lower == word[:-1] + 'ied':
			return '_____ed'
		# --- simple plural ---
		if lower == word + 's':
			return '_____s'
		# --- past tense 1 ---
		if lower == word + 'ed':
			return '_____ed'
		# --- past tense 2 ---
		if lower == word + 'd':
			return '_____ed'
		# --- present participle ---
		if lower == word + 'ing':
			return '_____ing'
		# --- base word ---
		if lower == word:
			return '_____'
		return matched
	pattern = re.compile(rf'\b{re.escape(word)}\w*\b', re.IGNORECASE)
	return pattern.sub(replacer, text)

def is_synonym(guess, word_info):
	return guess.lower() in word_info.get('synonym_set', set())

def is_valid_word(word):
	return word.lower() in get_wordnet_word_set()

def add_distractors(filtered, candidates, word, limit=3):
	for candidate in candidates:
		candidate = candidate.lower()
		if candidate != word.lower() and candidate not in filtered:
			filtered.append(candidate)
		if len(filtered) >= limit:
			break

def get_vocab_distractors(word, vocabulary_words):
	if not vocabulary_words:
		return []
	word = word.lower()
	first_letter = word[0]
	vocab = [
		w.lower() for w in vocabulary_words
		if w and w.lower() != word
	]
	same_letter = [w for w in vocab if w.startswith(first_letter)]
	other_words = [w for w in vocab if not w.startswith(first_letter)]
	random.shuffle(same_letter)
	random.shuffle(other_words)
	return same_letter + other_words

def get_similar_words(word, vocabulary_words=None):
	synsets = get_synsets(word)

	if not synsets:
		return [word.lower()]

	syn = synsets[0]
	pos = syn.pos()
	first_letter = word[0].lower()

	candidates = set()

	# 1. semantic siblings (best)
	for hyper in syn.hypernyms():
		for hypo in hyper.hyponyms():
			for lemma in hypo.lemma_names():
				candidates.add(lemma.lower())

	# also include synonyms
	for lemma in syn.lemmas():
		candidates.add(lemma.name().lower())

	# clean + normalize
	candidates = {
		w.replace('_', ' ')
		for w in candidates
		if w.lower() != word.lower()
	}

	# 2. enforce first-letter rule
	filtered = [
		w for w in candidates
		if w.startswith(first_letter)
	]

	# 3. prefer current vocabulary before global WordNet fallbacks
	if len(filtered) < 3:
		add_distractors(filtered, get_vocab_distractors(word, vocabulary_words), word)

	# 4. fallback: same POS + same letter
	if len(filtered) < 3:
		pos_candidates = [
			w for w in get_pos_words_starting_with(pos, first_letter)
			if w.startswith(first_letter) and w != word.lower()
		]
		filtered.extend(pos_candidates)

	# 5. fallback: same letter only
	if len(filtered) < 3:
		fallback = [
			w for w in get_words_starting_with(first_letter)
			if w != word.lower()
		]
		filtered.extend(fallback)

	# 6. final fallback (guarantee)
	if len(filtered) < 3:
		fallback = [
			w for w in get_wordnet_word_list()
			if w != word.lower()
		]
		filtered.extend(fallback)

	# remove duplicates
	filtered = list(set(filtered))

	# sample
	sample = random.sample(filtered, min(3, len(filtered)))

	return sample + [word.lower()]

def word_shape(word):
	return ''.join(
		'-' if char in "-' " else '_'
		for char in word
	)

def build_progressive_hints(word, info, vocabulary_words=None):
	hints = [
		f"First letter: {word[0]}",
		f"Length: {len(word)} letters ({word_shape(word)})"
	]
	if info.get('synonyms'):
		hints.append(f"Synonym: {info['synonyms'][0]}")
	elif info.get('antonyms'):
		hints.append(f"Antonym: {info['antonyms'][0]}")
	if info.get('hypernyms'):
		hints.append(f"Category: {info['hypernyms'][0]}")
	elif info.get('hyponyms'):
		hints.append(f"Example subtype: {info['hyponyms'][0]}")
	choices = get_similar_words(word, vocabulary_words)
	random.shuffle(choices)
	hints.append(f"Choices: {', '.join(choices)}")
	return hints

def score_for_hint_count(hint_count, misspelled=False):
	scores = [1.0, 0.8, 0.65, 0.5, 0.25]
	score = scores[min(hint_count, len(scores) - 1)]
	if misspelled:
		score = max(0.2, score - 0.1)
	return score

def check_answer(guess, word, info, hint_count):
	if guess == word.lower():
		return score_for_hint_count(hint_count), "Correct!"
	if is_close_match(guess, word):
		score = score_for_hint_count(hint_count, misspelled=True)
		return score, f"Correct but misspelled: {word}"
	if is_synonym(guess, info):
		return None, "Synonym. Good meaning, but try for the exact word."
	return None, None

# STATS

def parse_datetime(timestamp):
	if not timestamp:
		return None
	try:
		return datetime.fromisoformat(timestamp)
	except ValueError:
		return None

def is_due(data):
	if data.get('ask_count', 0) == 0:
		return True
	due_at = parse_datetime(data.get('due_at', ''))
	if not due_at:
		return True
	return due_at <= datetime.now()

def update_spaced_repetition(data, score):
	now = datetime.now()
	ease = data.get('ease', DEFAULT_EASE)
	interval = data.get('interval_days', 0.0)

	if score >= 0.9:
		interval = max(1.0, interval * ease)
		ease += 0.15
	elif score >= 0.5:
		interval = max(0.5, interval * 1.6)
		ease = max(1.3, ease - 0.05)
	elif score > 0:
		interval = 0.25
		ease = max(1.3, ease - 0.2)
	else:
		interval = 0.05
		ease = max(1.3, ease - 0.3)

	data['interval_days'] = interval
	data['ease'] = ease
	data['due_at'] = datetime.fromtimestamp(
		now.timestamp() + interval * 86400
	).isoformat(timespec='seconds')
	data['last_score'] = score

def update_word_stats(words, word, score):
	d = words[word]
	n = d['ask_count'] + 1
	d['avg_score'] = ((d['avg_score'] * d['ask_count']) + score) / n
	d['ask_count'] = n
	d['last_time'] = datetime.now().isoformat(timespec='seconds')
	update_spaced_repetition(d, score)
	print(
		f"{Fore.GREEN}Score: {score:.2f}".rstrip('0').rstrip('.') +
		f". Avg: {d['avg_score']:.2f}".rstrip('0').rstrip('.') +
		f". Count: {n}" +
		f". Next: {d['due_at']}"
	)
def format_pos(pos):
	mapping = {
		'n': 'Noun',
		'v': 'Verb',
		'a': 'Adjective',
		's': 'Adjective (satellite)',
		'r': 'Adverb'
	}
	return mapping.get(pos, f'Unknown ({pos})')
	
# QUIZ ENGINE
def quiz_user(word, vocabulary_words=None):
	info = preprocess_wordnet(word)
	if not info:
		print(f"{Fore.RED}No data for '{word}' — removing.")
		return None
	
	print(f"{Fore.WHITE}Type an answer, '?' for a hint, or '!' to reveal.")
	for pos, items in info['senses'].items():
		if not items:
			continue
		print(f"{Fore.CYAN}{pos.upper()}:")

		for s in items:
			print(f"{Fore.YELLOW}- {blank_out_word(s['definition'], word)}")
			if s['example']:
				print(f"{Fore.YELLOW}  e.g. {blank_out_word(s['example'], word)}")
	
	hints = build_progressive_hints(word, info, vocabulary_words)
	hint_count = 0
	wrong_guesses = []

	while True:
		guess = input(f"{Fore.CYAN}Answer: ").strip().lower()
		if guess == '?':
			if hint_count < len(hints):
				print(f"{Fore.YELLOW}Hint {hint_count + 1}: {hints[hint_count]}")
				hint_count += 1
			else:
				print(f"{Fore.YELLOW}No more hints. Use '!' to reveal.")
			continue
		if guess == '!':
			print(f"{Fore.RED}The word was {word}.")
			return 0.0
		if not guess:
			continue

		score, message = check_answer(guess, word, info, hint_count)
		if score is not None:
			print(f"{Fore.GREEN}{message}")
			return score
		if message:
			print(f"{Fore.YELLOW}{message}")
			continue

		wrong_guesses.append(guess)
		show_incorrect_with_definition(guess)
		if len(wrong_guesses) >= 2 and hint_count < len(hints):
			print(f"{Fore.YELLOW}Hint {hint_count + 1}: {hints[hint_count]}")
			hint_count += 1

def days_since(timestamp):
	last = parse_datetime(timestamp)
	if not last:
		return 9999
	delta = datetime.now() - last
	return delta.days + delta.seconds / 86400

def select_session_mode(words):
	due_count = sum(1 for data in words.values() if is_due(data))
	new_count = sum(1 for data in words.values() if data['ask_count'] == 0)
	hard_count = sum(
		1 for data in words.values()
		if data['ask_count'] > 0 and data.get('avg_score', 0.0) < 0.5
	)
	print(f"\n{Fore.CYAN}Session mode")
	print(f"{Fore.WHITE}1. Due review ({due_count})")
	print(f"{Fore.WHITE}2. All words ({len(words)})")
	print(f"{Fore.WHITE}3. New words ({new_count})")
	print(f"{Fore.WHITE}4. Hard words ({hard_count})")
	choice = input(f"{Fore.CYAN}Choose mode [1]: ").strip()
	return {
		'1': 'due',
		'2': 'all',
		'3': 'new',
		'4': 'hard'
	}.get(choice or '1', 'due')

def filter_words_for_mode(words, mode):
	if mode == 'all':
		return words
	if mode == 'new':
		return {
			word: data for word, data in words.items()
			if data['ask_count'] == 0
		}
	if mode == 'hard':
		return {
			word: data for word, data in words.items()
			if data['ask_count'] > 0 and data.get('avg_score', 0.0) < 0.5
		}
	return {
		word: data for word, data in words.items()
		if is_due(data)
	}

def choose_word(words, mode='due'):
	weighted = []
	candidates = filter_words_for_mode(words, mode) or words

	for word, d in candidates.items():
		ask = d['ask_count']
		score = d['avg_score']
		elapsed = days_since(d['last_time'])

		# fewer asks → higher priority
		ask_factor = 1 / (1 + ask)

		# lower score → higher priority
		score_factor = 1 - score

		# older → higher priority
		time_factor = min(3, (elapsed + 1) ** 0.5)
		overdue_factor = 0
		due_at = parse_datetime(d.get('due_at', ''))
		if due_at:
			overdue_days = (datetime.now() - due_at).total_seconds() / 86400
			overdue_factor = max(0, min(3, overdue_days))
		priority = (2 * ask_factor) + (3 * score_factor) + (1.5 * time_factor)
		priority += 2 * overdue_factor
		weighted.append((word, priority))

	total = sum(p for _, p in weighted)
	r = random.uniform(0, total)

	upto = 0
	for word, p in weighted:
		if upto + p >= r:
			return word
		upto += p

def classify_score(score):
	if score == 1.0:
		return 'first_try'
	if score >= 0.7:
		return 'strong'
	if score == 0.0:
		return 'failed'
	return 'partial'

def print_session_summary(session_results, words, cache_entries_before):
	cache_entries_after = len(load_wordnet_cache())
	print(f"\n{Fore.CYAN}Session summary")
	if not session_results:
		print(f"{Fore.YELLOW}No words practised.")
		return

	total = len(session_results)
	total_score = sum(item['score'] for item in session_results)
	counts = {
		'first_try': 0,
		'strong': 0,
		'partial': 0,
		'failed': 0
	}
	for item in session_results:
		counts[classify_score(item['score'])] += 1

	hardest = sorted(
		session_results,
		key=lambda item: (item['score'], item['word'])
	)[:5]
	due_count = sum(1 for data in words.values() if is_due(data))
	new_count = sum(1 for data in words.values() if data['ask_count'] == 0)

	print(f"{Fore.GREEN}Words practised: {total}")
	print(f"{Fore.GREEN}Average score: {total_score / total:.2f}")
	print(f"{Fore.GREEN}Correct first try: {counts['first_try']}")
	print(f"{Fore.GREEN}Correct with light help: {counts['strong']}")
	print(f"{Fore.GREEN}Correct with heavier help: {counts['partial']}")
	print(f"{Fore.GREEN}Failed: {counts['failed']}")
	print(f"{Fore.GREEN}Due now: {due_count}")
	print(f"{Fore.GREEN}New words remaining: {new_count}")
	print(f"{Fore.GREEN}New cache entries: {cache_entries_after - cache_entries_before}")
	print(
		f"{Fore.YELLOW}Hardest words: " +
		', '.join(item['word'] for item in hardest)
	)
		
# MAIN LOOP
def main():
	total_score = 0
	count = 0
	words = load_words()
	session_results = []
	cache_entries_before = len(load_wordnet_cache())
	mode = select_session_mode(words)

	while True:
		word = choose_word(words, mode)
		due_at = words[word].get('due_at', '') or 'now'
		print(
			f"\n{Fore.WHITE}--- New Word ({mode}):  tries {words[word]['ask_count']}, "
			f"score {words[word]['avg_score']}, due {due_at}"
		)

		score = quiz_user(word, words.keys())
		# Remove invalid words
		if score is None:
			del words[word]
			save_words(words)
			continue
		update_word_stats(words, word, score)
		session_results.append({'word': word, 'score': score})

		total_score += score
		count += 1
		print(f"{Fore.GREEN}Total_Score: {total_score:.2f}/{count}")
		new_words = input(f"{Fore.CYAN}Add words (q=quit,d=delete): ").strip().lower()
		if new_words == 'q':
			save_words(words)
			break
		if new_words == 'd':
			if input("Are you sure? (y/N) ").lower() == 'y':
				del words[word]
				print(f"Deleted '{word}'.")
				save_words(words)
				continue
			else:
				continue
		if new_words:
			for w in new_words.split():
				if w not in words and is_valid_word(w):
					words[w] = default_word_data()
					print(f"{Fore.GREEN}Added {w}")
		save_words(words)
	print_session_summary(session_results, words, cache_entries_before)

if __name__ == "__main__":
	main()
