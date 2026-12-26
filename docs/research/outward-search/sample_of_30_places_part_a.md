# Test of the place-by-place method: places 1 to 15 of a random sample of 30 independent bars, cafes and restaurants within 2 miles of downtown Austin

Research notes, gathered 2026-12-25 and 26 for Slomp (a Texas deals website). This is the researcher's own final report; lines about the research session's own files and network settings are left out. Read its first lines for how far each fact can be trusted: most facts marked as search extracts were not read on the page itself, because the session's network could not open those hosts. The coordinator's cross-checks and corrections are in slomp_context_and_measurements.md, which wins where the two disagree.

---

1. Medici Roasting | C | 2 | Shopify (pickup ordering on mediciroasting.square.site) | yes | Nothing found. https://mediciroasting.com/pages/south-lamar gives only hours ("Mon-Sun 7am-7pm") and address; the one linked events page, https://mediciroasting.com/pages/events, lists a single dated event ("Medici Roasting 20th Anniversary", "Thursday, September 10, 2026").
2. Hot L Coffee | E | 0 (1 tried) | not seen | unknown | Moved, then bot block: https://carpenterhotel.com/ 301-redirects to https://www.bunkhousehotels.com/carpenter-hotel/, which returns HTTP 403 "Access Denied" (an edge block page citing errors.edgesuite.net). robots.txt on that host returns the same 403.
3. Half Step | B | 3 | custom static site (Astro markup; Toast loyalty sign-up, Tripleseat), none of the listed builders | yes | Happy hour with days but no offer: "Happy Hour Mon–Fri until 7 PM" and "Happy hour, Monday to Friday" / "Every weekday from open until 7 PM. Come early, grab a spot on the patio, stay for the music." — https://www.halfstepbar.com/ (the given address redirects to www). /menu shows only regular prices and /events has no deal. The home page also has a loyalty line: "Points on every tab, double points Monday through Wednesday before 8 PM, and $5 off just for joining. Good at every Pouring with Heart bar."
4. Drinks Lounge | C | 3 | Wix | yes (home page only) | Nothing found. Home page says only "Everyday 2pm-2am"; https://www.drinkslounge.bar/event-list lists one-off dated events ("Sad Songs Only Karaoke" Sat, Dec 26; "No Cover NYE!"; "12th Annual Bowie Birthday Bash!") and https://www.drinkslounge.bar/events has no event text in its HTML.
5. Juliet Italian Kitchen | E | 0 (1 tried) | not seen (Cloudflare in front) | unknown | Bot check: https://www.juliet-austin.com/ and its robots.txt both return HTTP 403 with a Cloudflare challenge page ("Just a moment...", "Enable JavaScript and cookies to continue").
6. Nasha | A | 3 | SpotHopper (pickup on Toast, delivery on order.online, Favor) | no | "Our lunch special Thali is available only from Monday to Friday 11 AM to 2 PM. $1 fees will be charged for To Go orders", followed by "Veggie Thali $15.00", "Paneer Thali $16.00", "Shrimp Thali $17.00", "Tofu Thali $16.00", "Chicken Thali $16.00", "Lamb Thali $17.00" — https://downtown.nashaindia.com/austin-east-7th-nasha-food-menu (in the "Lunch Thali" tab). This is a weekday lunch special, not a discount. The site itself states no happy hour: the home page only quotes a Yelp review ("great Happy our deals"), and the drink menu page shows regular prices.
7. Vaquero Taquero | C | 1 | Squarespace (ordering link to toasttab.com) | yes | Nothing found. The home page has about 15 lines of text ("Tacos. Comunidad. Cultura.") and no happy hour, specials, events or menu link. robots.txt names AI agents (anthropic-ai, ClaudeBot, GPTBot, CCBot, Google-Extended and others) but in one group with *, with path-level Disallows only (/config, /search, /account, /api/), so the home page was read.
8. Café Crème | A | 2 | custom React single-page app behind Cloudflare, not a listed builder (a "/__l5e/" script and "lovp_" project id suggest Lovable; my inference) | yes | "Yes, our Downtown location features a full cocktail menu in addition to our coffee and crepe offerings. Happy Hour Specials: $7 Signature Cocktails Every Day from 4:00 PM to 6:00 PM." — https://cafecremeaustin.com/locations/downtown. That sentence is in the page's FAQPage JSON-LD; the visible body is an empty JavaScript shell. Second page https://cafecremeaustin.com/happy-hour-austin (path taken from an inline script's route list, not an anchor link): meta description "Daily happy hour at Café Crème Downtown: $7 craft cocktails and espresso martinis, 4–6 PM, 710 W Cesar Chavez."
9. Lin Asian Bar + Dim Sum | C | 3 (third answered HTTP 410 "Page not found") | WordPress (WPBakery, Yoast; ordering on Toast, reservations on Resy) | yes (WebPage/WebSite only) | Nothing found in text. The home page and https://www.linasianbar.com/main-menu/ give only service hours ("Lunch Menu … Mon-Fri: 11am-2pm", "Dim Sum Brunch Menu … Saturday and Sunday 1030am – 3pm"). The menus exist only as three PDFs ("DOWNLOAD NOW") and PNG images, which I did not open; this would be D if a deal is inside them.
10. The Highball | E | 1 (empty shell) | custom JavaScript single-page app (Alamo Drafthouse; Vite and "Ionic App" markup) | no | Moved, then JavaScript shell: https://thehighball.com/ 301-redirects every path to https://drafthouse.com/austin/theater-bar/south-lamar, whose HTML has only the title "Alamo Drafthouse Cinema" and an empty `<div id="root">`.
11. Gus' Fried Chicken | C | 1 | Webflow (ordering on order.online) | no | Nothing found. The address redirects to https://www.gusfriedchicken.com/locations/austin-texas, which lists hours and a menu without prices. A "Specials" heading is in the HTML but hidden and empty. The only menu link is an anchor on the same page.
12. Uchi | A | 2 | WordPress (Yoast, WP Rocket; reservations on SevenRooms) | yes | "happy hour" / "every day" / "4pm - 6pm" — https://uchi.uchirestaurants.com/location/sushi-austin/, where the given address lands after redirects (www.uchiaustin.com, then uchiaustin.com, then uchi.uchirestaurants.com). The same page's JSON-LD has an Offer "Happy Hour at Uchi Austin": "Daily happy hour featuring select Japanese dishes, sushi, and chef's tasting selections.", Monday to Sunday 16:00–18:00. The offer is on the "happy hour" tab of https://uchi.uchirestaurants.com/location/sushi-austin/menu/, for example "happy hour omakase ‡ nine-course tasting for 2 120", "sake tom kha ‡ salmon, coconut, lime leaf, dill 9.5", "sapporo premium lager 6", "kara kyuri sake, cucumber, thai chili 10", "ozeki nigori cold unfiltered sake 7".
13. 1618 Asian Fusion | A | 2 | WordPress (Divi theme, WP Engine; ordering on Toast) | yes | "Open Daily at 10:00 AM + All Day Dim Sum Brunch + Social Hour Specials Monday-Thursday 4PM – 6PM" — https://1618asianfusion.com/. Then "Social Hour" / "Monday – Thursday · 4 PM – 6 PM" with priced items, for example "Goi Ga: Vietnamese Crunchy Salad (GF, P, Sesame Oil) $8", "Salt & Pepper Salmon (Spicy, GF, D, E) $9", "Piña Fresca $9", "Bottled $6", "Draft $6", "Sho Chiku Bai (8oz Hot Sake) $6", "Bonterra Pinot Gris $6" — https://1618asianfusion.com/social-hour-menu/ (also as Menu JSON-LD). The home page also embeds an undated Instagram caption: "Order through our website and get 20% off with code “1618delivery”, excludes 3rd party and catering 🙌".
14. My Name Is Joe Coffee | E | 0 | not seen | unknown | Error: the address is plain http, which this session cannot fetch (its proxy carries HTTPS only). https://mynameisjoe.com presents a self-signed certificate that expired 9 May 2025, so nothing was read. A client that can use plain http might read it.
15. Pearl Dive Oyster Bar | E | 0 | not seen | unknown | Site gone: https://www.pearldiveoysterbar.com/ and its robots.txt 301-redirect to https://situs-togel-terbaik.com/, an unrelated domain. I did not follow it.

