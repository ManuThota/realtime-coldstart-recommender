"""
Seeds the SQLite database with sample MovieLens-style data.
Run: python -m app.db.seed
"""

import json
import os
from sqlalchemy.orm import Session
from app.db.database import create_tables, SessionLocal, Item, Interaction
from app.core.logging import get_logger

logger = get_logger(__name__)

# 50 realistic sample movies with metadata
SAMPLE_MOVIES = [
    {"id": 1,  "title": "The Dark Knight",         "genres": "Action|Crime|Drama",       "tags": "batman|superhero|christopher nolan",  "overview": "Batman fights the Joker in Gotham City.",                "popularity_score": 0.98},
    {"id": 2,  "title": "Inception",                "genres": "Action|Sci-Fi|Thriller",   "tags": "dreams|mind-bending|christopher nolan","overview": "A thief who enters the dreams of others.",               "popularity_score": 0.97},
    {"id": 3,  "title": "The Shawshank Redemption", "genres": "Drama",                    "tags": "prison|hope|friendship",              "overview": "Two imprisoned men bond over years.",                    "popularity_score": 0.96},
    {"id": 4,  "title": "Pulp Fiction",             "genres": "Crime|Drama|Thriller",     "tags": "tarantino|nonlinear|violence",         "overview": "Various interconnected tales of crime in LA.",           "popularity_score": 0.95},
    {"id": 5,  "title": "Interstellar",             "genres": "Adventure|Drama|Sci-Fi",   "tags": "space|time|christopher nolan",         "overview": "A crew travels through a wormhole.",                    "popularity_score": 0.94},
    {"id": 6,  "title": "The Matrix",               "genres": "Action|Sci-Fi",            "tags": "virtual reality|simulation|bullets",  "overview": "A hacker discovers reality is a simulation.",           "popularity_score": 0.93},
    {"id": 7,  "title": "Goodfellas",               "genres": "Biography|Crime|Drama",    "tags": "mafia|scorsese|mob",                  "overview": "The rise and fall of a mobster.",                        "popularity_score": 0.92},
    {"id": 8,  "title": "The Silence of the Lambs", "genres": "Crime|Horror|Thriller",    "tags": "serial killer|fbi|hannibal",           "overview": "FBI trainee seeks help from a cannibal.",               "popularity_score": 0.91},
    {"id": 9,  "title": "Schindler's List",         "genres": "Biography|Drama|History",  "tags": "holocaust|wwii|spielberg",             "overview": "A businessman saves 1200 Jews during the Holocaust.",   "popularity_score": 0.90},
    {"id": 10, "title": "Fight Club",               "genres": "Drama|Thriller",           "tags": "twist|brad pitt|underground",          "overview": "An insomniac forms an underground fight club.",          "popularity_score": 0.89},
    {"id": 11, "title": "Forrest Gump",             "genres": "Comedy|Drama|Romance",     "tags": "life|destiny|tom hanks",               "overview": "Extraordinary events in one ordinary man's life.",      "popularity_score": 0.88},
    {"id": 12, "title": "The Godfather",            "genres": "Crime|Drama",              "tags": "mafia|don corleone|family",            "overview": "An aging crime boss transfers power to his son.",       "popularity_score": 0.97},
    {"id": 13, "title": "Gladiator",                "genres": "Action|Adventure|Drama",   "tags": "rome|revenge|russell crowe",           "overview": "A Roman general seeks vengeance as a gladiator.",       "popularity_score": 0.86},
    {"id": 14, "title": "The Lion King",            "genres": "Animation|Adventure|Drama","tags": "disney|lion|pride lands",              "overview": "A young lion prince flees his kingdom.",               "popularity_score": 0.85},
    {"id": 15, "title": "Titanic",                  "genres": "Drama|Romance",            "tags": "ship|love|disaster",                   "overview": "A wealthy girl falls for a poor artist on the Titanic.","popularity_score": 0.84},
    {"id": 16, "title": "Avengers: Endgame",        "genres": "Action|Adventure|Sci-Fi",  "tags": "marvel|avengers|thanos",               "overview": "The Avengers assemble to reverse Thanos' destruction.","popularity_score": 0.96},
    {"id": 17, "title": "Jurassic Park",            "genres": "Adventure|Sci-Fi|Thriller","tags": "dinosaurs|island|spielberg",           "overview": "A theme park with cloned dinosaurs goes wrong.",        "popularity_score": 0.87},
    {"id": 18, "title": "The Departed",             "genres": "Crime|Drama|Thriller",     "tags": "undercover|scorsese|boston",           "overview": "Cops and criminals play both sides.",                   "popularity_score": 0.88},
    {"id": 19, "title": "Parasite",                 "genres": "Comedy|Drama|Thriller",    "tags": "class|korean|bong joon-ho",            "overview": "A poor family schemes to infiltrate a wealthy one.",    "popularity_score": 0.89},
    {"id": 20, "title": "Whiplash",                 "genres": "Drama|Music",              "tags": "jazz|drumming|obsession",              "overview": "A young drummer is pushed to his limits.",              "popularity_score": 0.87},
    {"id": 21, "title": "La La Land",               "genres": "Drama|Music|Romance",      "tags": "jazz|los angeles|dreams",              "overview": "A jazz musician and actress fall in love.",             "popularity_score": 0.82},
    {"id": 22, "title": "Get Out",                  "genres": "Horror|Mystery|Thriller",  "tags": "race|twist|jordan peele",              "overview": "A Black man uncovers a horrifying secret.",             "popularity_score": 0.85},
    {"id": 23, "title": "Mad Max: Fury Road",       "genres": "Action|Adventure|Sci-Fi",  "tags": "post-apocalyptic|cars|desert",         "overview": "A wasteland warrior escapes with hostages.",           "popularity_score": 0.86},
    {"id": 24, "title": "1917",                     "genres": "Drama|War",                "tags": "wwi|one-shot|trench warfare",          "overview": "Two soldiers race to deliver a vital message.",         "popularity_score": 0.84},
    {"id": 25, "title": "Blade Runner 2049",        "genres": "Sci-Fi|Thriller",          "tags": "dystopia|replicants|future",           "overview": "A blade runner uncovers a long-buried secret.",         "popularity_score": 0.83},
    {"id": 26, "title": "Her",                      "genres": "Drama|Romance|Sci-Fi",     "tags": "ai|loneliness|future",                 "overview": "A man falls in love with an AI operating system.",      "popularity_score": 0.81},
    {"id": 27, "title": "The Social Network",       "genres": "Biography|Drama",          "tags": "facebook|zuckerberg|harvard",          "overview": "The founding of Facebook and its legal battles.",       "popularity_score": 0.85},
    {"id": 28, "title": "Gravity",                  "genres": "Adventure|Sci-Fi|Thriller","tags": "space|survival|astronaut",             "overview": "An astronaut must survive after her shuttle is destroyed.","popularity_score": 0.82},
    {"id": 29, "title": "No Country for Old Men",   "genres": "Crime|Drama|Thriller",     "tags": "coen brothers|hitman|texas",           "overview": "A hunter stumbles upon a drug deal gone wrong.",       "popularity_score": 0.87},
    {"id": 30, "title": "There Will Be Blood",      "genres": "Drama|Western",            "tags": "oil|greed|daniel day-lewis",           "overview": "A turn-of-the-century oil prospector rises to power.", "popularity_score": 0.83},
    {"id": 31, "title": "Spirited Away",            "genres": "Animation|Adventure|Fantasy","tags": "studio ghibli|spirits|miyazaki",     "overview": "A girl gets trapped in a spirit world.",               "popularity_score": 0.92},
    {"id": 32, "title": "The Grand Budapest Hotel", "genres": "Comedy|Drama|Mystery",     "tags": "wes anderson|quirky|europe",           "overview": "A concierge and lobby boy go on adventures.",           "popularity_score": 0.80},
    {"id": 33, "title": "Arrival",                  "genres": "Drama|Mystery|Sci-Fi",     "tags": "aliens|language|time",                "overview": "A linguist deciphers an alien language.",              "popularity_score": 0.84},
    {"id": 34, "title": "Dunkirk",                  "genres": "Action|Drama|History",     "tags": "wwii|evacuation|christopher nolan",   "overview": "Allied soldiers escape Dunkirk during WWII.",         "popularity_score": 0.83},
    {"id": 35, "title": "The Revenant",             "genres": "Adventure|Drama|Western",  "tags": "survival|revenge|leo dicaprio",        "overview": "A frontiersman survives a bear attack for revenge.",   "popularity_score": 0.82},
    {"id": 36, "title": "Gone Girl",                "genres": "Drama|Mystery|Thriller",   "tags": "marriage|twist|david fincher",         "overview": "A woman's disappearance reveals dark secrets.",        "popularity_score": 0.84},
    {"id": 37, "title": "The Prestige",             "genres": "Drama|Mystery|Sci-Fi",     "tags": "magic|rivalry|twist",                 "overview": "Two rival magicians compete dangerously.",             "popularity_score": 0.85},
    {"id": 38, "title": "Oldboy",                   "genres": "Action|Drama|Mystery",     "tags": "revenge|korean|twist",                "overview": "A man imprisoned for 15 years seeks his captor.",      "popularity_score": 0.84},
    {"id": 39, "title": "City of God",              "genres": "Crime|Drama",              "tags": "brazil|favela|gangs",                  "overview": "Two kids in a Brazilian slum take different paths.",    "popularity_score": 0.86},
    {"id": 40, "title": "A Beautiful Mind",         "genres": "Biography|Drama",          "tags": "math|schizophrenia|nobel",             "overview": "The story of mathematician John Nash.",                "popularity_score": 0.80},
    {"id": 41, "title": "Black Swan",               "genres": "Drama|Thriller",           "tags": "ballet|obsession|natalie portman",     "overview": "A ballet dancer descends into obsession.",             "popularity_score": 0.83},
    {"id": 42, "title": "The Truman Show",          "genres": "Comedy|Drama|Sci-Fi",      "tags": "reality tv|identity|jim carrey",       "overview": "A man discovers his life is a TV show.",               "popularity_score": 0.85},
    {"id": 43, "title": "Pan's Labyrinth",          "genres": "Drama|Fantasy|War",        "tags": "guillermo del toro|fairy tale|spain",  "overview": "A girl escapes post-war Spain through fantasy.",       "popularity_score": 0.86},
    {"id": 44, "title": "District 9",              "genres": "Action|Sci-Fi|Thriller",   "tags": "aliens|apartheid|south africa",        "overview": "Aliens are forced to live in segregated camps.",        "popularity_score": 0.80},
    {"id": 45, "title": "Moon",                     "genres": "Drama|Mystery|Sci-Fi",     "tags": "isolation|clone|lunar",               "overview": "An astronaut nearing the end of his contract discovers a secret.",  "popularity_score": 0.79},
    {"id": 46, "title": "Ex Machina",               "genres": "Drama|Sci-Fi|Thriller",    "tags": "ai|turing test|robot",                "overview": "A programmer evaluates a humanoid AI.",                "popularity_score": 0.83},
    {"id": 47, "title": "Annihilation",             "genres": "Adventure|Drama|Sci-Fi",   "tags": "alien|biology|mystery zone",          "overview": "A biologist enters a mysterious environmental disaster.","popularity_score": 0.78},
    {"id": 48, "title": "Knives Out",               "genres": "Comedy|Crime|Drama",       "tags": "whodunit|detective|rian johnson",      "overview": "A detective investigates a mystery novelist's death.",  "popularity_score": 0.82},
    {"id": 49, "title": "Soul",                     "genres": "Animation|Comedy|Drama",   "tags": "pixar|jazz|afterlife",                "overview": "A jazz musician falls into the soul world before death.","popularity_score": 0.81},
    {"id": 50, "title": "Tenet",                    "genres": "Action|Sci-Fi|Thriller",   "tags": "time|inversion|christopher nolan",    "overview": "A secret agent manipulates time to prevent WWIII.",     "popularity_score": 0.79},
]

