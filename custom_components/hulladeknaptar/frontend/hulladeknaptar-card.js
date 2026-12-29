// The card of the Hulladéknaptár integration: a bin lorry with the bins of the next collection, and the next day of each kind.
// Plain web component without dependencies or a build step. It reads the "next collection" sensor.

const BASE = new URL(".", import.meta.url).href;

const KINDS = {
  vegyes: { icon: "mdi:trash-can", dark: "#94a3b8", light: "#475569", hu: "vegyes", en: "general waste" },
  szelektiv: { icon: "mdi:recycle", dark: "#fbbf4a", light: "#8a5a00", hu: "szelektív", en: "recycling" },
  zold: { icon: "mdi:leaf", dark: "#62d15a", light: "#1f7a1f", hu: "zöldhulladék", en: "garden waste" },
  fenyo: { icon: "mdi:pine-tree", dark: "#2dd4a7", light: "#0b7560", hu: "fenyőfa", en: "Christmas tree" },
};
// From right to left on the pavement, so that the shadows fall well
const LAYERS = ["fenyo", "zold", "szelektiv", "vegyes"];

const TEXT = {
  hu: {
    next: "Következő szállítás",
    and: " és ",
    in: (n) => (n === 0 ? "ma" : n === 1 ? "holnap" : `${n} nap múlva`),
    by: "reggel 5:00-ig legyen kint",
    tonight: "tedd ki ma este",
    none: "Nincs ismert szállítási nap",
    pick: "Válaszd ki a „Következő szállítás” szenzort",
    unavailable: "A hulladéknaptár most nem érhető el",
    offline: "A forrás most nem elérhető",
    synced: (when) => (when ? `utolsó szinkron: ${when}` : "még nem volt szinkron"),
    alt: "Szemeteskocsi",
    description: "Mikor és mit visznek legközelebb",
    entity: "Szállítási hely",
    picture: "Kép",
    list: "Fajtánkénti napok",
    mode: "Kép megvilágítása",
    auto: "A témához igazodik",
    day: "Nappali",
    night: "Éjszakai",
    sun: "Napkelte és napnyugta szerint",
  },
  en: {
    next: "Next collection",
    and: " and ",
    in: (n) => (n === 0 ? "today" : n === 1 ? "tomorrow" : `in ${n} days`),
    by: "has to be out by 5:00",
    tonight: "put it out tonight",
    none: "No known collection day",
    pick: "Choose the “Next collection” sensor",
    unavailable: "The waste calendar is not available now",
    offline: "The source is not available now",
    synced: (when) => (when ? `last sync: ${when}` : "never synced"),
    alt: "Bin lorry",
    description: "When the next collection is and what is taken",
    entity: "Place",
    picture: "Picture",
    list: "Days of each kind",
    mode: "Light of the picture",
    auto: "Follow the theme",
    day: "Day",
    night: "Night",
    sun: "By sunrise and sunset",
  },
};

const text = (language) => ((language || "en").startsWith("hu") ? "hu" : "en");
const capital = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const utc = (iso) => new Date(`${iso}T00:00:00Z`); // days only: no time zones in the arithmetic
const el = (tag, className, content) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (content !== undefined) node.textContent = content;
  return node;
};

