# The card

The card shows on a dashboard what is cooking: the food, the temperature in its middle, and how long it still takes. It uses the
colors of your theme.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/card/dark.webp">
  <img src="images/card/light.webp" width="430" alt="The card. The beef roast on thermometer 1 is at 105 degrees, with 25 minutes to 125. The row of the chicken is red: 179 degrees, take it out.">
</picture>

A row turns red when its target is reached, so you see it from a distance. A tap on the card opens the page:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/card/reached-dark.webp">
  <img src="images/card/reached-light.webp" width="430" alt="Both rows of the card are red and say Take it out.">
</picture>

## Add it to a dashboard

1. Open the dashboard and select the pencil at the top right.
2. Select **Add card**, and search for **Chef iQ (local)**.
3. Select **Save**.

You don't have to add a resource first. The integration brings the card along, and after an update the new one is used by
itself. If it isn't in the list right after the installation, load the page of your browser again, or close the app and open it
once more.

## Change what it shows

The card has an editor with two fields:

- **Title** stands above the rows. Without one there is no headline.
- **Thermometers** are the numbers that it shows. If you leave them out, you see every one that's in use, which is right for
  most kitchens.

In YAML it looks like this:

```yaml
type: custom:chefiq-card
title: Kitchen
probes: [1, 2]
```

If nothing is cooking, the card says so and takes little space. If you'd like it to disappear altogether, open its tab
**Visibility** and add the condition that the **Stage** of a thermometer isn't **Nothing on it**.

## Use the numbers in other cards

Every value is an entity too, so you can put it in a tile, a gauge or a graph.
[`examples/dashboard.yaml`](../examples/dashboard.yaml) has a view with both, and [Entities, events, actions, and
limits](reference.md#entities-of-a-thermometer) lists them.
