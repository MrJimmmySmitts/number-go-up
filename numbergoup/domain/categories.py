"""Task categories, their labels and the words that suggest them."""

from __future__ import annotations

from enum import Enum


class Category(str, Enum):
    """The area of life a task belongs to, used for browsing the catalogue."""

    SELF_CARE = "self_care"
    FITNESS = "fitness"
    HOUSEWORK = "housework"
    COOKING = "cooking"
    GARDEN = "garden"
    PETS = "pets"
    WORK = "work"
    BUSINESS = "business"
    LEARNING = "learning"
    CODING = "coding"
    CREATIVE = "creative"
    SOCIAL = "social"
    MONEY = "money"
    ADMIN = "admin"
    MINDFULNESS = "mindfulness"
    HOBBIES = "hobbies"
    COMMUNITY = "community"
    ADVENTURE = "adventure"
    MAINTENANCE = "maintenance"
    OTHER = "other"

    @property
    def label(self) -> str:
        """Return the name shown to the user."""
        return _CATEGORY_LABELS[self]

    @property
    def words(self) -> str:
        """Return more words a search for it may use, such as ``fitness`` for Health."""
        return _CATEGORY_WORDS.get(self, "")

    @property
    def glyph(self) -> str:
        """Return a small picture for it (an emoji), for a task card's corner."""
        return _CATEGORY_GLYPHS[self]

    @classmethod
    def parse(cls, value: str) -> Category:
        """Read a stored category, treating anything unknown as ``OTHER``."""
        try:
            return cls(value)
        except ValueError:
            return cls.OTHER


_CATEGORY_LABELS = {
    Category.SELF_CARE: "Self-care",
    Category.FITNESS: "Health",
    Category.HOUSEWORK: "Housework",
    Category.COOKING: "Cooking",
    Category.GARDEN: "Garden",
    Category.PETS: "Pets",
    Category.WORK: "Work",
    Category.BUSINESS: "Freelance",
    Category.LEARNING: "Learning",
    Category.CODING: "Coding",
    Category.CREATIVE: "Creative",
    Category.SOCIAL: "Social",
    Category.MONEY: "Money",
    Category.ADMIN: "Admin",
    Category.MINDFULNESS: "Mindfulness",
    Category.HOBBIES: "Hobbies",
    Category.COMMUNITY: "Community",
    Category.ADVENTURE: "Adventure",
    Category.MAINTENANCE: "Maintenance",
    Category.OTHER: "Other",
}

_CATEGORY_WORDS = {
    Category.SELF_CARE: "self care",
    Category.FITNESS: "fitness exercise",
    Category.COOKING: "food",
    Category.GARDEN: "outdoors",
    Category.WORK: "career job",
    Category.BUSINESS: "business",
    Category.LEARNING: "study",
    Category.CODING: "tech programming",
    Category.SOCIAL: "family friends",
    Category.ADMIN: "errands",
    Category.HOBBIES: "play",
    Category.COMMUNITY: "giving volunteering",
    Category.ADVENTURE: "travel",
    Category.MAINTENANCE: "diy repairs",
}

_CATEGORY_GLYPHS = {
    Category.SELF_CARE: "\U0001f9fc",  # soap
    Category.FITNESS: "\U0001f3c3",  # runner
    Category.HOUSEWORK: "\U0001f9f9",  # broom
    Category.COOKING: "\U0001f373",  # frying pan
    Category.GARDEN: "\U0001f331",  # seedling
    Category.PETS: "\U0001f43e",  # paw prints
    Category.WORK: "\U0001f4bc",  # briefcase
    Category.BUSINESS: "\U0001f4c8",  # chart going up
    Category.LEARNING: "\U0001f393",  # mortarboard
    Category.CODING: "\U0001f4bb",  # laptop
    Category.CREATIVE: "\U0001f3a8",  # palette
    Category.SOCIAL: "\U0001f46a",  # family
    Category.MONEY: "\U0001f4b0",  # money bag
    Category.ADMIN: "\U0001f4cb",  # clipboard
    Category.MINDFULNESS: "\U0001f9d8",  # person in lotus position
    Category.HOBBIES: "\U0001f3b2",  # die
    Category.COMMUNITY: "\U0001f91d",  # handshake
    Category.ADVENTURE: "\U0001f9ed",  # compass
    Category.MAINTENANCE: "\U0001f527",  # wrench
    Category.OTHER: "\u2728",  # sparkles
}

CATEGORY_KEYWORDS = {
    Category.SELF_CARE: (
        "sleep bed shower bath skincare vitamin water haircut nap rest massage dentist"
    ),
    Category.FITNESS: (
        "run jog gym workout exercise push squat yoga swim ride cycl steps stretch plank lift"
    ),
    Category.HOUSEWORK: (
        "clean tidy dish laundry vacuum mop dust declutter wash sheets bins fridge"
    ),
    Category.COOKING: "cook bake meal recipe dinner lunch breakfast soup bread pasta kitchen",
    Category.GARDEN: "garden plant weed mow lawn compost seed prune mulch tree",
    Category.PETS: "dog dogs pet vet cat puppy walkies",
    Category.WORK: "work job career cv resume email meeting colleague interview deadline linkedin",
    Category.BUSINESS: "client invoice freelance gig proposal pitch business portfolio rate abn",
    Category.LEARNING: "learn study read course lesson language book exam tutorial",
    Category.CODING: "code coding program python java bug commit git deploy addon app api",
    Category.CREATIVE: "draw paint sketch write music song guitar design video art craft",
    Category.SOCIAL: "friend family call visit party date mum dad catch birthday",
    Category.MONEY: "budget save savings money spend bank debt invest super bill",
    Category.ADMIN: "admin errand form appointment renew post parcel paperwork passwords mail",
    Category.MINDFULNESS: "meditat breath gratitude mindful reflect journal calm",
    Category.HOBBIES: "bird birding game gaming puzzle lego hobby fishing photo",
    Category.COMMUNITY: "volunteer donate charity community neighbour fundraise",
    Category.ADVENTURE: "trip travel hike camp beach explore adventure museum surf",
    Category.MAINTENANCE: "fix repair car tyre tap paint drill shelf furniture build",
}
