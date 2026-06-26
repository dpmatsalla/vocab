import requests
import sqlite3
import time

API_KEY = "GVP2FkSxEww2HcGJQv5bU7185Czln1oD7gbx4p5ufgT5y9wQ"

MAX_ARTICLES_PER_RUN = 500   # adjustable
START_YEAR = 2024

conn = sqlite3.connect("nyt.db")
cur = conn.cursor()

cur.executescript("""

CREATE TABLE IF NOT EXISTS articles (

    id TEXT PRIMARY KEY,

    title TEXT,

    pub_date TEXT,

    url TEXT,

    text TEXT
);

CREATE TABLE IF NOT EXISTS coverage (

    year INTEGER,

    month INTEGER,

    status TEXT,

    PRIMARY KEY (year, month)
);

""")


def build_text(doc):

    parts = [

        doc.get("headline", {}).get("main", ""),

        doc.get("abstract", ""),

        doc.get("lead_paragraph", ""),

        doc.get("snippet", "")
    ]

    return "\n".join(

        p.strip()

        for p in parts

        if p
    )


def month_done(year, month):

    cur.execute(

        "SELECT status FROM coverage WHERE year=? AND month=?",

        (year, month)
    )

    r = cur.fetchone()

    return r and r[0] == "complete"


def mark_month(year, month, status):

    cur.execute("""

    INSERT OR REPLACE INTO coverage

    VALUES (?,?,?)

    """, (year, month, status))

    conn.commit()


def ingest_month(year, month, limit):

    print(f"\n{year}-{month}")

    url = f"https://api.nytimes.com/svc/archive/v1/{year}/{month}.json?api-key={API_KEY}"

    r = requests.get(url, timeout=60)

    if r.status_code == 429:

        print("API limit reached")
        return 0

    docs = r.json()["response"]["docs"]

    added = 0

    for d in docs:

        if added >= limit:
            break

        article_id = d["_id"]

        cur.execute(

            "SELECT 1 FROM articles WHERE id=?",

            (article_id,)
        )

        if cur.fetchone():
            continue

        text = build_text(d)

        if len(text) < 200:
            continue

        cur.execute("""

        INSERT INTO articles

        VALUES (?,?,?,?,?)

        """, (

            article_id,

            d["headline"]["main"],

            d["pub_date"],

            d["web_url"],

            text
        ))

        conn.commit()

        added += 1

        if added % 50 == 0:

            print(f"{added} articles saved")

    if added < limit:

        mark_month(year, month, "complete")

    return added


def run():

    total_added = 0

    for year in range(START_YEAR, 2027):

        for month in range(1, 13):

            if month_done(year, month):

                continue

            added = ingest_month(

                year,

                month,

                MAX_ARTICLES_PER_RUN - total_added
            )

            total_added += added

            if total_added >= MAX_ARTICLES_PER_RUN:

                print("\nRun limit reached")
                return


run()