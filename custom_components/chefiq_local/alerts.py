"""What the phones get: a card on the lock screen for every probe, and an alert when a product reaches the temperature that was set for it.
That one is a critical alert: it sounds even when the iPhone is silent or in a Focus. The hint a few minutes before is an ordinary
notification.

A card is there to be read in a glance: the product, its temperature in the corner, and the number of the probe as the icon. Below it is
the air around it and, if a target was set, how long it still takes. The target itself is not on it.
It is a Live Activity on an iPhone and a Live Update on Android: https://companion.home-assistant.io/docs/notifications/live-activities.
The title of a Live Activity cannot change, so another product on the same probe is another card. iOS holds back an app that sends too
much, so a new version goes out when the temperature or the time left changed, at most once a minute; the air alone is no reason.
"""

from .kitchen import minutes

PAPER, GROUND, LIT, DEEP = "#f5f5f1", "#101010", "#ff5961", "#b20710"   # the colors of the page
SLOWEST = 60
OUT, WRAPPED, SEEN = "CHEFIQ_OUT_", "CHEFIQ_WRAPPED_", "CHEFIQ_SEEN_"   # the keys on an alert, followed by the probe


LASTS = 7.5 * 3600   # seconds. An iPhone ends a card after eight hours and then shows its last number for a while, so before that another one takes its place


def tag(cook, now=None):
    more = int((now - cook["entered"]) // LASTS) if now else 0
    return f"{cook['id']}-{cook['food']}" + (f"-{more}" if more > 0 else "")


def look(corner, page, hot=False):
    """What every card has. corner is what stands in the corner of the card and in the Dynamic Island."""
    return {"live_update": True, "silent": True, "alert_once": True, "sticky": True, "url": page, "clickAction": page, "critical_text": corner,
            "color": LIT, "background_color": DEEP if hot else GROUND, "text_color": PAPER}


def cards(kitchen, phone, now, page):
    """The cards for one phone: tag -> (what makes it worth sending again, the message). page is where a tap on one leads."""
    found = {}
    for place, (key, probe) in enumerate(kitchen.probes.items()):
        cook = kitchen.cooks.get(key)
        if not cook or phone not in cook["phones"]:
            continue
        core, reached, air = kitchen.core(cook), cook["stage"] == "reached", probe.trail[-1][1] if probe.trail else None
        if cook["bare"]:   # the probe lies on the counter, and what it says is not the food
            core = cook["peak"]
        corner, air = "?" if core is None else kitchen.corner(cook, core), None if air is None else f"Air {kitchen.say(air)}"
        if probe.quiet(now):
            news, rest = f"Last heard {minutes(now - probe.heard)} ago" if probe.heard else "Not heard yet", None
        elif cook["bare"]:
            news, rest = "The highest it was. The probe is out", None
        elif cook["out"]:
            does = {"rising": "still rising", "top": "at its top", "cooling": f"highest {kitchen.say(cook['peak'] or 0)}"}[kitchen.rests(cook, now)]
            news, rest = f"Resting {minutes(now - cook['out'])}, {does}", None
        elif reached:
            waits = now - (cook["rang"] or now)
            news, rest = kitchen.asks(cook) + (f", since {minutes(waits)}" if waits >= 120 else ""), air
        elif going := kitchen.going(cook, now):
            news, rest = "Losing heat", air and f"{air}, was {kitchen.say(going['was'])}"
        elif kitchen.weak(cook, now):
            news, rest = "Not hot enough", air
        elif cook["still"]:
            news, rest = f"Standing still for {minutes(now - cook['still'])}", air
        else:
            left = kitchen.left(cook, now)
            news, rest = left and f"{left[0].upper()}{left[1:]}", air
        dark = int(probe.color[1:3], 16) < 90
        found[tag(cook, now)] = (corner, news, reached), {
            "title": kitchen.called(cook), "message": " · ".join(t for t in (news, rest) if t) or "Measuring", "data": {
                **look(corner, page, reached), "tag": tag(cook, now), "notification_icon": f"mdi:numeric-{probe.number}-circle", "notification_icon_color": PAPER if dark or reached else probe.color,
                "relevance_score": 1.0 if reached else round(0.9 - place / 10, 1)}}   # the highest one has the Dynamic Island
    return found


def worth_sending(before, news, now):
    """before: (moment, news) of the last one, or None. That it is ready, or no longer, does not wait."""
    return before is None or before[1][2] != news[2] or (now - before[0] >= SLOWEST and before[1] != news)


def alert(probe, kind, title, message, page, loud=False, wraps=False):
    """loud: it rings through silence, like the target does. wraps: that is no end, it only gets wrapped now."""
    push = {"interruption-level": "active" if kind in ("soon", "rest", "rested", "began", "back", "keep") else "time-sensitive"}
    if kind == "reached" or loud:
        push = {"interruption-level": "critical", "sound": {"name": "default", "critical": 1, "volume": 1.0}}
    actions = {"reached": [{"action": f"{WRAPPED}{probe}", "title": "Wrapped"}] if wraps else [{"action": f"{OUT}{probe}", "title": "It is out"}], "cold": [{"action": f"{SEEN}{probe}", "title": "I am on it"}] if loud else []}.get(kind, [])
    return {"title": title, "message": message, "data": {
        "tag": f"chefiq-{probe}-alert", "url": page, "clickAction": page, "group": "chefiq", "actions": actions, "ttl": 0, "priority": "high", "push": push,
        **({"channel": "alarm_stream"} if kind == "reached" or loud else {})}}   # the same on Android
