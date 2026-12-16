-- research tracker schema, version 1. run only on an empty database.

CREATE TABLE trackers (
    tracker_id INTEGER PRIMARY KEY,
    question TEXT NOT NULL,
    overview TEXT NOT NULL DEFAULT ''
);

CREATE TABLE sections (
    section_id INTEGER PRIMARY KEY,
    tracker_id INTEGER NOT NULL REFERENCES trackers (tracker_id),
    name TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT ''
);

-- committed papers only. a paper being saved lives in staged_papers.
CREATE TABLE papers (
    paper_id INTEGER PRIMARY KEY,
    tracker_id INTEGER NOT NULL REFERENCES trackers (tracker_id),
    sha256 TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    display_name TEXT NOT NULL,
    kind TEXT NOT NULL
        CHECK (kind IN ('new_angle', 'adds_to', 'redundant', 'not_relevant')),
    primary_section_id INTEGER REFERENCES sections (section_id),
    year INTEGER,
    card_json TEXT NOT NULL,
    classification_json TEXT NOT NULL,
    UNIQUE (tracker_id, sha256)
);

CREATE TABLE pages (
    paper_id INTEGER NOT NULL REFERENCES papers (paper_id) ON DELETE CASCADE,
    pdf_page INTEGER NOT NULL,
    text TEXT NOT NULL,
    PRIMARY KEY (paper_id, pdf_page)
);

CREATE TABLE staged_papers (
    paper_id INTEGER PRIMARY KEY,
    tracker_id INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    staged_at TEXT NOT NULL
);

CREATE TABLE jobs (
    job_id INTEGER PRIMARY KEY AUTOINCREMENT,
    tracker_id INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('open', 'interrupted')),
    started_at TEXT NOT NULL
);

PRAGMA user_version = 1;
