/**
 * Week Planner card
 *
 * Shows the week plan of one Week Planner entity as seven draggable bars
 * (Monday to Sunday) and saves every change with the
 * `week_planner.set_schedule` action. Works for non-admin users.
 *
 * Plain JavaScript web component without a build step, on purpose:
 * easy to read and to maintain.
 */

const DOMAIN = "week_planner";
const CARD_TAG = "week-planner-card";
const EDITOR_TAG = "week-planner-card-editor";
const WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"];
// Extra row that replaces the weekday on holidays (only with a holiday calendar).
const HOLIDAY = "holiday";
const ALL_DAYS = [...WEEKDAYS, HOLIDAY];
const MINUTES_PER_DAY = 24 * 60;
const DEFAULT_STEP_MINUTES = 15;
const NEW_BLOCK_MINUTES = 60;
// Pointer movement (in pixels) below which a gesture counts as a tap.
const TAP_TOLERANCE_PX = 6;
// Value changes with +/- are collected for this long before saving.
const VALUE_SAVE_DELAY_MS = 700;

// Colors for the options of selection plans (in option order).
const OPTION_COLORS = [
    "#2196f3", "#ff9800", "#4caf50", "#9c27b0", "#f44336",
    "#009688", "#795548", "#3f51b5", "#cddc39", "#607d8b",
];
// Shown in the color picker of on/off plans while no own color is set.
// The card itself uses the theme colors then.
const BOOL_PICKER_COLORS = { on: "#ffc107", off: "#78909c" };
// Prefix of the color fields in the visual card editor.
const COLOR_FIELD = "color: ";
// Prefix of the fields for own names of "on" and "off" in the card editor.
const LABEL_FIELD = "label: ";
// A copied day lives in the browser's storage, so it can be pasted into any
// other Week Planner card, also on another dashboard.
const CLIPBOARD_KEY = "week_planner_clipboard";
const CLIPBOARD_EVENT = "week-planner-clipboard";
// Material Design "content-paste" icon.
const PASTE_ICON = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path fill="currentColor" d="M19,20H5V4H7V7H17V4H19M12,2A1,1 0 0,1 13,3A1,1 0 0,1 12,4A1,1 0 0,1 11,3A1,1 0 0,1 12,2M19,2H14.82C14.4,0.84 13.3,0 12,0C10.7,0 9.6,0.84 9.18,2H5A2,2 0 0,0 3,4V20A2,2 0 0,0 5,22H19A2,2 0 0,0 21,20V4A2,2 0 0,0 19,2Z"/></svg>';

// --------------------------------------------------------------------------
// Translations. The language follows the user's profile in Home Assistant.
// --------------------------------------------------------------------------

const TRANSLATIONS = {
    en: {
        days_short: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun", "Hol"],
        days_long: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday", "Holiday"],
        on: "On",
        off: "Off",
        unknown: "Not set",
        now: "Now",
        next: "Next change",
        never: "No change planned",
        default_value: "Default value",
        from: "From",
        to: "To",
        value: "Value",
        delete: "Delete",
        close: "Close",
        clear: "No default value",
        default_help: "Applies whenever no block is active. Without a default value the state is unknown there.",
        copy_to: "Copy this day to:",
        copy_apply: "Copy",
        clear_day: "Clear day",
        copy_clipboard: "Copy to clipboard",
        clipboard: "Copied: {day}",
        clipboard_paste: "Tap {icon} next to a day to paste.",
        clipboard_unfit: "Does not fit this plan (different type or values).",
        clipboard_clear: "Empty clipboard",
        paste: "Paste",
        editor_label: "Name for \"{state}\" (optional)",
        hint: "Tap a free spot to add a block. Drag blocks to move them, tap one to edit it. Tap a day name to copy or clear the whole day.",
        error_overlap: "This time overlaps another block.",
        error_order: "The start must be before the end.",
        error_entity: "Entity not found",
        error_save: "Could not save",
        editor_entity: "Entity",
        editor_title: "Title (optional)",
        editor_step: "Drag step in minutes",
        editor_color: "Color",
        editor_holiday_on: "Holiday row: active with {calendar}.",
        editor_holiday_off: "Holiday row: off.",
        editor_holiday_where: "The holiday calendar belongs to the plan, not to the card: Settings → Devices & services → Helpers → (plan) → gear icon → Week Planner options.",
    },
    de: {
        days_short: ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So", "FT"],
        days_long: ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag", "Feiertag"],
        on: "An",
        off: "Aus",
        unknown: "Nicht gesetzt",
        now: "Jetzt",
        next: "Nächster Wechsel",
        never: "Kein Wechsel geplant",
        default_value: "Standardwert",
        from: "Von",
        to: "Bis",
        value: "Wert",
        delete: "Löschen",
        close: "Schließen",
        clear: "Kein Standardwert",
        default_help: "Gilt immer dann, wenn kein Abschnitt aktiv ist. Ohne Standardwert ist der Zustand dort unbekannt.",
        copy_to: "Diesen Tag kopieren nach:",
        copy_apply: "Kopieren",
        clear_day: "Tag leeren",
        copy_clipboard: "In Zwischenablage",
        clipboard: "Kopiert: {day}",
        clipboard_paste: "Zum Einfügen {icon} neben einem Tag antippen.",
        clipboard_unfit: "Passt nicht zu diesem Plan (anderer Typ oder andere Werte).",
        clipboard_clear: "Zwischenablage leeren",
        paste: "Einfügen",
        editor_label: "Name für „{state}“ (optional)",
        hint: "Auf eine freie Stelle tippen fügt einen Abschnitt hinzu. Abschnitte zum Verschieben ziehen, zum Bearbeiten antippen. Auf den Tagesnamen tippen, um den ganzen Tag zu kopieren oder zu leeren.",
        error_overlap: "Diese Zeit überschneidet sich mit einem anderen Abschnitt.",
        error_order: "Der Beginn muss vor dem Ende liegen.",
        error_entity: "Entität nicht gefunden",
        error_save: "Speichern fehlgeschlagen",
        editor_entity: "Entität",
        editor_title: "Titel (optional)",
        editor_step: "Raster beim Ziehen in Minuten",
        editor_color: "Farbe",
        editor_holiday_on: "Feiertagszeile: aktiv mit {calendar}.",
        editor_holiday_off: "Feiertagszeile: aus.",
        editor_holiday_where: "Der Feiertagskalender gehört zum Plan, nicht zur Karte: Einstellungen → Geräte & Dienste → Helfer → (Plan) → Zahnrad → Week Planner-Optionen.",
    },
};

function languageOf(hass) {
    const language = (hass && (hass.locale?.language || hass.language)) || "en";
    return language.toLowerCase().startsWith("de") ? "de" : "en";
}

function translate(hass, key) {
    const texts = TRANSLATIONS[languageOf(hass)];
    return texts[key] ?? TRANSLATIONS.en[key] ?? key;
}

// --------------------------------------------------------------------------
// Small helpers
// --------------------------------------------------------------------------

/**
 * Turn whatever callService rejected with into readable text.
 *
 * Websocket errors are plain objects like {code, message}, not Error
 * instances, and a lost connection rejects with a number or an object
 * without message. String(err) would show "[object Object]" then.
 */
function errorText(err) {
    if (err === null || err === undefined) {
        return "?";
    }
    if (typeof err === "string") {
        return err;
    }
    if (typeof err === "number") {
        // home-assistant-js-websocket: 1 = connection error, 2/3 = auth, 4 = lost
        return err === 1 || err === 4 ? "connection lost" : `error ${err}`;
    }
    const message = err.message || err.error?.message || err.body?.message;
    if (message) {
        return err.code ? `${message} (${err.code})` : message;
    }
    if (err.code) {
        return String(err.code);
    }
    try {
        return JSON.stringify(err);
    } catch {
        return String(err);
    }
}

