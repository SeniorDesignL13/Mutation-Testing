"""What kind of thing a name is, for the entity swap operator.

The small spaCy model finds names well but often labels them wrongly: it calls "Bake" and
"Fahrenheit" people, and "Delete" a company. So its label isn't trusted here. spaCy only proposes
a span, and ``EntityTyper`` says what kind it is when there is evidence for one:

* a place or an organisation is on one of the lists below, or is written in a form only that kind
  has ("Hayward, California", "University of Oregon"),
* a person has a known first name and a surname, or shares a name with someone who does.

Anything else has no kind and is never swapped. That leaves out real names the lists don't have,
which costs mutants; swapping a word that isn't a name costs the study its ground truth.

Two names of the same kind can stand in for each other in a sentence, so the lists are also where
replacements come from when the context has none.
"""

import re
from dataclasses import dataclass


def _words(text: str) -> list[str]:
    return text.split()


COUNTRY = "country"
STATE = "us_state"
CITY = "city"
MALE = "male_name"
FEMALE = "female_name"
SURNAME = "surname"

# Countries written without "the". Left out because they are also other words or names: Turkey,
# Jordan, Chad, Georgia (listed as a state).
COUNTRIES = _words(
    "Argentina Australia Austria Belgium Brazil Canada Chile China Colombia Cuba Denmark Egypt "
    "Ethiopia Finland France Germany Greece Hungary Iceland India Indonesia Iran Iraq Ireland "
    "Israel Italy Japan Kenya Malaysia Mexico Morocco Nigeria Norway Pakistan Peru Poland "
    "Portugal Romania Russia Singapore Spain Sweden Switzerland Thailand Ukraine Venezuela "
    "Vietnam"
)
COUNTRIES += ["New Zealand", "Saudi Arabia", "South Africa", "South Korea"]
# Countries written with "the", which is replaced along with the name: "in the US" -> "in Spain".
ARTICLE_COUNTRIES = (
    "United States",
    "United States of America",
    "United Kingdom",
    "Netherlands",
    "Philippines",
    "USA",
    "U.S.A.",
    "U.S.",
    "US",
    "UK",
    "U.K.",
)
# New York and Washington are left out: each is also a city.
STATES = _words(
    "Alabama Alaska Arizona Arkansas California Colorado Connecticut Delaware Florida Georgia "
    "Hawaii Idaho Illinois Indiana Iowa Kansas Kentucky Louisiana Maine Maryland Massachusetts "
    "Michigan Minnesota Mississippi Missouri Montana Nebraska Nevada Ohio Oklahoma Oregon "
    "Pennsylvania Tennessee Texas Utah Vermont Virginia Wisconsin Wyoming"
)
STATES += [
    "New Hampshire",
    "New Jersey",
    "New Mexico",
    "North Carolina",
    "North Dakota",
    "Rhode Island",
    "South Carolina",
    "South Dakota",
    "West Virginia",
]
# Cities by state or country, so "Austin, Texas" can become "Dallas, Texas" and stay plausible.
CITIES = {
    "Alabama": ["Birmingham", "Montgomery", "Huntsville"],
    "Alaska": ["Anchorage", "Fairbanks", "Juneau"],
    "Arizona": ["Tucson", "Mesa", "Scottsdale", "Phoenix"],
    "California": ["Los Angeles", "San Francisco", "San Diego", "Sacramento", "Oakland", "Fresno"],
    "Colorado": ["Denver", "Boulder", "Colorado Springs"],
    "Connecticut": ["Hartford", "New Haven", "Stamford"],
    "Florida": ["Miami", "Orlando", "Tampa", "Jacksonville", "Tallahassee"],
    "Georgia": ["Atlanta", "Savannah", "Macon"],
    "Hawaii": ["Honolulu", "Hilo", "Kailua"],
    "Idaho": ["Boise", "Nampa", "Pocatello"],
    "Illinois": ["Chicago", "Peoria", "Rockford"],
    "Indiana": ["Indianapolis", "Fort Wayne", "Evansville"],
    "Iowa": ["Des Moines", "Cedar Rapids", "Davenport"],
    "Kansas": ["Wichita", "Topeka", "Overland Park"],
    "Kentucky": ["Louisville", "Lexington", "Bowling Green"],
    "Louisiana": ["New Orleans", "Baton Rouge", "Shreveport"],
    "Maryland": ["Baltimore", "Annapolis", "Rockville"],
    "Massachusetts": ["Boston", "Worcester", "Springfield"],
    "Michigan": ["Detroit", "Grand Rapids", "Ann Arbor", "Lansing"],
    "Minnesota": ["Minneapolis", "Duluth", "Rochester"],
    "Mississippi": ["Jackson", "Gulfport", "Biloxi"],
    "Missouri": ["St. Louis", "Kansas City", "Springfield"],
    "Montana": ["Billings", "Missoula", "Bozeman"],
    "Nebraska": ["Omaha", "Lincoln", "Grand Island"],
    "Nevada": ["Las Vegas", "Reno", "Henderson"],
    "New Jersey": ["Newark", "Trenton", "Jersey City"],
    "New Mexico": ["Albuquerque", "Santa Fe", "Las Cruces"],
    "New York": ["Buffalo", "Albany", "Syracuse", "Rochester"],
    "North Carolina": ["Raleigh", "Charlotte", "Durham"],
    "Ohio": ["Cleveland", "Cincinnati", "Columbus", "Toledo"],
    "Oklahoma": ["Oklahoma City", "Tulsa", "Norman"],
    "Oregon": ["Portland", "Salem", "Eugene"],
    "Pennsylvania": ["Philadelphia", "Pittsburgh", "Harrisburg"],
    "South Carolina": ["Charleston", "Columbia", "Greenville"],
    "Tennessee": ["Nashville", "Memphis", "Knoxville"],
    "Texas": ["Dallas", "Houston", "Austin", "San Antonio", "El Paso"],
    "Utah": ["Salt Lake City", "Provo", "Ogden"],
    "Virginia": ["Richmond", "Norfolk", "Roanoke"],
    "Washington": ["Seattle", "Spokane", "Tacoma"],
    "Wisconsin": ["Milwaukee", "Madison", "Green Bay"],
    "Australia": ["Sydney", "Melbourne", "Brisbane", "Perth"],
    "Austria": ["Vienna", "Salzburg", "Graz"],
    "Brazil": ["Rio de Janeiro", "Brasilia", "Salvador"],
    "Canada": ["Toronto", "Montreal", "Vancouver", "Calgary", "Ottawa"],
    "China": ["Beijing", "Shanghai", "Guangzhou", "Shenzhen"],
    "Egypt": ["Cairo", "Alexandria", "Luxor"],
    "England": ["London", "Manchester", "Liverpool", "Birmingham"],
    "France": ["Paris", "Lyon", "Marseille", "Bordeaux"],
    "Germany": ["Berlin", "Munich", "Hamburg", "Frankfurt"],
    "Greece": ["Athens", "Thessaloniki", "Patras"],
    "India": ["Mumbai", "Delhi", "Bangalore", "Chennai"],
    "Ireland": ["Dublin", "Cork", "Galway"],
    "Italy": ["Rome", "Milan", "Naples", "Venice"],
    "Japan": ["Tokyo", "Osaka", "Kyoto"],
    "Mexico": ["Mexico City", "Guadalajara", "Monterrey"],
    "Norway": ["Oslo", "Bergen", "Trondheim"],
    "Poland": ["Warsaw", "Krakow", "Gdansk"],
    "Romania": ["Bucharest", "Cluj-Napoca", "Timisoara"],
    "Russia": ["Moscow", "Saint Petersburg", "Kazan"],
    "Scotland": ["Edinburgh", "Glasgow", "Aberdeen"],
    "Spain": ["Madrid", "Barcelona", "Seville", "Valencia"],
    "Sweden": ["Stockholm", "Gothenburg", "Malmo"],
}
# Cities whose names usually mean something else on their own. Fine after "in", before a state.
AMBIGUOUS_CITIES = {
    "Cork",
    "Henderson",
    "Jackson",
    "Lincoln",
    "Madison",
    "Mesa",
    "Montgomery",
    "Norman",
    "Phoenix",
    "Salem",
    "Salvador",
    "Savannah",
    "Charlotte",
    "Columbia",
    "Columbus",
    "Houston",
    "Austin",
}
LONE_CITIES = sorted(
    {c for cities in CITIES.values() for c in cities} - AMBIGUOUS_CITIES
    | {"New York City", "Istanbul", "Jerusalem", "Amsterdam", "Brussels", "Lisbon", "Budapest"}
)
# The best-known city of each region, for replacing a city that stands on its own.
MAJOR_CITIES = sorted({cities[0] for cities in CITIES.values()} - AMBIGUOUS_CITIES)
AMERICAN_CITIES = {"New York City"} | {
    c for region in (*STATES, "New York", "Washington") for c in CITIES.get(region, [])
}

