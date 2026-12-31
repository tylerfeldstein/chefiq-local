"""What can be on a probe. Temperatures are in °F, in the middle of the food.

marks: temperatures that the slider for the target names. They are a scale to orient by and never an alert of their own.
rise: how far the middle usually goes on rising while it rests, for as long as nobody knows it better. A food that has one is chosen as it will be
after resting, and its marks mean that. The others are chosen as they come out, because they have to have been that hot, or stay that hot.
least: what the USDA names for this food, by which it has to be that hot before it comes out. The page says so below it.
usual: which mark is suggested, counted from 0.
span: what the slider covers. slow: a long cook on low heat, which stands still for hours at about 160° while the surface sweats.
look: how the page draws it.
thick: how thick it usually is in cm, and the spread of its logarithm. The forecast begins with it. cut: a flat piece, for which the page asks how
thick it is. pan False: nobody fries it, so the forecast does not look for a pan.
"""

RED = [("Rare", 125), ("Medium rare", 132), ("Medium", 140), ("Medium well", 150), ("Well done", 160)]   # after resting

FOODS = {
    "beef-roast": {"name": "Beef roast", "short": "Beef", "look": "roast", "marks": RED, "span": (105, 170), "usual": 1, "rise": 10, "thick": (11, 0.35), "pan": False},
    "steak": {"name": "Steak", "short": "Steak", "look": "steak", "marks": RED, "span": (105, 170), "usual": 1, "rise": 5, "thick": (3.2, 0.4), "cut": True},
    "brisket": {"name": "Brisket", "short": "Brisket", "look": "brisket", "marks": [("Wrap", 165), ("Slices", 195), ("Falls apart", 203)], "span": (150, 212), "usual": 2, "slow": True, "thick": (9, 0.35), "pan": False},
    "ground": {"name": "Ground meat", "short": "Ground", "look": "ground", "marks": [("Medium", 140), ("Done", 160)], "span": (120, 175), "usual": 1, "least": 160, "thick": (6, 0.6)},
    "turkey": {"name": "Turkey", "short": "Turkey", "look": "turkey", "marks": [("Breast", 165), ("Thigh", 175)], "span": (140, 195), "usual": 0, "least": 165, "thick": (14, 0.3), "pan": False},
    "chicken": {"name": "Chicken", "short": "Chicken", "look": "chicken", "marks": [("Breast", 165), ("Thigh", 175)], "span": (140, 195), "usual": 0, "least": 165, "thick": (7, 0.4)},
    "pork-loin": {"name": "Pork loin", "short": "Pork", "look": "pork", "marks": [("Pink", 140), ("Medium", 148), ("Well done", 160)], "span": (125, 170), "usual": 1, "rise": 8, "least": 145, "thick": (8, 0.45)},
    "pulled-pork": {"name": "Pork shoulder", "short": "Shoulder", "look": "shoulder", "marks": [("Wrap", 165), ("Slices", 190), ("Falls apart", 203)], "span": (150, 212), "usual": 2, "slow": True, "thick": (11, 0.35), "pan": False},
    "ham": {"name": "Ham", "short": "Ham", "look": "ham", "marks": [("Hot", 140), ("Fresh ham", 150)], "span": (110, 170), "usual": 1, "thick": (13, 0.35), "pan": False},
    "lamb": {"name": "Lamb", "short": "Lamb", "look": "lamb", "marks": RED, "span": (105, 170), "usual": 1, "rise": 8, "thick": (8, 0.5)},
    "salmon": {"name": "Salmon", "short": "Salmon", "look": "salmon", "marks": [("Soft", 115), ("Medium", 125), ("Firm", 140)], "span": (100, 155), "usual": 1, "rise": 5, "thick": (2.8, 0.35), "cut": True},
    "fish": {"name": "White fish", "short": "Fish", "look": "fish", "marks": [("Tender", 130), ("Firm", 142)], "span": (110, 160), "usual": 0, "rise": 4, "thick": (2.6, 0.4), "cut": True},
    "bread": {"name": "Bread", "short": "Bread", "look": "bread", "marks": [("Soft loaf", 190), ("Crusty loaf", 205)], "span": (170, 212), "usual": 1, "thick": (10, 0.35), "pan": False},
    "other": {"name": "Quick cook", "short": "Probe", "look": "other", "marks": [], "span": (80, 212), "usual": 0},
}


# How it is cooked: the lowest and the highest temperature in °F that somebody can say of the air there, and the one that the page suggests. In a pan the
# air says nothing, and of what is not in the list nobody knows
METHODS = {"oven": (150, 550, 350), "air-fryer": (150, 450, 400), "smoker": (150, 400, 250), "grill": (200, 700, 400), "pan": None, "else": None}


def menu():
    return [{"id": key, **food} for key, food in FOODS.items()]
