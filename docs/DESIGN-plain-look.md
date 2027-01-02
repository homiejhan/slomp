# The plain look: design

**Request (Jan 2, 2027):** "Let's unslopify a lot of the design. It seems that there's a lot of patterns that can kind
of be detected as slop, such as the use of emojis, the consistent Claude-formatted side-by-side icons. [...] The
general functionality should still be the same of the website, and the main goals should still remain the same, but we
should change what the interface looks like."

This replaces the look of [DESIGN-ui-refresh.md](DESIGN-ui-refresh.md) (Oct 7 and Nov 16, 2026). What that document
says about what a card shows at face value, the dropdowns and the words still holds.

## What read as machine-made

The page had no emoji characters left: since Nov 16 it drew its own pictures. Those are what read as emoji. It held
30 two-tone pictures (one per category, kind of place and state of the page), 15 line icons, a check seal and four
more small drawings in its own markup (a pin and a magnifier in the two fields, a chevron, a card), and nearly every
label had one at its left: the tabs, the chips under them, a card's last line, the facts in the details, the three
tiles on the welcome.

Counted in the page's own file (`backend/slomp/static/index.html`), before and after:

| Pattern | Before | After |
|---|---|---|
| Pictographs and arrows used as icons (✓, ↗, ←) | 7 | 0 |
| Drawn icons and pictures, as the file defines and draws them | 53 | 1, the logo |
| Gradients (the plum buttons, tabs and badges, the glow behind the header, shimmering placeholders) | 9 | 0 |
| Pill shapes | 24 | 0 |
| Corners rounded 10 px or more | 19 | 0 |
| Blurred shadows | 16 | 0 |
| Things that lift or grow under the pointer | 5 | 0 |
| Kinds of element that slide in, one after another | 15 | 0 |
| Purple, violet and plum colors | 26 | 0 |
| Tiles tinted a hue per category | 14 | 0 |
| Centered blocks of text | 6 | 0 |
| Rounded display font | 1 | 0 |

The request pointed at a GitHub repository called "unslop". It was not read: several projects carry that name, and
the session that did this work could not attach a repository outside this one. The list above is the kind of thing
such detectors say they check. The counts are made by the tests (below), which also keep them where they are.

## The look: a store circular

Slomp lists prices, stores and dates. The printed thing that does the same is a store's weekly circular, and its
shelf tags. The page takes its look from them.

- **Black on white, and one color.** The page is white paper and near-black ink (`#151515`), with gray (`#5e5e5e`)
  for what matters less and hairline rules between things. The one color is a shelf tag's yellow (`#ffd60a`), kept
  for what a deal saves: the tag in the corner of its picture. It also fills the logo's drop, counts the deals on
  your card and rings the tour's step. Red (`#b3261e`) is for a deal that ends today and for what went wrong.
  Nothing else is colored. The dark theme turns paper and ink around; picture tiles and tags stay as they are,
  because product cut-outs are on white.
- **One typeface, chosen.** Libre Franklin, a revival of Franklin Gothic, the face American newspapers set their
  ads in. All weights are one 30 KB file (`libre-franklin.woff2`) that ships with the site, under the SIL Open Font
  License (`libre-franklin-OFL.txt`, which travels with it). The page loads nothing from anyone else's server, as
  before. Until the file arrives the text shows in Helvetica or Arial. Prices are heavy (800) with figures of equal
  width; names are regular; there is no second face except the monospace a code is set in.
- **Square, flat, still.** Corners are square, 2 px on the things you type in or press. There are no shadows: where a
  line is wanted, it is a line. Nothing lifts under the pointer; a deal's name underlines. A search's results and a
  tab's deals fade in once, together, in a fifth of a second; nothing slides, and nothing takes turns. With "reduce
  motion" set, nothing fades either.
- **Words where the icons were.**

