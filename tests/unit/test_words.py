"""Every translation says everything, and leaves the same places open.

    python3 tests/unit/test_words.py
"""

import json
from pathlib import Path
import re
import unittest

FOLDER = Path(__file__).resolve().parents[2] / "custom_components/chefiq_local/translations"


def places(words, path=""):
    if isinstance(words, str):
        return {path: sorted(re.findall(r"{\w+}", words))}
    return {where: found for word, more in words.items() for where, found in places(more, f"{path}/{word}").items()}


class Words(unittest.TestCase):
    maxDiff = None

    def test_the_same_everywhere(self):
        english = places(json.loads((FOLDER / "en.json").read_text()))
        for file in FOLDER.glob("*.json"):
            with self.subTest(file.name):
                self.assertEqual(places(json.loads(file.read_text())), english)


if __name__ == "__main__":
    unittest.main()
