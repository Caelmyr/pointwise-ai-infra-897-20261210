VERSION = 1
SCHEMA = """
CREATE TABLE IF NOT EXISTS members(
    season TEXT, player TEXT, club TEXT NOT NULL, entered INTEGER NOT NULL,
    due INTEGER NOT NULL, max_fee INTEGER NOT NULL, anchor INTEGER NOT NULL,
    PRIMARY KEY(season,player)
) WITHOUT ROWID;
CREATE UNIQUE INDEX IF NOT EXISTS one_reference ON members(season) WHERE anchor=1;
CREATE TABLE IF NOT EXISTS games(
    id TEXT, season TEXT, first TEXT NOT NULL, second TEXT NOT NULL, official TEXT NOT NULL,
    kind TEXT NOT NULL, status TEXT NOT NULL, played INTEGER NOT NULL, filed INTEGER NOT NULL,
    home INTEGER NOT NULL, away INTEGER NOT NULL, PRIMARY KEY(season,id),
    FOREIGN KEY(season,first) REFERENCES members(season,player),
    FOREIGN KEY(season,second) REFERENCES members(season,player)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS report_cutoff ON games(season,filed);
CREATE TABLE IF NOT EXISTS challenges(
    session TEXT, season TEXT, entrant TEXT NOT NULL, partner TEXT NOT NULL, judge TEXT NOT NULL,
    booked INTEGER NOT NULL, at INTEGER NOT NULL, cost INTEGER NOT NULL, receipt TEXT,
    PRIMARY KEY(season,session), FOREIGN KEY(season,entrant) REFERENCES members(season,player),
    FOREIGN KEY(season,partner) REFERENCES members(season,player)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS permits(
    season TEXT, player TEXT, mode TEXT NOT NULL, hall TEXT NOT NULL,
    mark TEXT NOT NULL UNIQUE, body TEXT NOT NULL, PRIMARY KEY(season,player),
    FOREIGN KEY(season,player) REFERENCES members(season,player)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS boards(
    board TEXT, season TEXT, hall TEXT NOT NULL, mode TEXT NOT NULL, first TEXT NOT NULL, second TEXT NOT NULL,
    opens INTEGER NOT NULL, closes INTEGER NOT NULL, PRIMARY KEY(season,board),
    FOREIGN KEY(season,first) REFERENCES members(season,player),
    FOREIGN KEY(season,second) REFERENCES members(season,player)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS checkins(
    season TEXT, board TEXT, hall TEXT NOT NULL, minute INTEGER NOT NULL, body TEXT NOT NULL,
    PRIMARY KEY(season,board), FOREIGN KEY(season,board) REFERENCES boards(season,board)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS used_permits(
    mark TEXT NOT NULL PRIMARY KEY REFERENCES permits(mark), season TEXT NOT NULL, board TEXT NOT NULL,
    seat INTEGER NOT NULL CHECK(seat IN (1,2)), UNIQUE(season,board,seat),
    FOREIGN KEY(season,board) REFERENCES checkins(season,board)
) WITHOUT ROWID;
"""
