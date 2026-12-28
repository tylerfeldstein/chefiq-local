# Security policy

## Which version gets fixes

The latest [release](https://github.com/tylerfeldstein/chefiq-local/releases) does. If you have an older one, update it first and see
whether the problem is still there. [Look after it](docs/maintenance.md#update) shows how.

## Report a problem

Please don't open an issue for a security problem, because everybody could read it before there is a fix.
[Report it privately on GitHub](https://github.com/tylerfeldstein/chefiq-local/security/advisories/new) instead. If you have no GitHub
account, use the Contact page of [tylerfeldstein.us](https://tylerfeldstein.us).

It helps to know:

- the versions of Home Assistant and Chef iQ (local)
- what somebody could do, and what they need for it, such as a user in Home Assistant or being near your kitchen
- the steps that show it

I look after this in my spare time. I'll answer you there, work out the fix with you, and publish it as a new release with a
security advisory. The advisory names you if you'd like that.

## What belongs here

- A user of Home Assistant who isn't an administrator can do something that only an administrator should. [The messages of the
  page](docs/developers/interface.md) lists who may use which.
- A Bluetooth packet makes the integration or Home Assistant stop, or do something it shouldn't.
- A diagnostics file has an address, a name, a phone or a note in it.
- Text from a device, a cook or a user runs as code in the page or the card.

The thermometers send their temperatures to anybody nearby who listens. They are made that way, and an integration can't change it.
Report a problem in Home Assistant itself [to Home Assistant](https://www.home-assistant.io/security/), and one in the thermometers or
the Chef iQ app to their maker.
