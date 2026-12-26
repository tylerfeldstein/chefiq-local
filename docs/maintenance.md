# Look after it

This guide covers what comes up after the first roast: updates, backups, moving to another computer, and what's stored where.

## Update

With the Marketplace, updates are under **Settings > Updates**. By hand, replace the folder `custom_components/chefiq_local`.
Either way, restart Home Assistant afterwards. A cook that's running goes on after the restart, with a gap in the curve for the
time in between, so you don't have to wait until the brisket is done. I'd still wait if you're near the end, because nothing can
ring while Home Assistant starts.

The version is at the bottom of **Settings** on the page, and under **Settings > Devices & services > Chef iQ (local)**. Release
notes are on [GitHub](https://github.com/tylerfeldstein/chefiq-local/releases).

If a new version needs a newer Home Assistant, the Marketplace says so before it installs it.

## Change the title, or hide it in the sidebar

On the page, open **Settings** at the very bottom:

<img src="images/settings.webp" width="320" alt="Settings of the page: links to Thermometers, Phones and Reach, the title of the page, the switch Show it in the side bar, the list of guides, and the version.">

The title can have up to 40 characters and is what the sidebar says. If you switch **Show it in the side bar** off, the page
still opens from the card and from notifications.

The address of the page is `/cook`. If another page of your Home Assistant had that address already, it's `/chefiq-local`.

## Back up and move

Everything is part of a normal backup of Home Assistant: the list of thermometers, the settings, and all past cooks. When you
restore it on another computer, they're back.

One thing doesn't move along, which is the key that a base station shares with a Bluetooth adapter. After a move, [pair it
again](base-station.md#pair-it-again). It keeps its name.

## What is stored, and where

| What | Where | For how long |
|---|---|---|
| Thermometers, base stations, phones, title | With the other integrations of Home Assistant, in `.storage/core.config_entries` | Until you remove them |
| Running and past cooks, with their curves, notes and who started them | `.storage/chefiq_local` | The last 60 cooks |
| The readings of the last hours, so that a cook you name late still has its beginning | The same file | 36 hours |
| The history of the entities | The database of Home Assistant | As long as you've set for the recorder, 10 days if you haven't |
| The key of a base station | In the Bluetooth adapter's system, or in the proxy | Until you unpair it |

The file is written every two minutes while something cooks, every 15 minutes otherwise, and a second after somebody presses
something. After a power cut you lose two minutes at most.

If that file can't be read, because it was damaged or comes from a newer version, Cook starts without it, puts it aside as
`chefiq_local.broken.` with the time behind it, and tells you under **Settings > Repairs**. It's not deleted.

## Privacy

Nothing about your cooking leaves your house, with one exception: a notification takes the push service of the Home Assistant
app, as all of its notifications do. It contains the name of the food, its temperature and the time that's left. If you choose
no phone, there's none.

The integration has no server, asks for no account, counts nothing, and loads nothing from the internet. The typeface and the
photos come from your own Home Assistant. The maker's app and base station go on talking to the maker's cloud, and that has
nothing to do with this integration.

A thermometer sends its temperatures without any protection, so your neighbor could listen too. That's how the maker built it.

**The diagnostics file** that you can attach to a problem has no Bluetooth addresses, names, phones, people or notes in it. It
has the last packets of each thermometer with zeros in place of the address, the last 20 readings, the state of the cook, and
how many receivers and base stations there are. You can open it with any text editor and look before you send it.

## Remove it

[Install Chef iQ (local)](install.md#remove-it) has the steps. Removing deletes the past cooks.