**Tally by class:** A 4 (Nasha, Café Crème, Uchi, 1618 Asian Fusion) · B 1 (Half Step) · C 5 (Medici, Drinks Lounge, Vaquero Taquero, Lin, Gus') · D 0 · E 5 (Hot L, Juliet, Highball, My Name Is Joe, Pearl Dive) · F 0. Of the 10 sites that could be read: A 4, B 1, C 5.

**Tally by platform (site builder):**

| Platform | Count | Places (class) |
|---|---|---|
| WordPress | 3 | Lin (C), Uchi (A), 1618 (A) |
| Shopify | 1 | Medici (C) |
| Wix | 1 | Drinks Lounge (C) |
| Squarespace | 1 | Vaquero Taquero (C) |
| SpotHopper | 1 | Nasha (A) |
| Webflow | 1 | Gus' (C) |
| Custom, no listed builder | 3 | Half Step (B), Café Crème (A), Highball via Drafthouse (E) |
| Not seen | 4 | Hot L, Juliet, My Name Is Joe, Pearl Dive (all E) |

BentoBox and Popmenu were not seen. Ordering and booking add-ons seen: Toast on 5 (Half Step, Nasha, Vaquero Taquero, Lin, 1618), order.online on 2 (Nasha, Gus'), Square on 1 (Medici), SevenRooms on 1 (Uchi), Resy on 1 (Lin), Tripleseat on 1 (Half Step).

**JSON-LD:** yes 8, no 3, unknown 4. In three of the four A sites the deal itself is in JSON-LD (Café Crème, Uchi, 1618). Half Step's JSON-LD description also says "happy hour weekdays until 7 PM".

**Calls you may want to re-bucket**
- **Redirects to another domain:** I followed them rather than recording "moved". Hot L and Highball end up E either way; Uchi becomes A. On a strict reading Uchi is E, giving A 3 and E 6.
- **Nasha:** its A is a weekday lunch special with prices, not a discount.
- **Café Crème:** its A rests on JSON-LD text in an otherwise empty JavaScript shell.
- **Half Step:** B could be A if a loyalty double-points day counts as a deal.
- **Lin:** C, but its menus are PDF and image only.

**How it was read**
- I used curl with its default user agent, one request per page; WebFetch could not resolve any of these hosts in this session, even once allowed.
- The three http addresses (7, 11, 14) were fetched as https.