# Organisations that do the same kind of work, so one can stand in for another.
ORGANISATIONS = {
    "technology": ["Microsoft", "Google", "Apple", "Amazon", "IBM", "Oracle", "Intel"],
    "social_network": ["Facebook", "Twitter", "Instagram", "LinkedIn", "Pinterest"],
    "electronics": ["Samsung", "Sony", "Panasonic", "Toshiba", "Dell", "Lenovo", "Acer", "LG"],
    "networking": ["Netgear", "Linksys", "Belkin", "D-Link", "TP-Link"],
    "telecom": ["Verizon", "AT&T", "Sprint", "T-Mobile", "Comcast"],
    "retail": ["Walmart", "Costco", "Kroger", "Walgreens", "Safeway", "Best Buy"],
    "home_improvement": ["Home Depot", "Lowe's", "Menards"],
    "cars": ["Ford", "Toyota", "Honda", "Chevrolet", "Nissan", "Hyundai", "Volkswagen", "BMW"],
    "airline": ["Delta Air Lines", "United Airlines", "American Airlines", "Southwest Airlines"],
    "bank": ["Wells Fargo", "Bank of America", "Citibank", "Capital One"],
    "restaurant": ["McDonald's", "Burger King", "Wendy's", "Starbucks", "Taco Bell"],
    "marketplace": ["eBay", "Etsy", "Craigslist"],
    "delivery": ["UPS", "FedEx", "DHL", "USPS"],
    "credit_bureau": ["Equifax", "Experian", "TransUnion"],
    "agency": ["FBI", "CIA", "IRS", "FDA", "EPA", "CDC", "FCC", "FTC", "USDA", "OSHA"],
    "agency_name": [
        "Federal Bureau of Investigation",
        "Central Intelligence Agency",
        "Internal Revenue Service",
        "Food and Drug Administration",
        "Environmental Protection Agency",
        "Department of Agriculture",
        "Department of Labor",
        "Bureau of Labor Statistics",
        "Social Security Administration",
        "Centers for Disease Control and Prevention",
    ],
    "health_body": [
        "Mayo Clinic",
        "Cleveland Clinic",
        "American Heart Association",
        "American Cancer Society",
        "American Diabetes Association",
        "American Medical Association",
        "World Health Organization",
    ],
}
UNIVERSITY = "university"
UNIVERSITIES = [
    "University of Michigan",
    "University of Oregon",
    "University of Florida",
    "Stanford University",
    "Harvard University",
    "Yale University",
    "Cornell University",
]
UNIVERSITY_RE = re.compile(
    r"University of [A-Z][a-z]+(?: [A-Z][a-z]+)?|(?:[A-Z][a-z]+ )+University"
)