const STYLE = `
  :host { display: block; color: var(--primary-text-color); }
  ha-card { padding: 16px; cursor: pointer; overflow: hidden; height: 100%; box-sizing: border-box; }
  ha-card:focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; }
  .picture { position: relative; aspect-ratio: 700 / 392; max-width: 560px; margin: 0 auto 8px;
    mask: linear-gradient(#000 82%, transparent), linear-gradient(90deg, transparent, #000 7%, #000 95%, transparent);
    mask-composite: intersect; }
  .picture img { position: absolute; inset: 0; width: 100%; height: 100%; }
  .label, .when { color: var(--secondary-text-color); font-size: 13px; line-height: 18px; }
  .days { font-size: 30px; font-weight: 700; line-height: 38px; color: var(--primary-text-color); }
  .kinds { font-size: 20px; font-weight: 700; line-height: 28px; color: var(--primary-text-color); }
  .chip { display: inline-block; margin-top: 8px; padding: 3px 10px; border-radius: 999px; font-size: 13px; font-weight: 600;
    color: var(--primary-text-color); background: color-mix(in srgb, var(--warning-color, #ffa600) 28%, transparent); }
  ul { list-style: none; margin: 14px 0 0; padding: 0; }
  li { display: flex; align-items: center; gap: 12px; padding: 9px 0; border-top: 1px solid var(--divider-color); }
  li:last-child { padding-bottom: 0; }
  .icon { flex: none; display: grid; place-items: center; width: 32px; height: 32px; border-radius: 10px; --mdc-icon-size: 20px;
    color: var(--kind); background: color-mix(in srgb, var(--kind) 20%, transparent); }
  .name { flex: 1; min-width: 0; color: var(--primary-text-color); }
  .next .name, .next .date b { font-weight: 700; }
  .date { text-align: right; font-size: 13px; line-height: 18px; color: var(--secondary-text-color); }
  .date b { font-size: 14px; font-weight: 400; color: var(--primary-text-color); }
  .offline { display: flex; align-items: center; gap: 10px; margin-top: 14px; padding: 8px 12px; border-radius: 10px;
    font-size: 13px; line-height: 18px; --mdc-icon-size: 20px; color: var(--primary-text-color);
    background: color-mix(in srgb, var(--warning-color, #ffa600) 18%, transparent); }
  .offline ha-icon { flex: none; color: var(--warning-color, #ffa600); }
  .message { color: var(--secondary-text-color); }
`;

