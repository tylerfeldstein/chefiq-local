"""What somebody can send along with a problem. No address, no name, no phone, no user and no note: only what helps to find the fault, and the
packets of the probes with zeros instead of their addresses. Of what a base station says that nobody understands, only which kinds there are."""

import time

from homeassistant.core import callback

KEPT = ("food", "stage", "began", "entered", "out", "pulled", "peak", "alert", "above", "cool", "bare", "rang", "rings", "spot", "middle", "outside", "told", "asked", "seen", "by_itself", "rest", "said", "plate", "rise", "usual", "low", "still")


async def async_get_config_entry_diagnostics(hass, entry):
    return dump(entry.runtime_data)


@callback
def dump(stove):
    now, kitchen, radio = time.time(), stove.kitchen, stove.radio
    probes = []
    for key, probe in kitchen.probes.items():
        voice, cook = radio.voices.get(probe.address), kitchen.cooks.get(key)
        probes.append({
            "number": probe.number, **probe.facts, "battery": probe.battery, "signal": probe.signal, "last_heard": round(probe.heard) or None, "quiet": probe.quiet(now), "docked": probe.docked,
            "receivers": len(voice.by) if voice else 0, "readings": len(probe.trail), "last_readings": probe.trail[-20:], "packets": voice.notes.dump() if voice else None,
            "cook": cook and {**{word: cook[word] for word in KEPT}, "phones": len(cook["phones"]), "marks": len(cook["marks"]),
                              "forecast": cook["forecast"] and {word: value for word, value in cook["forecast"].items() if word != "curve"}}})
    receivers = radio.receivers()
    return {"version": stove.version, "time": round(now), "unit": "C" if kitchen.celsius else "F", "phones": len(kitchen.phones), "past_cooks": len(kitchen.past),
            "receivers": [{"kind": r["kind"], "active": r["active"]} for r in receivers], "problem": radio.problem(),
            "stations": [{"signal": s["signal"], "age": s["age"], "pairing": s["pairing"], "ours": s["key"] is not None} for s in radio.say()["stations"]],
            "paired_stations": [{"use": one.use, "connected": one.connected, "since": round(stove.hass.loop.time() - one.since), "last_heard": one.heard and round(one.heard), "signal": one.signal,
                                 "probes": len(one.members), "reports": one.came, "understood": one.understood, "failures": one.failures, "last_failure": one.trouble,
                                 "not_understood": [{"tag": f"0x{tag:04x}", "type": kind, "length": length} for tag, kind, length in sorted(one.unknown)]} for one in stove.stations.values()],
            "forecast_seconds": stove.took and round(stove.took, 2), "issues": sorted({name.rsplit("_", 1)[0] if name.startswith(("phone_gone_", "unknown_packets_", "station_stuck_")) else name for name in stove.troubles}),
            "failing": sorted({what.split()[0] for what in stove.logged}), "probes": probes}