# First names that are rarely anything else. "Mark", "Will", "Bill", "Grace" and the like are left
# out: they are also ordinary words.
MALE_NAMES = set(
    _words(
        "Aaron Abraham Adam Alan Albert Alexander Alfred Andrew Anthony Arthur Benjamin Bernard "
        "Brian Carl Charles Christopher Daniel David Dennis Donald Douglas Edgar Edward Eric "
        "Ernest Eugene Francis Franklin Frederick Galileo Gary Geoffrey George Gerald Gregory "
        "Harold Harry Henry Herbert Howard Isaac Jacob James Jason Jeffrey Jeremy Jerry John "
        "Johannes Jonathan Joseph Joshua Keith Kenneth Kevin Larry Lawrence Leonardo Leonard "
        "Louis Martin Matthew Michael Nathan Nicholas Nikola Oliver Oscar Patrick Paul Peter "
        "Philip Ralph Raymond Richard Robert Roger Ronald Samuel Scott Sigmund Stephen Steven "
        "Theodore Thomas Timothy Vincent Walter William Winston Bob Jim Joe Mike Steve Tom Ben"
    )
)
FEMALE_NAMES = set(
    _words(
        "Agatha Alice Amanda Amy Andrea Angela Anna Anne Barbara Betty Beverly Carol Caroline "
        "Catherine Christina Cynthia Deborah Diana Donna Dorothy Edith Eleanor Elizabeth Emily "
        "Emma Florence Frances Gloria Harriet Helen Jacqueline Jane Janet Jennifer Jessica Joan "
        "Judith Julia Julie Karen Katherine Kathleen Kimberly Laura Linda Lisa Louise Margaret "
        "Maria Marie Martha Mary Michelle Nancy Nicole Pamela Patricia Priya Rachel Rebecca Rosa "
        "Ruth Sandra Sarah Sharon Shirley Sophia Stephanie Susan Teresa Theresa Valerie Victoria"
    )
)
PERSON_POOL = {
    MALE: ["Daniel Carter", "James Whitfield", "Thomas Becker", "Samuel Ortiz", "Peter Lindgren"],
    FEMALE: ["Maria Lopez", "Priya Nair", "Helen Marsh", "Laura Jensen", "Ruth Calloway"],
    SURNAME: ["Carter", "Whitfield", "Becker", "Ortiz", "Lindgren"],
}
# Last words that make "First Word" a place, a thing or a day named after somebody.
NOT_SURNAMES = set(
    _words(
        "Airport Avenue Award Bay Beach Boulevard Bridge Building Castle Cathedral Center Centre "
        "Church City Clinic College Company County Court Creek Day Disease Elementary Falls "
        "Field Foundation Fort Garden Gardens Hall Harbor Hill Hills Hospital Hotel House "
        "Institute Island Islands Lake Law Library Memorial Method Mountain Museum Park Place "
        "Point Prize Railroad River Road School Society Springs Square State Station Street "
        "Syndrome Theater Theatre Tower Trail Tunnel University Valley Version Village"
    )
)
TITLES = {"Dr.", "Mr.", "Mrs.", "Ms.", "President", "King", "Queen", "Sir", "Professor", "Captain"}
NAME_WORD_RE = re.compile(r"(?:[A-Z]\.)+|[A-Z][a-z]*(?:['\u2019-]?[A-Z]?[a-z]+)+")

