# Install Chef iQ (local)

By the end of this guide a thermometer is in your list and the page **Cook** is in the sidebar of Home Assistant. It takes a few
minutes.

## Before you start

You need:

- Home Assistant 2026.12 or later, and the login of an administrator.
- A Chef iQ wireless thermometer that is charged. [Which ones have been tested](../README.md#does-it-work-with-my-thermometer)
  is in the README.
- Something that lets Home Assistant hear Bluetooth. If **Settings > Devices & services** lists **Bluetooth**, you have it
  already. Otherwise plug a Bluetooth adapter into the computer that runs Home Assistant, or put a Bluetooth proxy in the
  kitchen, which is the better choice if that computer is far from the oven. [Reach](reach.md) helps you decide.

You can leave the Chef iQ app on your phone and keep using it. Home Assistant only listens to the thermometers, so it takes
nothing away from the app.

## Install it with the Marketplace

The Marketplace is the part of Home Assistant that installs what other people made, and it tells you about updates. Until 2026.10
it was called HACS and had to be added first. This integration isn't in its catalog, so you give it the address on GitHub once.
Adding an address needs a GitHub account, which is free.

1. Open the repository in the Marketplace with this button:

   [![Open Chef iQ (local) in the Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=tylerfeldstein&repository=chefiq-local&category=integration)

   If the button doesn't find your Home Assistant, open **Settings > Marketplace** yourself, select **Add from link**, and enter
   `https://github.com/tylerfeldstein/chefiq-local`.
2. The first time, the Marketplace says what software from other people can do to your system and asks whether you agree. It also
   asks you to connect GitHub: it shows a code, which you enter on the page of GitHub that it links to. Afterwards a red line
   may still say **Connect GitHub to add the custom repository**. Nothing went wrong: select **Retry** below it, or open the button
   above once more.
3. Select **Add** when it asks whether to add the repository. On the page of **Chef iQ (local)**, select **Install**, and confirm it.
4. **Set up Cook** opens by itself, without a restart. Take a thermometer out of its dock, select **Submit**, and wait. The search
   takes up to a minute. Then choose your thermometer, and select **Submit** and **Finish**.

If you closed the setup, select **Set up** on the same page. I went through these steps with Home Assistant 2026.12.3.

**Cook** is now in the sidebar with your thermometer in it. [The first run](#the-first-run) says what else the page can set up, and
[Add the first thermometer](#add-the-first-thermometer) how to add another one.

## Install it by hand

This does the same without the Marketplace and without a GitHub account. You then have to look for updates yourself.

1. [Download the project](https://github.com/tylerfeldstein/chefiq-local/archive/refs/heads/main.zip) and unzip it.
2. Find the folder of your Home Assistant that has `configuration.yaml` in it. The apps **Samba share**, **Studio Code Server**
   or **File editor** show it to you if you use Home Assistant OS.
3. If there's no folder `custom_components` in it, make one. Copy the folder `custom_components/chefiq_local` from the download
   into it. Afterwards the file `custom_components/chefiq_local/manifest.json` has to be there.
4. Restart Home Assistant.

## Add the first thermometer

1. Take the thermometer out of its dock and lay it near Home Assistant or near your Bluetooth proxy. It's silent while it's in
   the dock.
2. Open **Settings > Devices & services**. After a few seconds the thermometer is there as something new:

   <img src="images/house/discovered.webp" width="720" alt="Settings, Devices and services. Under Discovered each of two thermometers appears twice: as CQ60 of Chef iQ, and with a picture of a yellow probe as Probe 1 and Probe 2 of Chef iQ (local). Each has a button Add.">

   You see it twice, because Home Assistant has an integration for these thermometers of its own, called **Chef iQ**. That one
   shows the bare temperatures. The one you want here says **Chef iQ (local)** and has the yellow probe. You can use both at the
   same time, or select **Ignore** on the other.

   If it doesn't come, select this button, or **Add integration** and search for **Chef iQ (local)**. You get the same result,
   and the next step looks for thermometers:

   [![Add the integration Chef iQ (local)](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chefiq_local)

3. Select **Add** below **Chef iQ (local)**, and confirm it with **Submit**. If it asks for a number, give the one that is
   printed on the thermometer:

   <img src="images/house/adding.webp" width="620" alt="The dialog Add Probe 1. It says that Probe 1 is heard and that Home Assistant only listens to it.">

4. Home Assistant may offer to choose a room for it. Do that or select **Skip and finish**.

You then have an entry called **Cook** with your thermometer in it, and the page **Cook** is in the sidebar. This is how it
looks once something is in the oven:

<img src="images/house/sidebar.webp" width="820" alt="Home Assistant with the entry Cook in its sidebar. The page shows a beef roast at 113 degrees and a steak that has rested for 10 minutes.">

Adding a thermometer connects to nothing. It only puts it on the list of those that you want to see here, which keeps the ones
of your neighbors out.

## The first run

The page can take you through the rest, or through all of it. If you add the integration with the button above and close its search for
thermometers, **Cook** has none yet and begins with four steps. **Not now** closes them until you open the page again.

1. **Home Assistant has to hear it.** This lists what listens for Bluetooth in your home:

   <img src="images/start/receiver.webp" width="320" alt="Step 1 of 4, Home Assistant has to hear it. A Bluetooth proxy called Kitchen and a Bluetooth adapter called Home Assistant are listed with a check mark.">

   If there's none, it says so and what to do about it, and [Reach](reach.md) has more. You can't
   go on from here, because nothing works without a receiver:

   <img src="images/start/no-receiver.webp" width="320" alt="Home Assistant has no Bluetooth receiver. The page explains what a Bluetooth proxy is and has a button that opens the settings of Home Assistant. Next is switched off.">

2. **Add your thermometer.** Everything that is heard shows up here with the temperature of its tip. Select **Add** next to
   yours:

   <img src="images/start/thermometer.webp" width="320" alt="Step 2 of 4, Add your thermometer. Three thermometers are heard, each with its number, its temperature and a button Add.">

3. **Do you have a base station?** If there's an iQ Sense in your kitchen, you can pair it now. [The base
   station](base-station.md) says what it's good for. **Go on without one** is fine, because you can do it at any time.

   <img src="images/start/station.webp" width="320" alt="Step 3 of 4, Do you have a base station? iQ Sense 100 is nearby and has a button Pair.">

4. **Which phones should ring?** Switch on the phones that may ring. If yours isn't listed, install the Home Assistant app on it first.
   [Phones and alarms](phones.md) has the details.

   <img src="images/start/phones.webp" width="320" alt="Step 4 of 4, Which phones should ring? No phone was found. Install the Home Assistant app on a phone, sign in with it and allow notifications. Buttons Look again, Back and Go on without a phone.">

Then the page says that you can put the thermometer in the food, and [Cooking](cooking.md) goes on from there:

<img src="images/start/done.webp" width="320" alt="The first run is done. The page shows a photo of two probes, Probe 1 on the counter with the button New cook, and a button Done.">

## Update it

If you used the Marketplace, an update shows up under **Settings > Updates** like any other. Install it and restart Home Assistant. If you
installed by hand, replace the folder `custom_components/chefiq_local` with the one from the new version and restart. Your
thermometers and past cooks aren't in that folder, so they stay.

If somebody has the page open during an update, it says that **Cook** was updated and offers to load itself again. A cook goes
on over a restart: what was measured before is stored, and the gap shows in the curve.

## Remove it

1. Open **Settings > Devices & services > Chef iQ (local)**, select the menu with three dots next to **Cook**, and then
   **Delete**.
2. If you installed it with the Marketplace, Home Assistant then asks whether to uninstall it as well. Select **Uninstall**. If you
   installed it by hand, delete the folder `custom_components/chefiq_local`.
3. Restart Home Assistant.

The first step deletes the past cooks for good, clears the cards on the phones, and unpairs the base station. If you want to
keep a cook, [save it as a table](cooking.md#save-a-cook-as-a-table) first.
