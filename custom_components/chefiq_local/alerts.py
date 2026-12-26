"""What the phones get: a card on the lock screen for every probe, and an alert when a product reaches the temperature that was set for it.
That one is a critical alert: it sounds even when the iPhone is silent or in a Focus. The hint a few minutes before is an ordinary
notification.

A card is there to be read in a glance: the product, its temperature in the corner, and the number of the probe as the icon. Below it is
the air around it and, if a target was set, how long it still takes. The target itself is not on it.
It is a Live Activity on an iPhone and a Live Update on Android: https://companion.home-assistant.io/docs/notifications/live-activities.
The title of a Live Activity cannot change, so another product on the same probe is another card. iOS holds back an app that sends too
much, so a new version goes out when the temperature or the time left changed, at most once a minute; the air alone is no reason.
"""

from .foods import FOODS
from .kitchen import minutes

PAPER, GROUND, LIT, DEEP = "#f5f5f1", "#101010", "#ff5961", "#b20710"   # the colors of the page
SLOWEST = 60
OUT = "CHEFIQ_OUT_"   # the key on an alert, followed by the probe


def tag(cook):
    return f"{cook['id']}-{cook['food']}"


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
        corner = "?" if core is None else kitchen.say(core)
        if probe.quiet(now):
            news, rest = f"Last heard {minutes(now - probe.heard)} ago" if probe.heard else "Not heard yet", None
        elif cook["out"]:
            more = kitchen.more((cook["peak"] or 0) - (cook["pulled"] or 0))
            news, rest = "Resting" + (f", +{more}° since it came out" if cook["pulled"] and more > 0 else ""), None
        else:
            left = kitchen.left(cook, now)
            news, rest = "Ready" if reached else left and f"{left} left", None if air is None else f"Air {kitchen.say(air)}"
        dark = int(probe.color[1:3], 16) < 90
        found[tag(cook)] = (corner, news, reached), {
            "title": probe.name if cook["food"] == "other" else FOODS[cook["food"]]["name"], "message": " · ".join(t for t in (news, rest) if t) or "Measuring", "data": {
                **look(corner, page, reached), "tag": tag(cook), "notification_icon": f"mdi:numeric-{probe.number}-circle", "notification_icon_color": PAPER if dark or reached else probe.color,
                "relevance_score": 1.0 if reached else round(0.9 - place / 10, 1)}}   # the highest one has the Dynamic Island
    return found


def worth_sending(before, news, now):
    """before: (moment, news) of the last one, or None. That it is ready, or no longer, does not wait."""
    return before is None or before[1][2] != news[2] or (now - before[0] >= SLOWEST and before[1] != news)


def alert(probe, kind, title, message, page):
    push = {"interruption-level": "active" if kind in ("soon", "rest") else "time-sensitive"}
    if kind == "reached":
        push = {"interruption-level": "critical", "sound": {"name": "default", "critical": 1, "volume": 1.0}}
    actions = [{"action": f"{OUT}{probe}", "title": "It is out"}] if kind == "reached" else []
    return {"title": title, "message": message, "data": {
        "tag": f"chefiq-{probe}-alert", "url": page, "clickAction": page, "group": "chefiq", "actions": actions, "ttl": 0, "priority": "high", "push": push,
        **({"channel": "alarm_stream"} if kind == "reached" else {})}}   # the same on Android
