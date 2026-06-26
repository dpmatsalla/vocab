#App ID  aca763c4-1d19-4a62-a7f2-61c17ddae7f7
#API Key  GVP2FkSxEww2HcGJQv5bU7185Czln1oD7gbx4p5ufgT5y9wQ
#secret M2SvDTOayT0HtUHO7OPPB26TAMggYxBOd3fjQAwPDXoJhrVrlAX3jHhXv3bXVALT

import requests
import re
import time

API_KEY = "GVP2FkSxEww2HcGJQv5bU7185Czln1oD7gbx4p5ufgT5y9wQ"

REQUEST_DELAY = 3      # seconds between calls
MAX_PAGES = 5          # reduce pages to avoid hitting quota
MAX_RETRIES = 3


def get_page(word, page):

    url = "https://api.nytimes.com/svc/search/v2/articlesearch.json"

    params = {
        "q": word,
        "page": page,
        "api-key": API_KEY
    }

    for attempt in range(MAX_RETRIES):

        r = requests.get(url, params=params, timeout=15)

        if r.status_code == 200:
            return r.json()

        if r.status_code == 429:

            wait = (attempt + 1) * 5
            print(f"Rate limited. Waiting {wait}s...")
            time.sleep(wait)

        else:
            print("API error:", r.status_code)
            return None

    print("Skipping page due to repeated rate limits")
    return None


def search_articles(word):

    matches = []
    seen = set()

    for page in range(MAX_PAGES):

        data = get_page(word, page)

        if not data or "response" not in data:
            continue

        docs = data["response"]["docs"]

        for doc in docs:

            text_sources = [
                doc.get("lead_paragraph") or "",
                doc.get("snippet") or "",
                doc.get("abstract") or ""
            ]

            for text in text_sources:

                sentences = re.split(r'(?<=[.!?]) +', text)

                for s in sentences:

                    if re.search(rf"\b{re.escape(word)}\b", s, re.IGNORECASE):

                        key = (doc.get("web_url"), s.strip())

                        if key not in seen:

                            seen.add(key)

                            matches.append({
                                "sentence": s.strip(),
                                "url": doc.get("web_url"),
                                "headline": doc.get("headline", {}).get("main", "No headline")
                            })

        time.sleep(REQUEST_DELAY)

    return matches


def main():

    print("NYT sentence finder")
    print("Press Enter with no word to exit\n")

    while True:

        word = input("Enter a word to search for: ").strip()

        if word == "":
            print("Goodbye")
            break

        print("\nSearching NYT articles...\n")

        matches = search_articles(word)

        if not matches:
            print("No matches found\n")

        for m in matches:

            print(m["headline"])
            print("-", m["sentence"])
            print(m["url"])
            print()

        print("Total matching sentences:", len(matches))
        print("\n-----------------------------------\n")


if __name__ == "__main__":
    main()