function escapeHtml(value) {
    return String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

/** "06:30" -> 390, "24:00" -> 1440. */
function parseTime(text) {
    const [hours, minutes] = String(text).split(":").map(Number);
    return hours * 60 + minutes;
}

/** 390 -> "06:30". */
function formatTime(minutes) {
    const hours = Math.floor(minutes / 60);
    const rest = minutes % 60;
    return `${String(hours).padStart(2, "0")}:${String(rest).padStart(2, "0")}`;
}

function clamp(value, minimum, maximum) {
    return Math.min(Math.max(value, minimum), maximum);
}

function snap(minutes, step) {
    return Math.round(minutes / step) * step;
}

function decimalsOf(step) {
    const text = String(step ?? 1);
    return text.includes(".") ? text.split(".")[1].length : 0;
}

/**
 * A color from the card configuration as CSS: [r, g, b] from the color
 * picker, or a string like "#ff0000" / "red" written in YAML. Anything
 * else is ignored, so the config cannot inject other CSS.
 */
function cssColor(value) {
    if (Array.isArray(value) && value.length === 3 && value.every(Number.isFinite)) {
        return `rgb(${value.map((part) => clamp(Math.round(part), 0, 255)).join(", ")})`;
    }
    if (typeof value === "string" && /^[#\w(),.%\s-]{1,40}$/.test(value)) {
        return value;
    }
    return null;
}

/** "#ff9800" -> [255, 152, 0] (for the color picker). */
function hexToRgb(hex) {
    const number = parseInt(hex.slice(1), 16);
    return [(number >> 16) & 255, (number >> 8) & 255, number & 255];
}

/** The copied day, or null. Storage can be blocked (private mode). */
function readClipboard() {
    try {
        const raw = window.localStorage.getItem(CLIPBOARD_KEY);
        return raw ? JSON.parse(raw) : null;
    } catch (_ignored) {
        return null;
    }
}

function writeClipboard(value) {
    try {
        if (value) {
            window.localStorage.setItem(CLIPBOARD_KEY, JSON.stringify(value));
        } else {
            window.localStorage.removeItem(CLIPBOARD_KEY);
        }
    } catch (_ignored) {
        // Without storage the clipboard only lives until the page reloads.
    }
    window.__weekPlannerClipboard = value;
    // Let every Week Planner card on the page show or hide its paste buttons.
    window.dispatchEvent(new CustomEvent(CLIPBOARD_EVENT));
}

/** Index of the current weekday with Monday = 0. */
function todayIndex(date) {
    return (date.getDay() + 6) % 7;
}

// --------------------------------------------------------------------------
// The card
// --------------------------------------------------------------------------

class WeekPlannerCard extends HTMLElement {
    constructor() {
        super();
        this.attachShadow({ mode: "open" });
        this._config = null;
        this._hass = null;
        this._stateObj = null;
        // Local working copy of the plan: { default_value, days: { monday: [{start, end, value}] } }
        this._plan = null;
        // Selected element: { day, index } for a block, { dayMenu: true, day }
        // for a whole day, { isDefault: true } for the default value, or null.
        this._selection = null;
        this._copyTargets = new Set();
        this._showCopy = false;
        this._lastValue = undefined;
        this._error = "";
        this._gesture = null;
        this._pendingSave = null;
        this._clockTimer = null;
    }

    // ----- Home Assistant card API -----

    static getConfigElement() {
        return document.createElement(EDITOR_TAG);
    }

    static getStubConfig(hass) {
        const entity = Object.keys(hass.states).find(
            (entityId) => hass.states[entityId].attributes?.schedule_type !== undefined
                && hass.states[entityId].attributes?.schedule !== undefined,
        );
        return { entity: entity || "" };
    }

    setConfig(config) {
        if (!config || !config.entity) {
            throw new Error("Please define an entity (Week Planner).");
        }
        this._config = { step_minutes: DEFAULT_STEP_MINUTES, ...config };
        this._render();
    }

    set hass(hass) {
        const languageChanged = languageOf(hass) !== languageOf(this._hass);
        this._hass = hass;
        const stateObj = hass.states[this._config?.entity];

        // Only rebuild when our entity changed, never in the middle of a gesture
        // or while a change is still waiting to be saved.
        if (stateObj !== this._stateObj || languageChanged) {
            this._stateObj = stateObj;
            if (!this._gesture && !this._pendingSave && !this._isTyping()) {
                this._loadPlanFromState();
                this._renderIfChanged(languageChanged);
            }
        }
    }

    /**
     * Home Assistant sends a new state object for every save, also when it
     * only confirms what the card already shows. Rendering again then would
     * only make the card flicker.
     */
    _renderIfChanged(force = false) {
        if (!force && this._fingerprint() === this._lastFingerprint) {
            return;
        }
        this._render();
    }

    _fingerprint() {
        return JSON.stringify([this._stateObj?.state, this._stateObj?.attributes, this._plan]);
    }

    getCardSize() {
        return 6;
    }

    getGridOptions() {
        return { columns: 12, min_columns: 6, rows: "auto" };
    }

    connectedCallback() {
        // Move the "now" line once a minute.
        this._clockTimer = setInterval(() => this._updateNowLine(), 60 * 1000);
        // Copied days: from this page and from other browser tabs.
        this._onClipboardChanged = () => this._render();
        window.addEventListener(CLIPBOARD_EVENT, this._onClipboardChanged);
        window.addEventListener("storage", this._onClipboardChanged);
    }

    disconnectedCallback() {
        clearInterval(this._clockTimer);
        this._clockTimer = null;
        window.removeEventListener(CLIPBOARD_EVENT, this._onClipboardChanged);
        window.removeEventListener("storage", this._onClipboardChanged);
    }

    _clipboard() {
        return readClipboard() ?? window.__weekPlannerClipboard ?? null;
    }

    /**
     * Can the copied day be pasted into this plan? Same type, and every value
     * must be allowed here (range and step, or one of the options).
     */
    _clipboardFits(clip) {
        if (!clip || clip.schedule_type !== this._scheduleType) {
            return false;
        }
        const attributes = this._stateObj?.attributes || {};
        return (clip.blocks || []).every((block) => {
            if (this._scheduleType === "number") {
                const value = Number(block.value);
                const steps = (value - attributes.min) / attributes.step;
                return value >= attributes.min - 1e-9 && value <= attributes.max + 1e-9
                    && Math.abs(steps - Math.round(steps)) < 1e-6;
            }
            if (this._scheduleType === "select") {
                return (attributes.options || []).includes(block.value);
            }
            return true;
        });
    }

    _renderClipboard() {
        const clip = this._clipboard();
        if (!clip) {
            return "";
        }
        const t = (key) => translate(this._hass, key);
        const fits = this._clipboardFits(clip);
        const detail = fits
            ? escapeHtml(t("clipboard_paste")).replace("{icon}", PASTE_ICON)
            : escapeHtml(t("clipboard_unfit"));
        return `
            <div class="clipboard ${fits ? "" : "unfit"}">
                <div>
                    <b>${escapeHtml(t("clipboard").replace("{day}", clip.label || ""))}</b>
                    <div class="clipboard-detail">${detail}</div>
                </div>
                <button class="icon" data-action="clear-clipboard" aria-label="${escapeHtml(t("clipboard_clear"))}" title="${escapeHtml(t("clipboard_clear"))}">✕</button>
            </div>`;
    }

    // ----- Plan handling -----

    get _scheduleType() {
        return this._stateObj?.attributes?.schedule_type || "bool";
    }

    get _step() {
        return Math.max(1, Number(this._config.step_minutes) || DEFAULT_STEP_MINUTES);
    }

    _loadPlanFromState() {
        const schedule = this._stateObj?.attributes?.schedule;
        if (!schedule) {
            this._plan = null;
            return;
        }
        const days = {};
        for (const day of ALL_DAYS) {
            days[day] = (schedule[day] || []).map((block) => ({
                start: parseTime(block.from),
                end: parseTime(block.to),
                // On/off blocks without a value are "on" (plans from v0.1).
                value: this._scheduleType === "bool" ? (block.value ?? true) : block.value,
            }));
        }
        this._plan = { default_value: schedule.default_value ?? null, days };

        // Drop a selection that no longer exists.
        if (this._selection && this._selection.index !== undefined) {
            const blocks = days[this._selection.day] || [];
            if (!blocks[this._selection.index]) {
                this._selection = null;
            }
        }
    }

    /** Value for a newly created block. */
    _newBlockValue() {
        const attributes = this._stateObj.attributes;
        if (this._scheduleType === "bool") {
            // A new block makes sense as the opposite of the default.
            return !(this._plan.default_value ?? false);
        }
        if (this._lastValue !== undefined && this._lastValue !== null) {
            return this._lastValue;
        }
        if (this._scheduleType === "select") {
            return attributes.options?.[0];
        }
        const { min, max, step } = attributes;
        const middle = min + Math.round((max - min) / 2 / step) * step;
        return Number(middle.toFixed(decimalsOf(step)));
    }

    /** Free range around a block (or a position) on one day. */
    _freeRange(day, ignoreIndex) {
        const blocks = this._plan.days[day];
        const previous = ignoreIndex > 0 ? blocks[ignoreIndex - 1] : null;
        const next = blocks[ignoreIndex + 1] || null;
        return {
            min: previous ? previous.end : 0,
            max: next ? next.start : MINUTES_PER_DAY,
        };
    }

    _blocksAsService(day) {
        return this._plan.days[day].map((block) => ({
            from: formatTime(block.start),
            to: formatTime(block.end),
            value: block.value,
        }));
    }

    /** Drop a value change that is still waiting to be saved. */
    _cancelPendingSave() {
        clearTimeout(this._pendingSave);
        this._pendingSave = null;
    }

    async _save(data) {
        this._error = "";
        try {
            await this._hass.callService(DOMAIN, "set_schedule", data, {
                entity_id: this._config.entity,
            });
        } catch (err) {
            this._error = await this._describeError(err);
            // Fall back to what Home Assistant actually has.
            this._loadPlanFromState();
            this._render();
        }
    }

    async _saveDays(days) {
        const data = {};
        for (const day of days) {
            data[day] = this._blocksAsService(day);
        }
        await this._save(data);
    }

    /** Collect quick value changes (+/- taps) and save them together. */
    _saveLater(callback) {
        clearTimeout(this._pendingSave);
        this._pendingSave = setTimeout(async () => {
            await callback();
            this._pendingSave = null;
            // State updates that arrived meanwhile were skipped, apply now.
            this._loadPlanFromState();
            this._renderIfChanged();
        }, VALUE_SAVE_DELAY_MS);
    }

    async _describeError(err) {
        const fallback = `${translate(this._hass, "error_save")}: ${errorText(err)}`;
        if (!err?.translation_key || !this._hass.localize) {
            return fallback;
        }
        try {
            if (this._hass.loadBackendTranslation) {
                await this._hass.loadBackendTranslation("exceptions", DOMAIN);
            }
            const text = this._hass.localize(
                `component.${DOMAIN}.exceptions.${err.translation_key}.message`,
                err.translation_placeholders || {},
            );
            return text || fallback;
        } catch (_ignored) {
            return fallback;
        }
    }

    // ----- Value display -----

    _formatValue(value) {
        const attributes = this._stateObj?.attributes || {};
        if (value === null || value === undefined) {
            return translate(this._hass, "unknown");
        }
        if (this._scheduleType === "bool") {
            // Own names from the card configuration, e.g. "Comfort"/"Eco".
            const own = this._config?.labels?.[value ? "on" : "off"];
            return own ? String(own) : translate(this._hass, value ? "on" : "off");
        }
        if (this._scheduleType === "number") {
            const decimals = decimalsOf(attributes.step);
            const language = languageOf(this._hass);
            const text = Number(value).toLocaleString(language, {
                minimumFractionDigits: decimals,
                maximumFractionDigits: decimals,
            });
            return attributes.unit_of_measurement ? `${text} ${attributes.unit_of_measurement}` : text;
        }
        return String(value);
    }

    _colorOf(value) {
        const attributes = this._stateObj?.attributes || {};
        if (this._scheduleType === "number") {
            const range = attributes.max - attributes.min || 1;
            const ratio = clamp((value - attributes.min) / range, 0, 1);
            // Blue (low) to red (high).
            const hue = Math.round(220 - 220 * ratio);
            return `hsl(${hue}, 65%, 48%)`;
        }
        // Own colors from the card configuration win.
        const colors = this._config?.colors || {};
        if (this._scheduleType === "select") {
            const own = cssColor(colors[value]);
            if (own) {
                return own;
            }
            const index = Math.max(0, (attributes.options || []).indexOf(value));
            return OPTION_COLORS[index % OPTION_COLORS.length];
        }
        const own = cssColor(colors[value ? "on" : "off"]);
        if (own) {
            return own;
        }
        return value
            ? "var(--state-active-color, var(--primary-color))"
            : "var(--state-inactive-color, #78909c)";
    }

    // ----- Rendering -----

    _render() {
        if (!this._config) {
            return;
        }
        const t = (key) => translate(this._hass, key);
        this._lastFingerprint = this._fingerprint();

        if (this._hass && !this._stateObj) {
            this._setCardContent(`<div class="warning">${escapeHtml(t("error_entity"))}: ${escapeHtml(this._config.entity)}</div>`);
            return;
        }
        if (!this._plan) {
            this._setCardContent("");
            return;
        }

        const attributes = this._stateObj.attributes;
        const title = this._config.title ?? attributes.friendly_name ?? "";
        const nextEvent = attributes.next_event ? new Date(attributes.next_event) : null;
        let nextText = t("never");
        if (nextEvent) {
            const weekday = t("days_short")[todayIndex(nextEvent)];
            const time = formatTime(nextEvent.getHours() * 60 + nextEvent.getMinutes());
            const nextValue = this._scheduleType === "bool"
                ? !this._isOn()
                : attributes.next_value;
            nextText = `${t("next")}: ${weekday} ${time} → ${escapeHtml(this._formatValue(nextValue))}`;
        }
        const currentValue = this._scheduleType === "bool" ? this._isOn() : this._currentValue();

        // Everything sits in our own positioned box, so the floating editor
        // is placed relative to this card and not to some element of the
        // dashboard (ha-card itself is not reliably positioned).
        this._setCardContent(`
              <div class="content">
                <div class="header">
                    <div class="title">${escapeHtml(title)}</div>
                    <div class="status">
                        <span class="current">${t("now")}: ${escapeHtml(this._formatValue(currentValue))}</span>
                        <span class="next">${nextText}</span>
                    </div>
                </div>
                ${this._renderDefaultValue()}
                ${this._renderClipboard()}
                <div class="week">
                    <div class="row scale">
                        <div class="label"></div>
                        <div class="scale-track">
                            ${[0, 6, 12, 18, 24].map((hour) => `<span style="left:${(hour / 24) * 100}%">${hour}</span>`).join("")}
                        </div>
                        ${this._clipboardFits(this._clipboard()) ? '<div class="paste-spacer"></div>' : ""}
                    </div>
                    ${this._days.map((day) => this._renderDay(day, ALL_DAYS.indexOf(day))).join("")}
                </div>
                ${this._error ? `<div class="error">${escapeHtml(this._error)}</div>` : ""}
                <div class="hint">${escapeHtml(t("hint"))}</div>
                ${this._renderEditor()}
              </div>`);

        this._attachListeners();
        this._updateNowLine();
        this._markNarrowBlock();
        this._placeEditor();
    }

    /** Mark the selected block when it is too short for grips on its ends. */
    _markNarrowBlock() {
        const block = this.shadowRoot.querySelector(".block.selected");
        if (block && block.getBoundingClientRect().width < 40) {
            block.classList.add("narrow");
        }
    }

    /**
     * The editor floats over the other days instead of being added below
     * the bars, so the card keeps its size. It goes below the selected day
     * if there is room (early weekdays) and above it otherwise (late ones),
     * and never covers the selected bar itself.
     */
    _placeEditor() {
        const editor = this.shadowRoot.querySelector(".editor");
        if (!editor) {
            return;
        }
        const card = this.shadowRoot.querySelector(".content");
        const anchor = this._selection.isDefault
            ? this.shadowRoot.querySelector(".default-value")
            : this.shadowRoot.querySelector(`.row[data-row="${this._selection.day}"]`);
        if (!card || !anchor) {
            return;
        }
        const gap = 6;
        const cardRect = card.getBoundingClientRect();
        const anchorRect = anchor.getBoundingClientRect();
        const height = editor.offsetHeight;
        const anchorTop = anchorRect.top - cardRect.top;
        const anchorBottom = anchorRect.bottom - cardRect.top;
        const roomBelow = cardRect.height - anchorBottom - gap;
        const roomAbove = anchorTop - gap;

        let top;
        if (this._selection.isDefault || height <= roomBelow) {
            top = anchorBottom + gap;
        } else if (height <= roomAbove) {
            top = anchorTop - gap - height;
        } else {
            // Fits nowhere completely (e.g. with the copy panel open): hang
            // out of the card at the bottom instead of covering the bar.
            top = anchorBottom + gap;
        }
        editor.style.top = `${top}px`;
        editor.style.visibility = "visible";
    }

    /**
     * Replace only what is inside ha-card. Recreating ha-card itself on every
     * update restarted its transitions and made the whole card flicker.
     */
    _setCardContent(html) {
        let card = this.shadowRoot.querySelector("ha-card");
        if (!card) {
            this.shadowRoot.innerHTML = `${STYLE}<ha-card></ha-card>`;
            card = this.shadowRoot.querySelector("ha-card");
        }
        card.innerHTML = html;
    }

    /** The rows shown: the weekdays, plus the holiday row if a calendar is set. */
    get _days() {
        return this._stateObj?.attributes?.holiday_calendar ? ALL_DAYS : WEEKDAYS;
    }

    /** Index of the row that applies today (the holiday row on holidays). */
    _todayRow() {
        if (this._stateObj?.attributes?.holiday_today) {
            return ALL_DAYS.indexOf(HOLIDAY);
        }
        return todayIndex(new Date());
    }

    _isOn() {
        return this._stateObj.state === "on";
    }

    _currentValue() {
        const state = this._stateObj.state;
        if (state === "unknown" || state === "unavailable") {
            return null;
        }
        return this._scheduleType === "number" ? Number(state) : state;
    }

    _renderDefaultValue() {
        const t = (key) => translate(this._hass, key);
        // On/off plans are "off" outside of blocks unless a default is set.
        const value = this._scheduleType === "bool"
            ? (this._plan.default_value ?? false)
            : this._plan.default_value;
        const selected = this._selection?.isDefault ? "selected" : "";
        const color = value === null ? "var(--disabled-color, #bdbdbd)" : this._colorOf(value);
        return `
            <button class="default-value ${selected}" data-action="select-default">
                <span class="swatch" style="background:${color}"></span>
                <span>${escapeHtml(t("default_value"))}: <b>${escapeHtml(this._formatValue(value))}</b></span>
            </button>`;
    }

    _renderDay(day, dayIndex) {
        const t = (key) => translate(this._hass, key);
        const blocks = this._plan.days[day];
        const isToday = dayIndex === this._todayRow();
        // Free parts of the bar get a light tint of the default value, so a
        // plan that is "on" by default does not look "off" between blocks.
        const defaultValue = this._scheduleType === "bool"
            ? (this._plan.default_value ?? false)
            : this._plan.default_value;
        // "Off" without an own color stays the plain grey bar.
        const plainOff = defaultValue === false && !cssColor(this._config.colors?.off);
        const gapStyle = defaultValue === null || plainOff
            ? ""
            : `background-color: color-mix(in srgb, ${this._colorOf(defaultValue)} 30%, var(--secondary-background-color));`;
        const blocksHtml = blocks.map((block, index) => {
            const selected = this._selection && !this._selection.isDefault
                && this._selection.day === day && this._selection.index === index;
            const left = (block.start / MINUTES_PER_DAY) * 100;
            const width = ((block.end - block.start) / MINUTES_PER_DAY) * 100;
            const label = this._formatValue(block.value);
            return `
                <div class="block ${selected ? "selected" : ""}" data-day="${day}" data-index="${index}"
                     style="left:${left}%;width:${width}%;background:${this._colorOf(block.value)}">
                    <span class="block-label">${escapeHtml(label)}</span>
                    ${selected ? `
                        <div class="handle start" data-handle="start"></div>
                        <div class="handle end" data-handle="end"></div>` : ""}
                </div>`;
        }).join("");

        return `
            <div class="row ${day === HOLIDAY ? "holiday-row" : ""}" data-row="${day}">
                <button class="label day-button ${isToday ? "today" : ""} ${this._selection?.dayMenu && this._selection.day === day ? "selected" : ""}"
                        data-action="day-menu" data-day="${day}" title="${escapeHtml(t("days_long")[dayIndex])}">${escapeHtml(t("days_short")[dayIndex])}</button>
                <div class="track" data-day="${day}" style="${gapStyle}">
                    ${blocksHtml}
                    ${isToday ? '<div class="now-line"></div>' : ""}
                    <div class="bubble" hidden></div>
                </div>
                ${this._clipboardFits(this._clipboard()) ? `
                    <button class="icon paste" data-action="paste-day" data-day="${day}"
                            aria-label="${escapeHtml(t("paste"))}" title="${escapeHtml(t("paste"))}: ${escapeHtml(t("days_long")[dayIndex])}">${PASTE_ICON}</button>` : ""}
            </div>`;
    }

    _renderValueControl(value) {
        const attributes = this._stateObj.attributes;
        if (this._scheduleType === "number") {
            // The value can be typed (comma or dot) or changed with +/-.
            const decimals = decimalsOf(attributes.step);
            const text = value === null || value === undefined
                ? ""
                : Number(value).toLocaleString(languageOf(this._hass), {
                    minimumFractionDigits: decimals,
                    maximumFractionDigits: decimals,
                    useGrouping: false,
                });
            return `
                <div class="value-control">
                    <button class="round" data-action="value-down" aria-label="-">−</button>
                    <label class="value-input">
                        <input type="text" inputmode="decimal" data-field="value"
                               value="${escapeHtml(text)}" aria-label="${escapeHtml(translate(this._hass, "value"))}">
                        <span>${escapeHtml(attributes.unit_of_measurement || "")}</span>
                    </label>
                    <button class="round" data-action="value-up" aria-label="+">+</button>
                </div>
                <div class="range">${escapeHtml(this._formatValue(attributes.min))} – ${escapeHtml(this._formatValue(attributes.max))}</div>`;
        }
        if (this._scheduleType === "bool") {
            const current = value ?? false;
            return `
                <div class="options">
                    ${[true, false].map((option) => `
                        <button class="option ${option === current ? "active" : ""}" data-action="value-bool"
                                data-option="${option ? "on" : "off"}" style="--option-color:${this._colorOf(option)}">
                            ${escapeHtml(this._formatValue(option))}
                        </button>`).join("")}
                </div>`;
        }
        if (this._scheduleType === "select") {
            return `
                <div class="options">
                    ${(attributes.options || []).map((option) => `
                        <button class="option ${option === value ? "active" : ""}" data-action="value-option"
                                data-option="${escapeHtml(option)}" style="--option-color:${this._colorOf(option)}">
                            ${escapeHtml(option)}
                        </button>`).join("")}
                </div>`;
        }
        return "";
    }

    _renderEditor() {
        if (!this._selection) {
            return "";
        }
        const t = (key) => translate(this._hass, key);

        if (this._selection.isDefault) {
            return `
                <div class="editor">
                    ${this._renderEditorTitle(t("default_value"))}
                    ${this._renderValueControl(this._plan.default_value)}
                    ${this._scheduleType === "bool" ? "" : `
                        <div class="default-help">${escapeHtml(t("default_help"))}</div>
                        <div class="actions">
                            <button data-action="clear-default">${escapeHtml(t("clear"))}</button>
                        </div>`}
                </div>`;
        }

        if (this._selection.dayMenu) {
            return this._renderDayMenu(this._selection.day);
        }

        const { day, index } = this._selection;
        const block = this._plan.days[day][index];
        const dayIndex = ALL_DAYS.indexOf(day);
        return `
            <div class="editor">
                ${this._renderEditorTitle(t("days_long")[dayIndex])}
                <div class="times">
                    <label>${escapeHtml(t("from"))}
                        <input type="time" step="300" data-field="start" value="${formatTime(block.start)}">
                    </label>
                    <label>${escapeHtml(t("to"))}
                        <input type="time" step="300" data-field="end" value="${formatTime(block.end % MINUTES_PER_DAY)}">
                    </label>
                </div>
                ${this._renderValueControl(block.value)}
                <div class="actions">
                    <button class="danger" data-action="delete">${escapeHtml(t("delete"))}</button>
                </div>

            </div>`;
    }

    /** Actions for a whole day: copy it to other days or clear it. */
    _renderDayMenu(day) {
        const t = (key) => translate(this._hass, key);
        const dayIndex = ALL_DAYS.indexOf(day);
        const copyChips = this._days.map((target) => {
            const targetIndex = ALL_DAYS.indexOf(target);
            if (target === day) {
                return "";
            }
            const active = this._copyTargets.has(target) ? "active" : "";
            return `<button class="chip ${active}" data-action="toggle-copy" data-day="${target}">${escapeHtml(t("days_short")[targetIndex])}</button>`;
        }).join("");

        const empty = this._plan.days[day].length === 0;
        return `
            <div class="editor">
                ${this._renderEditorTitle(t("days_long")[dayIndex])}
                <div class="section-label">${escapeHtml(t("copy_to"))}</div>
                <div class="chips">${copyChips}</div>
                <div class="actions">
                    <button data-action="apply-copy" ${this._copyTargets.size ? "" : "disabled"}>${escapeHtml(t("copy_apply"))}</button>
                    <button data-action="copy-clipboard">${escapeHtml(t("copy_clipboard"))}</button>
                    <button class="danger" data-action="clear-day" ${empty ? "disabled" : ""}>${escapeHtml(t("clear_day"))}</button>
                </div>
            </div>`;
    }

    _renderEditorTitle(text) {
        const label = escapeHtml(translate(this._hass, "close"));
        return `
            <div class="editor-title">
                <span>${escapeHtml(text)}</span>
                <button class="icon" data-action="close" aria-label="${label}" title="${label}">✕</button>
            </div>`;
    }

    _updateNowLine() {
        const line = this.shadowRoot?.querySelector(".now-line");
        if (!line) {
            return;
        }
        const now = new Date();
        const minutes = now.getHours() * 60 + now.getMinutes();
        line.style.left = `${(minutes / MINUTES_PER_DAY) * 100}%`;
    }

    // ----- Interaction -----

    _attachListeners() {
        const root = this.shadowRoot;
        root.querySelectorAll(".track").forEach((track) => {
            track.addEventListener("pointerdown", (event) => this._onPointerDown(event, track));
            track.addEventListener("pointermove", (event) => this._onPointerMove(event));
            track.addEventListener("pointerup", (event) => this._onPointerUp(event));
            track.addEventListener("pointercancel", () => this._cancelGesture());
        });
        root.querySelectorAll("[data-action]").forEach((element) => {
            element.addEventListener("click", (event) => this._onAction(event, element));
        });
        // Time inputs fire "change" for every typed digit (a "2" already
        // means 02:00), so the time is only taken over on Enter or when the
        // field is left.
        root.querySelectorAll('input[data-field="start"], input[data-field="end"]').forEach((input) => {
            input.addEventListener("keydown", (event) => {
                if (event.key === "Enter") {
                    input.blur();
                }
            });
            input.addEventListener("blur", () => this._onTimeInput(input));
        });
        root.querySelectorAll('input[data-field="value"]').forEach((input) => {
            input.addEventListener("change", () => this._onValueInput(input));
            input.addEventListener("keydown", (event) => {
                if (event.key === "Enter") {
                    input.blur();
                }
            });
        });
    }

    _minuteAt(event, rect) {
        return ((event.clientX - rect.left) / rect.width) * MINUTES_PER_DAY;
    }

    _onPointerDown(event, track) {
        if (event.button !== undefined && event.button !== 0) {
            return;
        }
        const day = track.dataset.day;
        const blockElement = event.target.closest(".block");
        const handle = event.target.closest(".handle");
        const rect = track.getBoundingClientRect();

        this._gesture = {
            day,
            track,
            rect,
            startX: event.clientX,
            moved: false,
            pointerId: event.pointerId,
            mode: "create",
        };

        if (blockElement) {
            const index = Number(blockElement.dataset.index);
            const block = this._plan.days[day][index];
            Object.assign(this._gesture, {
                mode: handle ? handle.dataset.handle : "move",
                index,
                element: blockElement,
                original: { ...block },
                range: this._freeRange(day, index),
            });
            // Blocks are dragged horizontally, the page must not scroll then.
            track.setPointerCapture(event.pointerId);
            event.preventDefault();
        }
    }

    _onPointerMove(event) {
        const gesture = this._gesture;
        if (!gesture || event.pointerId !== gesture.pointerId) {
            return;
        }
        if (Math.abs(event.clientX - gesture.startX) > TAP_TOLERANCE_PX) {
            gesture.moved = true;
        }
        if (!gesture.moved || gesture.mode === "create") {
            return;
        }

        const step = this._step;
        const delta = snap(((event.clientX - gesture.startX) / gesture.rect.width) * MINUTES_PER_DAY, step);
        const { original, range } = gesture;
        let start = original.start;
        let end = original.end;

        if (gesture.mode === "move") {
            const length = original.end - original.start;
            start = clamp(original.start + delta, range.min, range.max - length);
            end = start + length;
        } else if (gesture.mode === "start") {
            start = clamp(original.start + delta, range.min, original.end - step);
        } else {
            end = clamp(original.end + delta, original.start + step, range.max);
        }

        gesture.result = { start, end };
        gesture.element.style.left = `${(start / MINUTES_PER_DAY) * 100}%`;
        gesture.element.style.width = `${((end - start) / MINUTES_PER_DAY) * 100}%`;
        this._showBubble(gesture, `${formatTime(start)} – ${formatTime(end)}`);
    }

    _showBubble(gesture, text) {
        const bubble = gesture.track.querySelector(".bubble");
        bubble.hidden = false;
        bubble.textContent = text;
        bubble.style.left = gesture.element.style.left;
    }

    async _onPointerUp(event) {
        const gesture = this._gesture;
        if (!gesture || event.pointerId !== gesture.pointerId) {
            return;
        }
        this._gesture = null;

        if (gesture.mode === "create") {
            if (!gesture.moved) {
                this._createBlockAt(gesture.day, this._minuteAt(event, gesture.rect));
            }
            return;
        }

        if (!gesture.moved || !gesture.result) {
            // A tap on a block selects it for editing.
            this._select({ day: gesture.day, index: gesture.index });
            return;
        }

        const block = this._plan.days[gesture.day][gesture.index];
        block.start = gesture.result.start;
        block.end = gesture.result.end;
        this._selection = { day: gesture.day, index: gesture.index };
        this._render();
        await this._saveDays([gesture.day]);
    }

    _cancelGesture() {
        // The browser took over (e.g. vertical scrolling). Undo any preview.
        if (this._gesture) {
            this._gesture = null;
            this._render();
        }
    }

    async _createBlockAt(day, minute) {
        const step = this._step;
        const blocks = this._plan.days[day];
        const start = clamp(Math.floor(minute / step) * step, 0, MINUTES_PER_DAY - step);
        const next = blocks.find((block) => block.start >= start + 1);
        const limit = next ? next.start : MINUTES_PER_DAY;
        const end = Math.min(start + NEW_BLOCK_MINUTES, limit);
        const insideOther = blocks.some((block) => start < block.end && block.start < start + step);
        if (end - start < step || insideOther) {
            return;
        }

        blocks.push({ start, end, value: this._newBlockValue() });
        blocks.sort((first, second) => first.start - second.start);
        this._selection = { day, index: blocks.findIndex((block) => block.start === start) };
        this._showCopy = false;
        this._render();
        await this._saveDays([day]);
    }

    _select(selection) {
        this._selection = selection;
        this._showCopy = false;
        this._copyTargets = new Set();
        this._error = "";
        this._render();
    }

    _selectedValue() {
        if (this._selection.isDefault) {
            return this._plan.default_value;
        }
        return this._plan.days[this._selection.day][this._selection.index].value;
    }

    _setSelectedValue(value) {
        this._lastValue = value;
        if (this._selection.isDefault) {
            this._plan.default_value = value;
            this._render();
            this._saveLater(() => this._save({ default_value: value }));
            return;
        }
        const { day } = this._selection;
        this._plan.days[day][this._selection.index].value = value;
        this._render();
        this._saveLater(() => this._saveDays([day]));
    }

    _stepValue(direction) {
        const { min, max, step } = this._stateObj.attributes;
        const current = this._selectedValue();
        const base = current === null || current === undefined ? this._newBlockValue() : current;
        const next = clamp(base + direction * step, min, max);
        this._setSelectedValue(Number(next.toFixed(decimalsOf(step))));
    }

    async _onAction(event, element) {
        event.stopPropagation();
        const action = element.dataset.action;
        switch (action) {
            case "select-default":
                this._select({ isDefault: true });
                break;
            case "close":
                this._select(null);
                break;
            case "value-up":
                this._stepValue(1);
                break;
            case "value-down":
                this._stepValue(-1);
                break;
            case "value-option":
                this._setSelectedValue(element.dataset.option);
                break;
            case "value-bool":
                this._setSelectedValue(element.dataset.option === "on");
                break;
            case "clear-default":
                // A value tapped just before must not come back later.
                this._cancelPendingSave();
                this._plan.default_value = null;
                this._render();
                await this._save({ default_value: null });
                break;
            case "delete": {
                const { day, index } = this._selection;
                this._plan.days[day].splice(index, 1);
                this._selection = null;
                this._render();
                await this._saveDays([day]);
                break;
            }
            case "day-menu": {
                const day = element.dataset.day;
                const open = this._selection?.dayMenu && this._selection.day === day;
                // A second tap on the same day closes the menu again.
                this._select(open ? null : { dayMenu: true, day });
                break;
            }
            case "copy-clipboard": {
                const { day } = this._selection;
                const title = this._config.title ?? this._stateObj.attributes.friendly_name ?? "";
                const dayName = translate(this._hass, "days_long")[ALL_DAYS.indexOf(day)];
                writeClipboard({
                    schedule_type: this._scheduleType,
                    blocks: this._blocksAsService(day),
                    label: title ? `${dayName} (${title})` : dayName,
                });
                this._select(null);
                break;
            }
            case "clear-clipboard":
                writeClipboard(null);
                break;
            case "paste-day": {
                const clip = this._clipboard();
                const day = element.dataset.day;
                if (!this._clipboardFits(clip)) {
                    break;
                }
                this._plan.days[day] = clip.blocks.map((block) => ({
                    start: parseTime(block.from),
                    end: parseTime(block.to),
                    value: block.value,
                }));
                this._select(null);
                await this._saveDays([day]);
                break;
            }
            case "clear-day": {
                const { day } = this._selection;
                this._plan.days[day] = [];
                this._render();
                await this._saveDays([day]);
                break;
            }
            case "toggle-copy": {
                const target = element.dataset.day;
                if (this._copyTargets.has(target)) {
                    this._copyTargets.delete(target);
                } else {
                    this._copyTargets.add(target);
                }
                this._render();
                break;
            }
            case "apply-copy": {
                const source = this._plan.days[this._selection.day];
                const targets = [...this._copyTargets];
                for (const target of targets) {
                    this._plan.days[target] = source.map((block) => ({ ...block }));
                }
                this._showCopy = false;
                this._copyTargets = new Set();
                this._render();
                await this._saveDays(targets);
                break;
            }
            default:
                break;
        }
    }

    /** Typed number: accept comma or dot, snap to the step, keep in range. */
    _onValueInput(input) {
        if (!this._selection) {
            return;
        }
        const { min, max, step } = this._stateObj.attributes;
        const number = Number(String(input.value).trim().replace(",", "."));
        if (input.value.trim() === "" || !Number.isFinite(number)) {
            // Not a number: show the stored value again.
            this._render();
            return;
        }
        const snapped = min + Math.round((number - min) / step) * step;
        const value = clamp(snapped, min, max);
        this._setSelectedValue(Number(value.toFixed(decimalsOf(step))));
    }

    /** True while the user types into a field of the editor. */
    _isTyping() {
        const active = this.shadowRoot?.activeElement;
        return Boolean(active && active.tagName === "INPUT");
    }

    async _onTimeInput(input) {
        if (!this._selection || this._selection.isDefault || !input.value) {
            // Apply state updates that were held back while typing.
            this._loadPlanFromState();
            this._renderIfChanged();
            return;
        }
        const t = (key) => translate(this._hass, key);
        const { day, index } = this._selection;
        const block = this._plan.days[day][index];
        let start = block.start;
        let end = block.end;

        if (input.dataset.field === "start") {
            start = parseTime(input.value);
        } else {
            end = parseTime(input.value);
            // A time input cannot show 24:00, so 00:00 as end means midnight.
            if (end === 0) {
                end = MINUTES_PER_DAY;
            }
        }

        if (start === block.start && end === block.end) {
            this._loadPlanFromState();
            this._renderIfChanged();
            return;
        }

        const range = this._freeRange(day, index);
        if (start >= end) {
            this._error = t("error_order");
        } else if (start < range.min || end > range.max) {
            this._error = t("error_overlap");
        } else {
            this._error = "";
            block.start = start;
            block.end = end;
            this._render();
            await this._saveDays([day]);
            return;
        }
        this._render();
    }
}

// --------------------------------------------------------------------------
// Visual editor for the card configuration
// --------------------------------------------------------------------------

class WeekPlannerCardEditor extends HTMLElement {
    setConfig(config) {
        this._config = { ...config };
        this._render();
    }

    set hass(hass) {
        this._hass = hass;
        this._render();
    }

    _render() {
        if (!this._hass || !this._config) {
            return;
        }
        if (!this._form) {
            this._form = document.createElement("ha-form");
            this._form.computeLabel = (schema) => this._label(schema.name);
            this._form.addEventListener("value-changed", (event) => this._onFormChanged(event.detail.value));
            this.appendChild(this._form);
            // Where the holiday row is switched on, people look here first.
            this._holidayNote = document.createElement("p");
            this._holidayNote.style.cssText = "margin: 12px 0 0; font-size: 0.85em; color: var(--secondary-text-color);";
            this.appendChild(this._holidayNote);
        }
        const calendar = this._hass.states[this._config.entity]?.attributes?.holiday_calendar;
        const calendarName = calendar
            ? (this._hass.states[calendar]?.attributes?.friendly_name || calendar)
            : "";
        const status = calendar
            ? translate(this._hass, "editor_holiday_on").replace("{calendar}", calendarName)
            : translate(this._hass, "editor_holiday_off");
        this._holidayNote.textContent = `${status} ${translate(this._hass, "editor_holiday_where")}`;
        this._form.hass = this._hass;
        this._form.data = this._formData();
        this._form.schema = [
            { name: "entity", required: true, selector: { entity: { filter: { integration: DOMAIN } } } },
            { name: "title", selector: { text: {} } },
            { name: "step_minutes", selector: { number: { min: 5, max: 60, step: 5, mode: "box" } } },
            ...this._labelKeys().map((key) => ({ name: `${LABEL_FIELD}${key}`, selector: { text: {} } })),
            ...this._colorKeys().map((key) => ({ name: `${COLOR_FIELD}${key}`, selector: { color_rgb: {} } })),
        ];
    }

    /** On/off plans can name their two states, e.g. "Comfort" and "Eco". */
    _labelKeys() {
        const attributes = this._hass.states[this._config.entity]?.attributes || {};
        return attributes.schedule_type === "bool" ? ["on", "off"] : [];
    }

    /**
     * Keys that get an own color: "on"/"off" for on/off plans, the option
     * names for selection plans. Number plans use a fixed blue-to-red scale.
     */
    _colorKeys() {
        const attributes = this._hass.states[this._config.entity]?.attributes || {};
        if (attributes.schedule_type === "bool") {
            return ["on", "off"];
        }
        if (attributes.schedule_type === "select") {
            return attributes.options || [];
        }
        return [];
    }

    /** The picker needs a start color, without one it would show black. */
    _pickerDefault(key, index) {
        if (key in BOOL_PICKER_COLORS && this._colorKeys()[0] === "on") {
            return hexToRgb(BOOL_PICKER_COLORS[key]);
        }
        return hexToRgb(OPTION_COLORS[index % OPTION_COLORS.length]);
    }

    _label(name) {
        if (name.startsWith(LABEL_FIELD)) {
            const key = name.slice(LABEL_FIELD.length);
            return translate(this._hass, "editor_label").replace("{state}", translate(this._hass, key));
        }
        if (name.startsWith(COLOR_FIELD)) {
            const key = name.slice(COLOR_FIELD.length);
            const text = key === "on" || key === "off" ? translate(this._hass, key) : key;
            return `${translate(this._hass, "editor_color")}: ${text}`;
        }
        return translate(this._hass, `editor_${name === "step_minutes" ? "step" : name}`);
    }

    /** Flat form data: the colors appear as single fields. */
    _formData() {
        const data = { ...this._config };
        delete data.colors;
        delete data.labels;
        this._labelKeys().forEach((key) => {
            data[`${LABEL_FIELD}${key}`] = this._config.labels?.[key] ?? "";
        });
        this._colorKeys().forEach((key, index) => {
            data[`${COLOR_FIELD}${key}`] = this._config.colors?.[key] ?? this._pickerDefault(key, index);
        });
        return data;
    }

    /** Back from flat form data to the config, keeping only changed colors. */
    _onFormChanged(value) {
        const config = {};
        const colors = { ...(this._config.colors || {}) };
        const labels = {};
        const keys = this._colorKeys();
        for (const [name, fieldValue] of Object.entries(value)) {
            if (name.startsWith(LABEL_FIELD)) {
                const text = String(fieldValue ?? "").trim();
                if (text) {
                    labels[name.slice(LABEL_FIELD.length)] = text;
                }
                continue;
            }
            if (!name.startsWith(COLOR_FIELD)) {
                config[name] = fieldValue;
                continue;
            }
            const key = name.slice(COLOR_FIELD.length);
            const preset = this._pickerDefault(key, keys.indexOf(key));
            if (JSON.stringify(fieldValue) === JSON.stringify(preset) && !(key in colors)) {
                continue;
            }
            colors[key] = fieldValue;
        }
        if (Object.keys(labels).length) {
            config.labels = labels;
        }
        if (Object.keys(colors).length) {
            config.colors = colors;
        }
        this._config = config;
        this.dispatchEvent(new CustomEvent("config-changed", {
            detail: { config: this._config },
            bubbles: true,
            composed: true,
        }));
    }
}

// --------------------------------------------------------------------------
// Styles
// --------------------------------------------------------------------------

const STYLE = `
<style>
    :host {
        --wp-track-height: 30px;
        --wp-radius: 6px;
        --wp-block-radius: 3px;
    }
    ha-card {
        display: block;
        padding: 12px 16px 16px;
        user-select: none;
        -webkit-user-select: none;
    }
    .content {
        position: relative;
    }
    .header {
        display: flex;
        flex-direction: column;
        gap: 2px;
        margin-bottom: 8px;
    }
    .title {
        font-size: 1.2em;
        font-weight: 500;
    }
    .status {
        display: flex;
        flex-wrap: wrap;
        gap: 0 12px;
        font-size: 0.85em;
        color: var(--secondary-text-color);
    }
    .current {
        color: var(--primary-text-color);
        font-weight: 500;
    }
    .default-value {
        display: flex;
        align-items: center;
        gap: 8px;
        width: 100%;
        margin-bottom: 8px;
        padding: 8px 10px;
        border: 1px solid var(--divider-color);
        border-radius: var(--wp-radius);
        background: none;
        color: var(--primary-text-color);
        font: inherit;
        text-align: left;
        cursor: pointer;
    }
    .default-value.selected {
        border-color: var(--primary-color);
    }
    .swatch {
        width: 14px;
        height: 14px;
        border-radius: 50%;
        flex: none;
    }
    .row {
        display: flex;
        align-items: center;
        gap: 8px;
        margin: 6px 0;
    }
    .label {
        width: 2.4em;
        flex: none;
        font-size: 0.9em;
        color: var(--secondary-text-color);
    }
    /* Day names are buttons: a tap opens the actions for the whole day. */
    button.day-button {
        min-height: 0;
        height: var(--wp-track-height);
        padding: 0 2px;
        border: none;
        border-radius: var(--wp-radius);
        background: none;
        text-align: left;
        text-decoration: underline dotted;
        text-underline-offset: 3px;
    }
    .clipboard {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        margin-bottom: 8px;
        padding: 6px 4px 6px 10px;
        border: 1px dashed var(--primary-color);
        border-radius: var(--wp-radius);
        font-size: 0.85em;
    }
    .clipboard.unfit {
        border-color: var(--divider-color);
        color: var(--secondary-text-color);
    }
    .clipboard-detail {
        color: var(--secondary-text-color);
    }
    .clipboard-detail svg {
        vertical-align: middle;
    }
    .paste-spacer {
        width: 32px;
        flex: none;
    }
    button.icon.paste {
        flex: none;
        color: var(--primary-color);
    }
    button.day-button.selected {
        background: var(--secondary-background-color);
        color: var(--primary-text-color);
    }
    .section-label {
        margin-bottom: 6px;
        font-size: 0.85em;
        color: var(--secondary-text-color);
    }
    /* The holiday row is set apart a little from the weekdays. */
    .row.holiday-row {
        margin-top: 12px;
    }
    .label.today {
        color: var(--primary-color);
        font-weight: 600;
    }
    .scale {
        margin: 0;
    }
    .scale-track {
        position: relative;
        flex: 1;
        height: 1.2em;
        font-size: 0.75em;
        color: var(--secondary-text-color);
    }
    .scale-track span {
        position: absolute;
        transform: translateX(-50%);
    }
    .scale-track span:first-child {
        transform: none;
    }
    .scale-track span:last-child {
        transform: translateX(-100%);
    }
    .track {
        position: relative;
        flex: 1;
        height: var(--wp-track-height);
        border-radius: var(--wp-radius);
        background-color: var(--secondary-background-color);
        /* Thin lines every 3 hours. */
        background-image: repeating-linear-gradient(
            to right,
            transparent 0,
            transparent calc(12.5% - 1px),
            var(--divider-color) calc(12.5% - 1px),
            var(--divider-color) 12.5%
        );
        /* Vertical scrolling stays possible on empty parts of the bar. */
        touch-action: pan-y;
        cursor: copy;
    }
    .block {
        position: absolute;
        top: 0;
        bottom: 0;
        min-width: 3px;
        border-radius: var(--wp-block-radius);
        box-sizing: border-box;
        display: flex;
        align-items: center;
        justify-content: center;
        overflow: visible;
        touch-action: none;
        cursor: grab;
    }
    .block.selected {
        outline: 2px solid var(--primary-text-color);
        outline-offset: 0;
        z-index: 2;
    }
    .block-label {
        color: #fff;
        font-size: 0.75em;
        font-weight: 500;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: clip;
        padding: 0 2px;
        pointer-events: none;
        text-shadow: 0 0 2px rgba(0, 0, 0, 0.6);
    }
    /* Small round grips centered on the ends of the selected block. The
       visible dot is small, the touch area around it (::before) is larger
       and reaches mostly outwards, so short blocks can still be moved. */
    .handle {
        position: absolute;
        top: 50%;
        width: 14px;
        height: 14px;
        margin-top: -7px;
        border-radius: 50%;
        background: var(--card-background-color, #fff);
        border: 2px solid var(--primary-text-color);
        box-sizing: border-box;
        cursor: ew-resize;
        touch-action: none;
        z-index: 3;
    }
    .handle::before {
        content: "";
        position: absolute;
        top: -12px;
        bottom: -12px;
    }
    .handle.start {
        left: -7px;
    }
    .handle.start::before {
        left: -14px;
        right: -2px;
    }
    .handle.end {
        right: -7px;
    }
    .handle.end::before {
        left: -2px;
        right: -14px;
    }
    /* Short blocks: grips sit fully outside, the block stays grabbable. */
    .block.narrow .handle.start {
        left: -16px;
    }
    .block.narrow .handle.end {
        right: -16px;
    }
    .now-line {
        position: absolute;
        top: -3px;
        bottom: -3px;
        width: 2px;
        margin-left: -1px;
        background: var(--error-color, #db4437);
        pointer-events: none;
        z-index: 4;
    }
    .bubble {
        position: absolute;
        bottom: calc(100% + 6px);
        padding: 2px 6px;
        border-radius: 4px;
        background: var(--primary-text-color);
        color: var(--card-background-color, #fff);
        font-size: 0.8em;
        white-space: nowrap;
        pointer-events: none;
        z-index: 5;
    }
    /* Floats over the other days, placed by _placeEditor(). */
    .editor {
        position: absolute;
        left: -4px;
        right: -4px;
        z-index: 10;
        visibility: hidden;
        padding: 12px;
        border: 1px solid var(--divider-color);
        border-radius: var(--wp-radius);
        background: var(--card-background-color, #fff);
        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.25);
    }
    .editor-title {
        display: flex;
        align-items: center;
        justify-content: space-between;
        font-weight: 500;
        margin: -4px -4px 6px 0;
    }
    button.icon {
        min-height: 0;
        width: 32px;
        height: 32px;
        padding: 0;
        border: none;
        background: none;
        font-size: 1.1em;
        color: var(--secondary-text-color);
    }
    .times {
        display: flex;
        gap: 12px;
        flex-wrap: wrap;
        margin-bottom: 8px;
    }
    .times label {
        display: flex;
        align-items: center;
        gap: 6px;
        font-size: 0.85em;
        color: var(--secondary-text-color);
    }
    input[type="time"] {
        font: inherit;
        font-size: 1em;
        padding: 4px 6px;
        border: 1px solid var(--divider-color);
        border-radius: var(--wp-radius);
        background: var(--card-background-color);
        color: var(--primary-text-color);
    }
    .value-control {
        display: flex;
        align-items: center;
        gap: 16px;
        margin-bottom: 8px;
    }
    .value-input {
        display: flex;
        align-items: baseline;
        gap: 4px;
        font-size: 1.3em;
        font-weight: 500;
    }
    .value-input input {
        width: 4.5em;
        font: inherit;
        text-align: center;
        padding: 4px 6px;
        border: 1px solid var(--divider-color);
        border-radius: var(--wp-radius);
        background: var(--card-background-color);
        color: var(--primary-text-color);
    }
    .range {
        margin: -6px 0 10px;
        font-size: 0.8em;
        color: var(--secondary-text-color);
    }
    button {
        font: inherit;
        padding: 8px 12px;
        min-height: 36px;
        border: 1px solid var(--divider-color);
        border-radius: var(--wp-radius);
        background: var(--card-background-color);
        color: var(--primary-text-color);
        cursor: pointer;
    }
    button:disabled {
        opacity: 0.5;
        cursor: default;
    }
    button.round {
        width: 44px;
        height: 44px;
        padding: 0;
        border-radius: 50%;
        font-size: 1.4em;
    }
    button.danger {
        color: var(--error-color, #db4437);
    }
    .options,
    .chips,
    .actions {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-bottom: 8px;
    }
    .actions {
        margin-bottom: 0;
    }
    button.option.active {
        background: var(--option-color);
        border-color: var(--option-color);
        color: #fff;
    }
    button.chip.active {
        background: var(--primary-color);
        border-color: var(--primary-color);
        color: var(--text-primary-color, #fff);
    }
    .copy {
        margin-top: 10px;
    }
    .default-help {
        margin: -2px 0 10px;
        font-size: 0.8em;
        color: var(--secondary-text-color);
    }
    .hint {
        margin-top: 10px;
        font-size: 0.8em;
        color: var(--secondary-text-color);
    }
    .error,
    .warning {
        margin-top: 10px;
        padding: 8px 10px;
        border-radius: var(--wp-radius);
        background: var(--error-color, #db4437);
        color: #fff;
    }
</style>`;

// --------------------------------------------------------------------------
// Registration
// --------------------------------------------------------------------------

if (!customElements.get(CARD_TAG)) {
    customElements.define(CARD_TAG, WeekPlannerCard);
}
if (!customElements.get(EDITOR_TAG)) {
    customElements.define(EDITOR_TAG, WeekPlannerCardEditor);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === CARD_TAG)) {
    window.customCards.push({
        type: CARD_TAG,
        name: "Week Planner",
        description: "Edit a Week Planner schedule with draggable bars per weekday.",
        preview: false,
        documentationURL: "https://github.com/Manasat1997/ha-week-planner",
    });
}
