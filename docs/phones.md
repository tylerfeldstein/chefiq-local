# Phones and alarms

Phones with the Home Assistant app can ring when food is ready and show how it's doing on the lock screen. This guide chooses
them and tests both, so that you don't find out during a roast that something was switched off.

It works with the app on iPhone and on Android. What each of them can show is in the [documentation of the
app](https://companion.home-assistant.io/docs/notifications/notifications-basic/).

## Before you start

Install the Home Assistant app on the phone, sign in with it, and allow notifications when it asks. The phone then shows up in
Cook by itself. Away from home, notifications arrive as well, because they take the push service of the app.

## Choose phones

1. On the page **Cook**, open **Phones** at the very bottom. An administrator has to do this.
2. Switch on every phone that may be told:

   <img src="images/phones/choose.webp" width="320" alt="Phones. Alex's iPhone and a Pixel are switched on, each with the buttons Test the alarm and Test the lock screen.">

For each cook you can then still say which of them ring, in the sheet with the [target](cooking.md#follow-a-roast). The phone of
whoever sets the target is marked already.

## Test the alarm

1. Switch the phone to silent and lock it, because that's what it has to get through.
2. Select **Test the alarm**. The phone should ring loudly.
3. The page asks **Did it ring?** If you answer **No**, it tells you what to look at on this phone:

   <img src="images/phones/did-it-ring.webp" width="320" alt="Below the iPhone stands Did it ring, with the buttons Yes and No.">

Home Assistant only learns that the message went out, and not whether anybody heard it. That's why the page has to ask.

### On an iPhone

<img src="images/phones/allow-iphone.webp" width="320" alt="Then look at this on the phone: open the Settings, Home Assistant, Notifications. Switch on Allow Notifications. Switch on Critical Alerts. Then test the alarm again.">

**Critical Alerts** is the switch that matters. With it, the alarm rings when the phone is silent and in every Focus. It's under
**Settings > Apps > Home Assistant > Notifications**. If it isn't there, open the app, go to its own **Settings > Companion app
> Notifications**, and allow critical alerts there first.

### On Android

<img src="images/phones/allow-android.webp" width="320" alt="Then look at this on the phone: allow notifications for Home Assistant. Turn up the volume for alarms. Allow alarms in Do Not Disturb. Switch off battery optimization for the app, then test again.">

The alarm uses the volume of the alarm clock and not the one for ringing, so turn that one up.

## Test the lock screen on the lock screen

While food cooks, each chosen phone shows a card with the food, its temperature, the time that's left and the air around it. If the
fire dies or a brisket stands still, it says so instead of the time, and later it says how long the food has rested. It looks
about like this:

<img src="images/lock-screen.svg" width="420" alt="A drawing of the card on a lock screen. The number 1 is the icon, the title is Beef roast, below it stands 25 min left and Air 208 degrees, and 105 degrees is large in the corner. Below that is the same card in red at 126 degrees, where it says Take it out.">

This is a drawing. Your phone decides about the exact look.

1. Select **Test the lock screen** and look at the lock screen. The test says **Nothing is cooking** and goes away by itself after two
   minutes.
2. The first time, an iPhone asks whether the app may show it. Allow it.
3. Answer the question on the page. After a **No** it lists what to check.

An iPhone needs iOS 17.2 or later for this, and **Live Activities** switched on for Home Assistant. An Android phone needs
Android 16. Older ones get an ordinary notification that's updated quietly.

The card is updated at most once a minute, because phones hold back an app that sends too much. The page itself is always the
newest. When the target is reached the card turns red, and when the cook ends it goes away.

## What you're told, and how loudly

| When | How |
|---|---|
| About ten minutes before the end, or 4 °F before it | An ordinary notification |
| The target is reached | The alarm. It rings through silence on an iPhone, and at alarm volume on Android. Its button **It is out** tells the page, so you don't have to open it. At the temperature to wrap a brisket or a pork shoulder it says **Time to wrap**, and the button is **Wrapped**. If nobody does anything, it rings again after two, five and ten minutes. |
| The fire dies under a brisket or a pork shoulder: the air fell far below what it was, for fifteen minutes | The alarm if you set a target, because this happens at night too. It rings again like the one for the target, until the air rises, you write a note, or you select **I am on it**. If the fire comes back and dies again, so does the alarm. Without a target a notification that an iPhone marks as time-sensitive. |
| The fire runs away under a brisket or a pork shoulder: for ten minutes the air is 60 °F above what it was | A notification that an iPhone marks as time-sensitive |
| For half an hour the air was no warmer than the target of a brisket or a pork shoulder | The same |
| The food is back in the heat, and its target lies behind it | An ordinary notification that says at what temperature it rings now, or that nothing rings any more |
| The food has stopped rising while it rests | An ordinary notification |
| A brisket or a pork shoulder that rests has fallen to 145 °F | An ordinary notification: slice it soon, or keep it above 140 °F |
| The thermometer wasn't heard for ten minutes while food cooks | A notification that an iPhone marks as time-sensitive |
| It wasn't heard for half an hour, and a brisket or a pork shoulder with a target is on it | The alarm |
| The oven has gone cold, below 120 °F for nine minutes, and the food isn't near its target | The same, and for a brisket or a pork shoulder with a target the alarm |
| The thermometer wasn't heard for ten minutes while food rests | An ordinary notification, because the rest is no longer recorded |

The alarm rings up to four times, because a message can get lost on its way and Home Assistant doesn't learn of it. **It is
out**, another target, or an air that cools down around the food ends that.

The messages on the phones are in English, also when the page is in another language.

The target has to be reached by two readings in a row, so a single wrong one doesn't ring. If you want something else to happen,
such as a lamp that turns red, an [automation](automations.md) can do that.

## A phone that's gone

If somebody gets a new phone, the old one stays in the list and says **No longer there**. Switch it off there. Home Assistant
also tells you under **Settings > Repairs**, because otherwise nobody would notice before the next roast that nothing rings.

<img src="images/phones/gone.webp" width="320" alt="Old phone, no longer there. Its app is not signed in any more, or it takes no notifications. Open the app on that phone, or switch it off here.">