# The label recorded for each kind, the same ones spaCy uses.
GPE_KINDS = {COUNTRY, STATE, CITY}
PERSON_KINDS = {MALE, FEMALE, SURNAME}

_LISTED = {
    **dict.fromkeys(COUNTRIES, COUNTRY),
    **dict.fromkeys(ARTICLE_COUNTRIES, COUNTRY),
    **dict.fromkeys(STATES, STATE),
    **dict.fromkeys(LONE_CITIES, CITY),
    **{name: kind for kind, names in ORGANISATIONS.items() for name in names},
}


JOINERS = {"-", "/", "&", "\u2013"}  # the last is an en dash
LISTED_RE = re.compile(
    r"(?<![\w-])(?:"
    + "|".join(re.escape(n) for n in sorted(_LISTED, key=len, reverse=True))
    + r")(?![\w-])"
)


def listed_spans(doc) -> list:
    """Spans of listed names spaCy read as proper nouns, including those it didn't label."""
    spans = (doc.char_span(m.start(), m.end()) for m in LISTED_RE.finditer(doc.text))
    return [span for span in spans if span is not None and span.root.pos_ == "PROPN"]


@dataclass(frozen=True)
class Typed:
    """A span with a known kind. ``start`` and ``end`` are characters in its document.

    ``region`` is the state or country written after a city ("Austin, Texas").
    """

    text: str
    start: int
    end: int
    kind: str
    region: str | None = None

    @property
    def label(self) -> str:
        if self.kind in GPE_KINDS:
            return "GPE"
        return "PERSON" if self.kind in PERSON_KINDS else "ORG"


def full_name_gender(name: str) -> str | None:
    """``MALE`` or ``FEMALE`` for a first name and surname ("Albert Einstein"), else None."""
    words = name.split()
    if not 2 <= len(words) <= 3 or not all(NAME_WORD_RE.fullmatch(w) for w in words):
        return None
    if words[-1] in NOT_SURNAMES or words[-1].endswith("."):
        return None
    if words[0] in MALE_NAMES:
        return MALE
    return FEMALE if words[0] in FEMALE_NAMES else None