// Whether the text of the theme is light. The theme of the view may differ from the user's light or dark mode
const isDark = (node, fallback) => {
  const rgb = getComputedStyle(node).color.match(/^rgba?\((\d+), (\d+), (\d+)/);
  return rgb ? 0.299 * rgb[1] + 0.587 * rgb[2] + 0.114 * rgb[3] > 140 : fallback;
};

class HulladeknaptarCard extends HTMLElement {
  static getStubConfig(hass) {
    const entity = Object.keys(hass.states).find(
      (id) => hass.entities?.[id]?.platform === "hulladeknaptar" && hass.states[id].attributes.dates,
    );
    return { entity: entity ?? "" };
  }

  static getConfigForm() {
    const t = TEXT[text(document.querySelector("home-assistant")?.hass?.locale?.language)];
    const labels = { entity: t.entity, show_picture: t.picture, show_list: t.list, picture_mode: t.mode };
    return {
      schema: [
        {
          name: "entity",
          required: true,
          selector: { entity: { filter: { integration: "hulladeknaptar", domain: "sensor" } } },
        },
        { name: "show_picture", default: true, selector: { boolean: {} } },
        { name: "show_list", default: true, selector: { boolean: {} } },
        {
          name: "picture_mode",
          default: "auto",
          selector: { select: { mode: "dropdown", options: ["auto", "sun", "day", "night"].map((value) => ({ value, label: t[value] })) } },
        },
      ],
      computeLabel: (field) => labels[field.name],
      computeHelper: (field) => (field.name === "entity" ? t.pick : undefined),
    };
  }

  setConfig(config) {
    if (!config || typeof config !== "object") throw new Error("Invalid configuration");
    this._config = { show_picture: true, show_list: true, picture_mode: "auto", ...config };
    this._drawn = undefined;
    this._draw();
  }

  connectedCallback() {
    this._draw();
    // The view may get its theme only after its cards
    requestAnimationFrame(() => this._draw());
  }

  set hass(hass) {
    this._hass = hass;
    this._draw();
  }

  getCardSize() {
    return 1 + (this._config?.show_picture ? 4 : 0) + 2 + (this._config?.show_list ? 4 : 0);
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  _draw() {
    if (!this._hass || !this._config) return;
    const state = this._hass.states[this._config.entity];
    const dark = isDark(this, Boolean(this._hass.themes?.darkMode));
    const language = this._hass.locale?.language ?? this._hass.language;
    const sun = this._hass.states["sun.sun"]?.state === "below_horizon" ? "night" : "day";
    const mode = { auto: dark ? "night" : "day", sun }[this._config.picture_mode] ?? this._config.picture_mode;
    const drawn = [state, dark, language, mode];
    if (this._drawn?.every((value, i) => value === drawn[i])) return;
    this._drawn = drawn;

    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const style = el("style", "", STYLE);
    const card = document.createElement("ha-card");
    this.shadowRoot.replaceChildren(style, card);
    const t = TEXT[text(language)];
    const message = (content) => card.append(el("div", "message", content));
    if (!state) return message(t.pick);

    card.tabIndex = 0;
    card.setAttribute("role", "button");
    card.addEventListener("click", () => this._moreInfo());
    card.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      this._moreInfo();
    });
    if (state.state === "unavailable") return message(t.unavailable);
    const { dates, kinds, days_left: left } = state.attributes;
    if (!dates) return message(t.pick);

    const tone = dark ? "dark" : "light";
    const names = text(language);
    if (this._config.show_picture) {
      const picture = el("div", "picture");
      for (const part of ["auto", ...LAYERS.filter((kind) => kinds.includes(kind))]) {
        const img = document.createElement("img");
        img.src = `${BASE}img/${part}-${mode}.webp${new URL(import.meta.url).search}`;
        img.alt = part === "auto" ? t.alt : "";
        picture.append(img);
      }
      card.append(picture);
    }
    // Below everything else: the days on the card then come from the saved copy
    const footer = () => {
      if (state.attributes.source_available !== false) return;
      const last = state.attributes.last_sync;
      const when =
        last &&
        new Intl.DateTimeFormat(language, {
          year: "numeric",
          month: "short",
          day: "numeric",
          hour: "2-digit",
          minute: "2-digit",
          timeZone: this._hass.config?.time_zone,
        }).format(new Date(last));
      const line = el("div", "offline");
      const icon = document.createElement("ha-icon");
      icon.setAttribute("icon", "mdi:cloud-off-outline");
      const words = el("div");
      words.append(el("b", "", t.offline), document.createElement("br"), t.synced(when));
      line.append(icon, words);
      card.append(line);
    };
    if (!kinds.length) {
      message(t.none);
      return footer();
    }

    // Today by Home Assistant's clock, not by the browser's
    const today = utc(state.state).getTime() - left * 864e5;
    const daysTo = (iso) => Math.round((utc(iso).getTime() - today) / 864e5);
    const format = (iso, options) => new Intl.DateTimeFormat(language, { ...options, timeZone: "UTC" }).format(utc(iso));
    const date = (iso) => format(iso, { month: "short", day: "numeric" });
    const weekday = (iso) => format(iso, { weekday: "long" });

    card.append(el("div", "label", t.next), el("div", "days", capital(t.in(left))));
    const line = el("div", "kinds");
    kinds.forEach((kind, i) => {
      if (i) line.append(i === kinds.length - 1 ? t.and : ", ");
      const name = el("span", "", KINDS[kind][names]);
      name.style.color = KINDS[kind][tone];
      line.append(name);
    });
    card.append(line);
    card.append(el("div", "when", `${weekday(state.state)}, ${date(state.state)}${left ? ` · ${t.by}` : ""}`));
    if (left === 1) card.append(el("div", "chip", t.tonight));

    if (!this._config.show_list) return footer();
    const list = document.createElement("ul");
    const order = Object.keys(KINDS)
      .filter((kind) => dates[kind])
      .sort((a, b) => dates[a].localeCompare(dates[b]));
    for (const kind of order) {
      const row = el("li", dates[kind] === state.state ? "next" : "");
      row.style.setProperty("--kind", KINDS[kind][tone]);
      const box = el("div", "icon");
      const icon = document.createElement("ha-icon");
      icon.setAttribute("icon", KINDS[kind].icon);
      box.append(icon);
      const when = el("div", "date");
      when.append(el("b", "", date(dates[kind])), ` ${weekday(dates[kind])}`, document.createElement("br"), t.in(daysTo(dates[kind])));
      row.append(box, el("div", "name", capital(KINDS[kind][names])), when);
      list.append(row);
    }
    card.append(list);
    footer();
  }

  _moreInfo() {
    this.dispatchEvent(
      new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: this._config.entity } }),
    );
  }
}

if (!customElements.get("hulladeknaptar-card")) {
  customElements.define("hulladeknaptar-card", HulladeknaptarCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "hulladeknaptar-card",
    name: "Hulladéknaptár",
    description: TEXT[text(navigator.language)].description,
    preview: true,
    documentationURL: "https://github.com/tamasmarton/ha-hulladeknaptar",
  });
}
