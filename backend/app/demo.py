from .model import Recipe

# Local examples. No external API or real household is used in demo mode.
EXAMPLES = [
    (
        "Pestopasta med tomater",
        20,
        "1473093295043-cdd812d0e601",
        "400 g farfalle|1 dl pesto|250 g körsbärstomater|50 g parmesan",
        "Koka pastan enligt förpackningen och spara lite kokvatten.|Halvera tomaterna. Vänd ihop pasta, pesto och tomater med en skvätt kokvatten. Toppa med parmesan.",
    ),
    (
        "Citronlax med sparris",
        30,
        "1467003909585-2f8a72700288",
        "600 g laxfilé|800 g potatis|250 g sparris|1 citron|2 msk olivolja",
        "Koka potatisen mjuk i saltat vatten.|Lägg lax och sparris i en form. Tillsätt olja, citron och salt. Baka i 200 °C tills fisken är genomstekt och servera med potatisen.",
    ),
    (
        "Krämig tomatsoppa",
        25,
        "1547592166-23ac45744acd",
        "800 g krossade tomater|1 gul lök|5 dl grönsaksbuljong|1 dl grädde|1 msk olivolja",
        "Hacka löken och fräs i olja.|Tillsätt tomater och buljong, sjud i 15 minuter. Mixa och rör ner grädden.",
    ),
    (
        "Kyckling tikka masala",
        35,
        "1603894584373-5ac82b2ae398",
        "600 g kycklingfilé|2 msk tikka masala-pasta|400 g krossade tomater|2 dl grädde|3 dl ris|1 msk olja",
        "Koka riset. Tärna kycklingen och bryn i olja.|Rör ner kryddpasta, tomater och grädde. Sjud tills kycklingen är helt genomstekt. Servera med riset.",
    ),
    (
        "Tacos med avokado",
        25,
        "1551504734-5ee1c4a1479b",
        "8 små tortillabröd|500 g nötfärs|2 msk tacokrydda|2 avokador|200 g majs|1 lime",
        "Stek färsen helt genomstekt med tacokrydda.|Tärna avokadon och pressa över lime. Värm bröden och fyll med färs, avokado och majs.",
    ),
    (
        "Pizza med mozzarella",
        40,
        "1565299624946-b28f40a0ae38",
        "2 pizzadegar|2 dl tomatsås|250 g mozzarella|1 rödlök|1 kruka basilika",
        "Värm ugnen till 250 °C. Kavla ut degen och fördela sås, ost och skivad lök ovanpå.|Grädda 10–15 minuter tills pizzorna fått fin färg och toppa med basilika.",
    ),
    (
        "Ramen med ägg",
        30,
        "1569718212165-3a8278d5f624",
        "300 g nudlar|4 ägg|1 l grönsaksbuljong|200 g svamp|2 msk soja|2 salladslökar",
        "Koka äggen och nudlarna separat. Skala och halvera äggen.|Koka skivad svamp i buljongen i 10 minuter. Smaka av med soja och servera med nudlar, ägg och salladslök.",
    ),
    (
        "Sallad med kikärtor",
        15,
        "1512621776951-a57141f2eefd",
        "500 g kokta kikärtor|2 avokador|250 g tomater|150 g sallad|1 citron|2 msk olivolja",
        "Skölj kikärtor och sallad, skär tomat och avokado i bitar.|Blanda allt och smaka av med citron, olja och salt.",
    ),
    (
        "Svamppasta med timjan",
        25,
        "1551183053-bf91a1d81141",
        "400 g tagliatelle|400 g champinjoner|2 dl grädde|1 tsk timjan|2 msk smör",
        "Koka pastan. Skiva och stek svampen i smör.|Tillsätt grädde och timjan, sjud i fem minuter och vänd ner pastan.",
    ),
    (
        "Rostad grönsaksbowl",
        35,
        "1547592180-85f173990554",
        "2 sötpotatisar|200 g broccoli|3 dl ris|250 g kokta bönor|2 msk rapsolja",
        "Rosta tärnad sötpotatis i olja och salt i 225 °C i 25 minuter, lägg till broccoli de sista 10 minuterna.|Koka riset, värm bönorna och fördela allt i skålar.",
    ),
]


def examples():
    return [
        Recipe(
            id=f"demo-{i}",
            name=name,
            minutes=minutes,
            servings=4,
            image=f"https://images.unsplash.com/photo-{photo}?w=800&q=80",
            ingredients=foods.split("|"),
            steps=steps.split("|"),
            favorite=i in (0, 4),
        )
        for i, (name, minutes, photo, foods, steps) in enumerate(EXAMPLES)
    ]