def pool(typed: Typed) -> list[str]:
    """Listed names of ``typed``'s kind that fit where it stands."""
    if typed.region is not None:
        return list(CITIES.get(typed.region, []))
    if typed.kind == COUNTRY:
        return list(COUNTRIES)
    if typed.kind == STATE:
        return list(STATES)
    if typed.kind == CITY:
        american = typed.text in AMERICAN_CITIES  # Las Vegas -> Denver, not Las Vegas -> Oslo
        return [c for c in MAJOR_CITIES if (c in AMERICAN_CITIES) == american]
    if typed.kind == UNIVERSITY:
        return list(UNIVERSITIES)
    return list(ORGANISATIONS.get(typed.kind) or PERSON_POOL[typed.kind])


class EntityTyper:
    """Says what kind each name in a document is. ``surnames`` are those of people known by
    their full name elsewhere, so "Einstein" alone is a person when the context names him."""

    def __init__(self, surnames: set[str] | None = None) -> None:
        self.surnames = surnames or set()

    def type(self, ent) -> Typed | None:
        """``ent``'s kind, or None when there's no evidence for one or it can't be swapped alone."""
        doc = ent.doc
        first, last = ent.start, ent.end
        while first < last and doc[first].lower_ == "the":
            first += 1
        while last > first and doc[last - 1].text in {"'s", "\u2019s", "'", "\u2019"}:
            last -= 1
        if first == last or self._part_of_a_longer_name(doc, first, last):
            return None
        span = doc[first:last]
        text = span.text

        region = self._region_after(doc, last)
        if region is not None and _LISTED.get(text, CITY) == CITY:
            # A city is whatever stands before ", Texas". It needs a list to be swapped from.
            known = region in CITIES and NAME_WORD_RE.match(text)
            return self._typed(span, CITY, region) if known else None
        if self._follows_a_city(doc, first, text):
            return None  # "Austin, Ohio" contradicts itself, not the source
        if span.root.dep_ in {"compound", "nmod", "amod"} and not span.root.head.is_punct:
            head = span.root.head
            # It describes the next noun: "Boston cream pie", "Ford dealer". A state or country
            # can be swapped there ("Texas law"), unless "the" belongs to the noun ("the US law").
            fits = text in {*COUNTRIES, *STATES}
            if head.i >= last and head.text[:1].islower() and not fits:
                return None

        kind = _LISTED.get(text)
        if kind is None and UNIVERSITY_RE.fullmatch(text):
            kind = UNIVERSITY
        if kind is None:
            kind = full_name_gender(text)
        if kind is None and text in self.surnames:
            kind = SURNAME
        if kind is None:
            return None
        if text in ARTICLE_COUNTRIES and first > 0 and doc[first - 1].lower_ == "the":
            span = doc[first - 1 : last]  # "in the US" -> "in Spain": the article goes too
        return self._typed(span, kind)

    @staticmethod
    def _typed(span, kind: str, region: str | None = None) -> Typed:
        return Typed(span.text, span.start_char, span.end_char, kind, region)

    @staticmethod
    def _part_of_a_longer_name(doc, first: int, last: int) -> bool:
        """Whether a capitalised word or a number is joined to the span: "Paris Hilton"."""
        if last < len(doc):
            after = doc[last]
            if after.text[:1].isupper() or after.like_num or after.text in JOINERS:
                return not after.is_sent_start
        if first > 0:
            before = doc[first - 1]
            if before.text in JOINERS:
                return True
            # "In Paris" at the start of a sentence isn't a name; "Hotel Paris" is.
            if before.text in TITLES:
                return False
            if before.text[:1].isupper() and not doc[first].is_sent_start:
                return before.pos_ == "PROPN" or not before.is_sent_start
            if before.lower_ == "of" and first > 1 and doc[first - 2].text[:1].isupper():
                return not doc[first - 2].is_sent_start  # "Bank of America", "Gulf of Mexico"
        return False

    @staticmethod
    def _region_after(doc, last: int) -> str | None:
        """The state or country right after a comma: "Austin, Texas"."""
        if last + 1 >= len(doc) or doc[last].text != ",":
            return None
        for length in (2, 1):
            name = doc[last + 1 : last + 1 + length].text
            if name in _LISTED_REGIONS:
                return name
        return None

    @staticmethod
    def _follows_a_city(doc, first: int, text: str) -> bool:
        """Whether a state or country names where the place before it is."""
        if text not in _LISTED_REGIONS or first < 2 or doc[first - 1].text != ",":
            return False
        before = doc[first - 2]
        return before.text[:1].isupper() and before.text not in _LISTED_REGIONS


_LISTED_REGIONS = {*COUNTRIES, *STATES, *CITIES}
