"""Loads the parts of the integration that need no Home Assistant, as the package `chefiq_local`."""

import importlib
from pathlib import Path
import sys
import types

ROOT = Path(__file__).resolve().parents[2]
package = types.ModuleType("chefiq_local")
package.__path__ = [str(ROOT / "custom_components/chefiq_local")]
sys.modules["chefiq_local"] = package
sys.path.insert(0, str(ROOT / "tests/simulator/custom_components/chefiq_simulator"))
sys.dont_write_bytecode = True
foods, forecast, kitchen, alerts = (importlib.import_module(f"chefiq_local.{name}") for name in ("foods", "forecast", "kitchen", "alerts"))
import oven, packets   # noqa: E402, F401
