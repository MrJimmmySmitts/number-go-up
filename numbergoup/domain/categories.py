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

    @classmethod
    def parse(cls, value: str) -> Category:
        """Read a stored category, treating anything unknown as ``OTHER``."""
        try:
            return cls(value)
        except ValueError:
            return cls.OTHER


_CATEGORY_LABELS = {
    Category.SELF_CARE: "Self-care",
    Category.FITNESS: "Health & fitness",
    Category.HOUSEWORK: "Housework",
    Category.COOKING: "Cooking & food",
    Category.GARDEN: "Garden & outdoors",
    Category.PETS: "Pets",
    Category.WORK: "Work & career",
    Category.BUSINESS: "Freelance & business",
    Category.LEARNING: "Learning & study",
    Category.CODING: "Coding & tech",
    Category.CREATIVE: "Creative",
    Category.SOCIAL: "Social & family",
    Category.MONEY: "Money",
    Category.ADMIN: "Admin & errands",
    Category.MINDFULNESS: "Mindfulness",
    Category.HOBBIES: "Hobbies & play",
    Category.COMMUNITY: "Community & giving",
    Category.ADVENTURE: "Adventure & travel",
    Category.MAINTENANCE: "Maintenance & DIY",
    Category.OTHER: "Other",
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
