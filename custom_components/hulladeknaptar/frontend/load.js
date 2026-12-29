// Loads the card once Home Assistant's own elements are there. It replaces the registry of custom elements (and HTMLElement)
// while it starts, so a card defined before that would be lost.
await customElements.whenDefined("home-assistant");
await import(`./hulladeknaptar-card.js${new URL(import.meta.url).search}`);
