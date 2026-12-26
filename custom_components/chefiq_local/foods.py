"""What can be on a probe. Temperatures are in °F, in the middle of the food.

marks: temperatures that the slider for the alert names. They are a scale to orient by and never an alert of their own. Poultry is marked
at 165°, which the USDA names as safe.
span: what the slider covers. slow: a long cook on low heat, which stands still for hours at about 160° while the surface sweats.
look: how the page draws it.
"""

RED = [("Rare", 120), ("Medium rare", 128), ("Medium", 138), ("Medium well", 148), ("Well done", 158)]

FOODS = {
    "beef-roast": {"name": "Beef roast", "short": "Beef", "look": "roast", "marks": RED, "span": (105, 170)},
    "steak": {"name": "Steak", "short": "Steak", "look": "steak", "marks": RED, "span": (105, 170)},
    "brisket": {"name": "Brisket", "short": "Brisket", "look": "brisket", "marks": [("Wrap", 165), ("Slices", 195), ("Falls apart", 203)], "span": (150, 212), "slow": True},
    "ground": {"name": "Ground meat", "short": "Ground", "look": "ground", "marks": [("Medium", 140), ("Done", 160)], "span": (120, 175)},
    "turkey": {"name": "Turkey", "short": "Turkey", "look": "turkey", "marks": [("Breast", 165), ("Thigh", 175)], "span": (140, 195)},
    "chicken": {"name": "Chicken", "short": "Chicken", "look": "chicken", "marks": [("Breast", 165), ("Thigh", 175)], "span": (140, 195)},
    "pork-loin": {"name": "Pork loin", "short": "Pork", "look": "pork", "marks": [("Pink", 138), ("Medium", 145), ("Well done", 158)], "span": (125, 170)},
    "pulled-pork": {"name": "Pork shoulder", "short": "Shoulder", "look": "shoulder", "marks": [("Wrap", 165), ("Slices", 190), ("Falls apart", 203)], "span": (150, 212), "slow": True},
    "ham": {"name": "Ham", "short": "Ham", "look": "ham", "marks": [("Hot", 140), ("Fresh ham", 150)], "span": (110, 170)},
    "lamb": {"name": "Lamb", "short": "Lamb", "look": "lamb", "marks": RED, "span": (105, 170)},
    "salmon": {"name": "Salmon", "short": "Salmon", "look": "salmon", "marks": [("Soft", 115), ("Medium", 125), ("Firm", 140)], "span": (100, 155)},
    "fish": {"name": "White fish", "short": "Fish", "look": "fish", "marks": [("Tender", 130), ("Firm", 142)], "span": (110, 160)},
    "bread": {"name": "Bread", "short": "Bread", "look": "bread", "marks": [("Soft loaf", 190), ("Crusty loaf", 205)], "span": (170, 212)},
    "other": {"name": "Something else", "short": "Probe", "look": "other", "marks": [], "span": (80, 212)},
}


def menu():
    return [{"id": key, **food} for key, food in FOODS.items()]
