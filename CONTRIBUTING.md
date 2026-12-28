# Contributing

Thank you for wanting to help. You don't have to write code for it: a file from a thermometer that isn't understood yet, a
clearer sentence in a guide, or a translation all make this better for the next person.

Everybody who takes part here follows the [Code of Conduct](CODE_OF_CONDUCT.md).

## Report a problem

Look at [Troubleshooting](docs/troubleshooting.md) first, because it is sorted by what you see. If that doesn't solve it, [open an
issue](https://github.com/tylerfeldstein/chefiq-local/issues/new/choose) and attach the diagnostics file that the form asks for. It
has no Bluetooth addresses, names, phones or notes in it.

A security problem doesn't belong in an issue, where everybody can read it. [The security policy](SECURITY.md) says where to
send it.

## Add a thermometer or a base station

Choose **My thermometer or base station isn't understood** when you open the issue. The diagnostics file has the last packets
of your device, and with the temperatures that the Chef iQ app showed at the same moment the bytes can be told apart. If you
want to work them out yourself, [the protocol](docs/developers/protocol.md) has every byte that is known.

## Add or correct a language

The texts are in two places: `custom_components/chefiq_local/frontend/locales/` for the page and
`custom_components/chefiq_local/translations/` for Home Assistant. Copy the English file in each, translate it, and run the unit
tests. Whatever a language lacks is shown in English, so you can offer a part of it.

## Change the code

1. For anything larger than a small fix, open an issue first, so that we agree on it before you spend an evening on it.
2. Fork the repository and make a branch. [Build and test](docs/developers/build.md) shows how to see a roast without cooking one,
   and which file does what.
3. Run the tests that fit your change:

   | You changed | Run |
   |---|---|
   | Anything | `tests/unit/run.sh` and `node --test tests/unit/*.mjs` |
   | How it works with Home Assistant | `tests/inside/run.sh` |
   | Adding devices, a cook, phones or pairing | `tests/end-to-end/run.sh` |
   | How the page or the card looks | `node dev/audit.mjs`, which should find nothing |

4. Change the guides along with the code if they describe what you changed.
5. Open a pull request with one change in it, and say what you tried and on which device.

Pictures and test data show simulated food, invented names and invented addresses. Please keep it that way, and look through your
change for your own before you send it.

The integration works without a cloud, an account or usage statistics, so I can't take a change that adds one.

## License

By sending a pull request you agree that your change is released under the [MIT License](LICENSE), like the rest.