# Simulated interactions: user_id -> list of item_ids
SAMPLE_INTERACTIONS = {
    1:  [1, 2, 6, 16, 23, 34],   # Action/Sci-Fi fan
    2:  [3, 7, 12, 18, 29, 39],  # Crime/Drama fan
    3:  [14, 31, 49, 11, 21],    # Animation/Light fan
    4:  [5, 25, 33, 46, 47],     # Sci-Fi deep-cut fan
    5:  [4, 8, 10, 22, 36, 41],  # Thriller/Dark fan
    6:  [9, 15, 24, 35, 40],     # Drama/Historical
    7:  [19, 20, 27, 32, 48],    # Indie/Cerebral
    8:  [13, 17, 28, 43, 44],    # Adventure/Survival
    9:  [26, 37, 38, 42, 45],    # Twist/Mystery
    10: [30, 3, 7, 39, 9],       # Drama + Crime crossover
}


def seed_database() -> None:
    create_tables()
    db: Session = SessionLocal()

    try:
        if db.query(Item).count() > 0:
            logger.info("Database already seeded. Skipping.")
            return

        logger.info("Seeding %d items...", len(SAMPLE_MOVIES))
        for movie in SAMPLE_MOVIES:
            item = Item(**movie)
            db.add(item)

        logger.info("Seeding interactions...")
        from datetime import datetime, timezone
        for user_id, item_ids in SAMPLE_INTERACTIONS.items():
            for item_id in item_ids:
                interaction = Interaction(
                    user_id=user_id,
                    item_id=item_id,
                    event_type="click",
                    created_at=datetime.now(timezone.utc).isoformat(),
                )
                db.add(interaction)

        db.commit()
        logger.info("Seeding complete.")
    except Exception as e:
        db.rollback()
        logger.error("Seeding failed: %s", e)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    from app.core.logging import setup_logging
    setup_logging()
    seed_database()