| Was | Is |
|---|---|
| A picture tile per category, in 14 tints | A checklist: a box and a word, two rows of seven (three columns on a phone) |
| Tabs in a pill bar, each with an icon and a count in a bubble | Words on a rule, the chosen one underlined, the count beside it |
| Chips with a pin, a calendar, a shop ("Within 25 mi of Austin") | One line of words: "Within 25 mi of Austin · Next 7 days · Ads from Kyle" |
| A clock before "Ends Sat", a calendar before "Every Tue" | The words alone; "Ends today" in red |
| A green check seal after a company's name, and "✓ Checked" | "· confirmed" after the name, and "Price checked" |
| Regular deals as cards, each with a picture of its kind of place | A list, two columns wide, ruled between rows: the company's logo, or its initials where Slomp knows none |
| A deal with no photo: its category's picture on a tinted disc | Its tile says whose deal it is, in type |
| Facts in the details as chips with icons | A line: "1.2 mi away · Ends Tue, Jan 5 · Rewards price" |
| A chevron on each dropdown | A plus, and a minus once it is open |
| "↗" after a link's words, "×" to close, "✓ On your card" | The words: "Close", "Take off your card". On a deal, + adds it and × takes it off |
| Three picture tiles on the welcome (Store ads, Regulars, Online) | One sentence saying what a search finds |
| The home page's deals: arrows, a pause icon, dots | "Previous", "Next", "Pause"; a bar per three deals, which fills as before |
| Empty and failed states: a picture in a tinted circle, in a dashed box | What happened and what to do, in words, with the same buttons |
| A warning picture on a notice | "Note:" |
| Eight shimmering cards while a search loads | The line that says it is loading, with a small turning circle |

- **The logo** keeps its shape: "slomp" in rounded strokes, its "o" a drop with a price tag's hole. The drop is now
  the tag's yellow with the letters' ink around it, where it was a plum gradient. The browser-tab icon is the drop.
  `docs/logo/` has the files redrawn: the logo for light and dark backgrounds, the drop alone, and an app icon (the
  drop in ink on yellow), with PNG copies.
- **The card's picture** ([DESIGN-share-card.md](DESIGN-share-card.md)) is drawn the same way: black on white, the
  logo and "My deals" over a heavy rule, a hairline between deals, the tag in yellow, a deal with no picture named
  in type.

## What did not change

Everything the page does, and every word of what a deal says. The script's hooks are the same (`#chips .cat`,
`[data-tab]`, `[data-ind]`, `[data-day]`, `[data-add]`, `[data-card-toggle]`, `[data-store]`, `[data-copy]`,
`[data-tour]`, `[data-tgo]`, `[data-tdot]`, `[data-tpause]`, `#sort`, `#more`, `#retry`), and so are the tour's
targets and the marker the site build inserts `engine.js` before. `engine.js` and the data are untouched. A card kept
in the browser from before still draws (its `icon` and `hue` are ignored).

Two earlier requests meet this one. Nov 16 asked for simple pictures in place of the emoji, and for things to fade
in. The pictures are what this request names, so they are gone. The fade stays, as one quick fade of what a search
brings.

The site build writes two more files beside the page: the typeface and its license. `slomp serve` hands out the
typeface at `/libre-franklin.woff2`.

## How it's checked

- **Behaviour, the same on the old page and the new.** 44 checks drive the page by its hooks, never by its looks:
  the categories, the city picker, a search, each tab, a category and a day under a tab, the sort, Show more,
  keywords and clearing them, a picture that fails to load, details of each kind with their dropdowns and links, a
  sale's code, a store's page and back, the card (adding, taking off, the count, the picture at 1,080 px, saving,
  removing, clearing), the tour's six steps, a first visit, the home page's deals (Next, Previous, a bar, Pause), a
  popular city, nothing found and the wider search, a search that fails, and a phone's width. The page as it was on
  main passes all 44, and so does the new one, with no page errors.
- **Looked at** on a local stand-in for the published site, with sample deals in the shapes `engine.js` answers in:
  every tab, each kind of details, the card, the tour, empty, failed and loading, keywords, a city whose ads come
  from a neighbour, the city list and the form's message, at 1280 px; the main ones at a 390 px phone and in the dark
  theme. 40 screens, no page errors.
- **Keyboard and contrast.** Every kind of control shows a 2 px ring when the keyboard reaches it. Ink on paper is
  18.3 to 1, gray on paper 6.5, red on paper 6.5, a tag's words on yellow 12.9, a field's edge 3.4; in the dark theme
  16.0, 7.6, 8.4, 12.9 and 4.5.
- **Motion.** After a search three things fade (the tabs, the tab's panel, the line under it), after a tab one, after
  a category or a day none. A hovered card has no transform and no transition.
- **Tests** (`tests/test_page_look.py`) count the patterns in the page's file: no pictographs, one drawing, no
  gradient, no blurred shadow, corners of 2 px only, three strong colors (the yellow and the two reds), no purple,
  no hover transform, two animations (the fade and the turning circle), and the typeface with its preload. Each of
  the five fails on the page as it was. `tests/test_site.py` checks that the site carries every file the page names
  and that the server hands out the typeface.
