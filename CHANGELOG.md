# Changelog

All notable changes to DisplayHive are listed here, newest first. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow [Semantic Versioning](https://semver.org/)
(the current version is in [`VERSION`](VERSION)). Until 1.0, minor versions may still contain breaking changes;
they are called out under **Breaking changes**.

## [Unreleased]

### Added

- **Custom fonts:** admins can upload their own TTF, OTF, WOFF or WOFF2 fonts (up to 10 MB each) under
  Designs → More actions → **Custom Fonts** and pick them in every **Font Family** dropdown (Global Styles and the
  Layout editor's Container Design). Uploads are checked by extension and magic bytes; files are stored under
  `DATA_DIR/fonts` and served at `/fonts/<file>` only while a Font row names them. Fonts travel with selective
  exports and imports (`fonts/` folder in the ZIP, version 14): imports validate every file, skip unsafe or
  duplicate entries and never overwrite existing fonts with skipped rows. Screens cache uploaded fonts for offline
  playback. Only upload fonts you have a licence to use and share — exports include the font files.
- **Stream plugin:** a new field handler plays HLS, DASH, MP4 and WebM from an address, muted unless "Sound on" is
  ticked. For HLS and DASH the screen's Content-Security-Policy now allows `connect-src https:` and `worker-src blob:`.
- **Column width and Nowrap for schedule tables:** every column of a Conference Schedule table or track list can get a
  width in `vw` or `vh`, and can be kept on one line.

### Fixed

- **Words in a countdown or date/time format:** "Day: D" showed "0ay: 0" because every token letter was replaced.
  Text in `[brackets]` or after a `\` is now shown as it is. A format that already puts brackets around tokens needs
  `\[` and `\]` to keep showing them.
- **Previews and screens size text alike:** text without a font size of its own was the browser's 16px, which looked
  several times larger in a small preview than on the screen. It is now `1.48vh` (16px at 1080p; larger on 4K screens
  than before), and the track colour cells of schedule tables are sized in `vh` too.

### Security

- **Security: Python dependencies updated** for known CVEs: Pillow 12.3.0 → 13.0.0, pyasn1 0.6.4 → 0.6.5,
  certifi 2026.7.22 → 2026.11.20.

### Added

- **Schedule Table options that would do nothing are hidden:** *Display Author under Title* needs a Title and a Speaker
  field, *Represent tracks by Color* a Track field.
- **Reorder schedule table columns:** the fields of a *Schedule Table* (and the columns of its track list) are dragged
  into order by a handle, or moved with the arrow keys.
- **Conference Schedule reads Hub v2:** the Pretalx plugin, now called *Conference Schedule* (1.2.0; its handler is
  *Schedule Table*), also reads c3voc "schedule v2" files such as the CCC Hub's `fahrplan.v2.json`, next to Pretalx.
  Ids, rights and existing content are unchanged.
- **Departures field:** a plugin (`displayhive.departures`) with a *Departures* field handler and a *Transitous
  departures* API adapter shows the next departures of a public transport stop from `api.transitous.org`.
- **API sources:** the addresses of JSON APIs that content shows live data from are now a core feature with a page
  of their own (*Admin → Integrations → API Sources*) instead of being part of the Pretalx plugin, so future
  API-driven content (weather, public transport, …) can use them. DisplayHive fetches every source in the
  background (optionally polling), keeps the last good answer and renders the content that uses it again. A plugin
  brings an *API adapter* (`api.apiadapters.add`, `provides.apiadapters` in `plugin.json`) that says what its API
  looks like, plus its field handler (`FieldHandler.api_source_id`); *Generic JSON* works for any address. New
  rights `apisources.page` / `apisources.manage`.
- **A clearer Settings page:** a list of sections at the left (General, Time & screens, Icons, Sign-in, Security) and
  the open one next to it, like the Design editor, instead of one long column of cards. The open section is in the
  address (`/settings?section=icons`). The list is a shared component (`SectionNav`), also used by the Design editor.
- **The admin works better on a phone:** the top bar is two short rows with icons instead of four tall ones, the menu
  opens over the page with its groups unfolding inside it, the long security warning starts folded, the page header
  is compact, filter rows wrap instead of widening the page (Screens, Settings and Logger no longer scroll sideways),
  buttons are finger-sized and the version line no longer covers the page. Lists (Screens, Devices, Content, Users,
  Groups, Layouts, Content types, Designs, Screen groups) are cards on a phone instead of a table with hidden columns,
  dialogs are sheets from the bottom, the content editor shows its preview under the form, tab pages lose the card
  inside the card, the content type's field table and the Layout editor's sidebar stack, and no page is wider than the
  screen any more.
- **Missing media in the screen's debug panel:** the panel lists every picture, video, audio file or stylesheet image
  that could not be loaded, with the name of the content (and container) that asked for it; the status indicator's
  `mim` tooltip and the screen log name them too. A missing smaller copy of an image is no longer reported as missing
  media (the original is used) — and a screen that finds one missing tells the server, which renders it again in the
  background (once per file per hour) and tells the screen to use it.
- **Design editor with a live preview:** the Design dialog now has sections on the left (Basics, Look, Motion, Code),
  the section in the middle and a live preview on the right that shows the design as edited, saved or not, behind a
  made-up sample slide (not taken from your screens) or, from a drop-down, one of the instance's content elements shown
  with its layout, in a ratio of your choice. New socket events `displayhive:admin:cts:preview_design` (needs a Design
  right) and `get_design_preview_samples` (needs the right to see content). The tour walks through the sections.

- **Transitions between scenes:** a Design can animate how a container's content changes when the next scene
  starts, with 27 effects in three classes (light: fade, slide, push, bounce, cover, reveal, parallax, stack, zoom,
  rotate, hinge, skew; medium: wipe, diagonal, split, circle, corner circle, diamond, box; heavy, marked with a
  warning because they can stutter on weak hardware: blinds, flash, flip, cube, blur, glitch), a random pick (per scene
  change or per container, limited to light, to light and medium, or unlimited), a direction, a duration, a start
  order for the containers (one after another, top to bottom, left to right, from the middle, random), an optional
  outro at the end of the old scene, and an option to also animate unchanged containers. The effect can run per
  container or as one effect across the whole slide. A browser that cannot do an effect fades instead.

### Changed

- **Pretalx is an API adapter now:** its schedules are API sources of the kind *Pretalx schedule*; the Pretalx page
  keeps only the display texts and times. On upgrade the tables `pretalx_api_url` / `pretalx_api_cache` become
  `api_source` / `api_cache` (existing content keeps working: same numbers), and whoever held the Pretalx rights also
  gets the API sources rights. Export files carry sources in a block of their own (`export_version` 13); older files
  with Pretalx addresses are still imported. Pretalx plugin 1.1.0.
- **Screens are updated, not reloaded:** saving the active Design, changing a container's design in the Layout editor,
  editing a gradient it uses, deleting it, and changing a screen's rotation or aspect ratio now update the screens in
  place (they get the new content snapshot and device config, a turned screen adapts its Design and content again).
  The reload that remains is for a change of Design HTML that has scripts, and the explicit Reload buttons.
- **Design dialog: nothing is stored before Save.** The Global Styles and the gradients applied to a design used to be
  saved (and pushed to the live screens) with every change in the dialog; they are now part of Update/Save like every
  other field, and the live preview shows them before that. The socket events `save_design_global_styles` and
  `set_design_gradients` are gone; `update_design` takes `global_styles` and `gradient_ids`.
- **iFrame field:** only absolute `http(s)` addresses of other sites; DisplayHive's own address (`PUBLIC_URL`),
  loopback addresses and relative paths are refused, and the frame is sandboxed and sends no referrer.
- **Session expiry warning:** five minutes before a login ends, the admin shows a countdown with **Extend session**
  (`POST /admin/api/auth/refresh`) instead of signing out without notice. Extending is always a click, never automatic.
- **Screen log:** an identical line repeated by a screen is counted in one row (`×N` on the Logger page) instead of
  stored again.
- **Field handlers and Pretalx are plugins.** Every field handler (short text, image, icon, countdown, …) is a
  plugin of its own in `plugins/`, with its rendering, its editor and its screen code together; Pretalx is a
  plugin that brings its page, its poller, its rights and its tables. The core no longer knows any handler by
  name. Plugins are loaded **while the server runs** (switch on/off, install, update and remove without a
  restart) from the new **Plugins** page, which also installs from a ZIP file, a link with a SHA-256 checksum or a
  catalog (`PLUGIN_CATALOG_URL`), counts the unloaded versions that still sit in memory and offers a restart.
  Bundled plugins can be switched off but not removed. The rendered HTML of every handler is unchanged (pinned
  by a golden test). A field whose handler is not available now renders empty instead of passing its raw stored
  value on. New rights `plugins.page` and `plugins.manage`; `flask dh plugins …`; plugin data (Pretalx addresses
  and settings) goes along in export and import when ticked (export file version 12). Container default content
  now uses the same editor as content fields (an image default can also pick a random image by tag). See
  [Plugins](docs/user/plugins.md) and the [developer guide](docs/developer/plugins.md).
- **Upgrading from a version where Pretalx was part of the core:** the Pretalx plugin switches itself on if you
  had addresses; its rights `pretalx.page` / `pretalx.manage` are renamed to `displayhive.pretalx.page` /
  `displayhive.pretalx.manage` with their group assignments intact. Migration `a7c3e5f1b9d2` adds the `plugin` table.

### Fixed

- **Animated backgrounds follow the window.** The effects draw into a canvas that kept the size it had when it was
  created, so maximising or restoring the browser window left it too small or cut off. The screen, the Effect panel
  and the Design editor's preview now build the effect again (same settings) once the area has settled on a new size.
- **Security: markup injection through an icon colour.** The colour of an Icon field is put into the icon's SVG by the
  screen; a value with quotes or brackets could add an event handler there. Only plain CSS colours (hex, names,
  `rgb()`/`hsl()`) are accepted now, on the server, on the screen and in the admin preview.
- **Security: the screen's debug panel showed titles and names as markup.** A content title, container name or design
  name with HTML in it ran on the screen page (the panel is in the page even when it is hidden). They are shown as text.
- **Security: a Pretalx track colour could add CSS properties** to the table; only plain CSS colours are used.
- **"Last seen" of a screen was wrong on servers that do not run in UTC.** Disconnecting a screen wrote the server's local time into
  `Screen.lastseen`, everything else (and the display of it) reads UTC; the Telegram alert text now says its time in UTC.
  All code now takes its time from `application/core/timeutil.py` (`utcnow()`, `utcnow_naive()`), and a test fails on
  `datetime.now()` without a zone.
- **Stored content no longer goes stale when what its rendering depends on changes.** Content is stored rendered, so an icon
  colour taken from the Design's palette, or the pool of a random image by tag, stayed as it was when the palette or the
  media changed. Field handlers now declare what they depend on (`depends_on`, `'design'` / `'media'`); saving the active
  Design, making another the default, uploading, tagging or deleting media re-renders the content that uses such a handler
  and pushes it to the screens (bursts are coalesced), and an import renders everything again.
- **`flask dh copy-database` copies the data of plugins.** Moving from SQLite to PostgreSQL silently left out the Pretalx
  addresses and settings (the command only knew the plugins that were switched on in the new, empty target). It now copies
  every table a plugin owns (`plg_…` tables and the ones listed in a manifest's `adopts_tables`); if the target lacks the
  tables of a plugin, it says what to do and changes nothing.
- **Stores are emptied when a session ends.** After a logout (or an expired session, or a sign-out in
  another tab) the admin kept the data it had fetched — screens, devices, content, media, settings, help —
  in memory, so the next person to sign in at the same tab could see it until their own fetch replaced it,
  and for everything their rights never fetch, not even then. Every such store now has a `reset()`, run
  when the session is cleared.

### Added

- **Plugins bring their own in-app help.** `api.help.add(key, body, …)` offers a help topic while the plugin is active; the
  Pretalx page's help moved out of the core into its plugin, so it no longer shows while Pretalx is off. Admins reload the
  help when plugins change.
- **Plugins declare the Python packages they need** (`requires_python_packages` in `plugin.json`). The server checks them when a
  plugin is installed and loaded and the Plugins page shows what is missing (the plugin cannot be switched on until the
  package is installed), instead of an import error in the middle of loading.
- **QR code field handler** (bundled plugin `displayhive.qrcode`). Draws a QR code, as an SVG on the server, for a link,
  plain text, a contact (vCard or MeCard), Wi-Fi access, an e-mail draft, an SMS, a phone number, a map position, a
  calendar event or a SEPA payment (GiroCode); size, colours, error correction and quiet zone are adjustable. New
  dependency `segno` (pure Python).
- **Delivery settings in the content list.** An expanded row shows the very same *Delivery settings* component as the edit page
  (scheduling with weekly windows, duration, screen groups and screens) right of its preview; changes wait for *Save* /
  *Discard*. Only these values are written (new event `update_content_delivery`, plus the existing duration and
  assignment events; the assignment needs `screengroups.manage_content`). The inline duration control of the row is gone.
- **Editing in the previews.** On the Content edit page and in the expanded rows of the content list a click on a
  field's area in the preview edits it: simple values (short text, long text, link, iFrame, raw HTML) right there, any
  other field in a popover with the same editor as the form. Only what the form offers is clickable (no locked or
  hidden fields), and only with the right to save (`content.edit`, or `content.create` for new content). On the edit page the page's
  Save button saves as before; in the list, changes wait in the preview until *Save* (or *Discard*) and only the changed
  fields are written (new event `update_content_fields`).
- **One server process per data directory is enforced.** DisplayHive keeps its live state (connected screens,
  sessions, the login rate limiter) in the process and has always been meant to run as exactly one gunicorn
  worker. The server now takes a lock on `DATA_DIR/.server.lock`; a second worker (`-w 2`, a second container on
  the same volume, `WEB_CONCURRENCY` above 1, a `kill -HUP` reload) refuses to start with a message instead of
  running with split state. Restart the service rather than reloading it. Docker and the NixOS module already
  start one worker and are unaffected.
- **My account page.** Clicking the name in the top bar opens a page with the account's username, theme
  choice, *change password* (for accounts with a password) and the passkeys below.
- **Passkeys (WebAuthn).** Admins can sign in with a passkey instead of a password — no username needed — from
  *Sign in with a passkey* on the login page. Passkeys are managed on the **My account** page (add,
  rename, remove; accounts created by SSO can have them too); an admin with the right to edit users can remove
  someone else's passkey from the Users page. They need `https` (or `localhost`) and `PUBLIC_URL`; user
  verification (PIN, fingerprint, face) is always required. New dependency `webauthn`, migration
  `f4d9e1a6b3c0` (table `admin_user_passkey`).
- **Weekly time windows for content.** Under *Scheduling* a content element can be limited to recurring times
  (for example Mon–Fri 08:00–18:00; a window may run past midnight). They apply on top of the start and end
  date-time, are read in the instance's time zone, and are evaluated by the screens themselves, so they work
  offline too. The Dashboard's *On air* tile counts only content inside its window. Database migration
  `e2b7c9d4f1a8` adds `content_element.recurrence`; export files get version 11 (older files import as
  "always"). A screen now also takes down content whose window has closed, instead of leaving it on screen
  until the next change.

## [1.0.0-rc1] — 2026-10-15

First release candidate for 1.0.

### Breaking changes

- **Docker: upgrading from 0.x.** `:latest` keeps the old version until 1.0; the release candidate is the image
  `ghcr.io/displayhive/displayhive:1.0.0-rc1`. The old image has no backup commands, so **take a backup by hand
  first**: the migrations change the schema (the way back is a restore). The step-by-step guide is
  [Upgrading a Docker install to 1.0](https://docs.displayhive.org/user/upgrade-to-1.0-rc/). New rights
  `icons.manage` and `authproviders.manage` must be granted to existing groups.

- **NixOS module: nothing is built on the server any more.** The module runs a Nix package
  (`nix/package.nix`: both frontends, the locked Python packages and the application) instead of cloning the
  repository and running `npm ci`/`npm run build` at start. Use the flake (`inputs.displayhive.nixosModules.default`)
  or set `services.displayhive.package`. Updating is `nix flake update displayhive && nixos-rebuild switch`; the
  previous generation stays one rollback away.
  - Removed instance options: `sourceDirectory`, `gitRepository`, `gitBranch`, `gitSshKeyFile`,
    `pythonEnvDirectory` and `webhook.*` (the Gogs/GitHub push auto-deploy). Setting one stops the build with a message.
    Let a CI job or a timer run the flake update if you want to deploy on every push.
  - Added: `services.displayhive.package` and a per-instance `package`.
  - Your data is untouched (`dataDirectory`, the database). **Instances that still keep their media in the old
    `<sourceDirectory>/static/media*` must move them to `dataDirectory` first** (steps in the installation guide),
    because the application now lives in the read-only Nix store.
  - The old source directory (for example `/opt/displayhive/<name>`) and the Python cache
    (`/var/cache/displayhive/<name>`) are no longer used and can be deleted.

- **Icon libraries are no longer shipped; install them in the admin.** The icon field's nine libraries (Lucide,
  Heroicons, Phosphor, Tabler, Feather, Material Symbols, Bootstrap Icons, Iconoir, Remix Icon) were part of the
  build; now **Settings → Icon libraries** installs them (see *Added*). **After updating, install the libraries
  your content uses** (or all of them); until then icon fields show no icon. The icon values stay the same
  (`<library>/<name>`), so nothing in your content needs to change.

- **Raw HTML runs in a sandbox.** A Raw HTML field is now rendered in an isolated frame
  (`<iframe sandbox="allow-scripts" srcdoc=…>` without `allow-same-origin`) instead of straight into the screen
  page, so HTML pasted into a content element can no longer read or control the screen (its server connection,
  device key or page). Scripts and embed codes keep working inside the frame. **Because the frame is a separate
  document, it no longer inherits the design's fonts and colours: look at existing Raw HTML content and set
  font, colour and size in the HTML itself where needed.**

### Added

- **Dashboard:** what is on air right now, what ends or starts in the next seven days, what was changed last.
  Content elements record when they were last
  written (database migration `d1a5f7b2c8e6`; existing rows are filled in when they are next saved).
- **Search (Ctrl+K / ⌘K):** a search field in the middle of the header (a magnifier on narrow screens) finds pages,
  actions, content, screens, screen groups and media by name.
- **Media usage:** every file shows whether anything uses it; filter by *Unused*; the edit dialog lists where a
  file is used (content, content type presets, container defaults, designs, settings) with links; deleting a
  file that is still in use asks first and names the places.
- **Screen log:** screens report to a log that is stored on the server. The Logger page shows live and earlier
  lines, with filters (screen, severity, text) and *Load older lines*. Screens always report warnings and errors,
  everything else while someone watches the Logger page. Retention is set in Settings → Screens (72 hours and
  250,000 lines by default).
- **Status indicator as icons:** Settings → Screens → *Look of the status indicator* switches the dot with
  codes to one pictogram per problem (connection lost, content missing, script error).
- **Status dot on screens:** a small dot appears in the corner only when something is wrong. Red `con` is a lost
  connection; yellow `mim` is missing content or a picture that did not load, `js` a script error. The codes are
  also written to the screen log, and the dot can be switched off in Settings.
- **Screens work offline:** a service worker keeps the screen page, its files and recently used media; the last
  content is saved in the browser. A screen restarted while the server is unreachable starts again and shows its last
  content (needs https or `localhost`).
- **Reconnecting with backoff:** screens retry quickly at first and then at most every 30 seconds, with random
  spread, so a restarting server is not hit by all screens at once.
- **Daily reload** of screens at a time set in Settings → Screens, a reload after a new release was installed, a
  pointer that hides itself when idle, and a wake lock that keeps the display awake.
- **Binary cache (optional):** CI pushes the built Nix package to a Cachix cache signed with the project's own
  key, so a server can download it instead of building (see the installation guide for the trust it implies).
- **Installable icon libraries:** Settings → Icon libraries installs the known libraries with one click
  (downloaded from the npm registry and checked against a pinned checksum), or your own — a ZIP/TAR file or a
  download link. SVGs are sanitised on installation. The icons live in the data directory, the Docker image and
  the Nix package no longer contain them, and neither frontend needs the icon packages to build.
- **Nix package and tooling:** `nix build .#default`, a NixOS VM test of the module
  (`nix build .#checks.x86_64-linux.module`), `nix run .#update-hashes` for the pinned hashes, and a CI job that
  builds the package. `nix/example.nix` documents every module option.
- **Documentation:** serving media and the screen bundle straight from nginx; which setting lives where
  (admin settings or environment variables); the process model and why there is no Redis; a README that is an
  overview with structured links.

### Changed

- The WYSIWYG editor uses **Quill 2** (the last moderate `npm audit` finding is gone).
- The Docker image is smaller: the application is copied with its owner set (`COPY --chown`) instead of being
  stored twice by a `chown -R` (a layer of about 370 MB shrank to a few kilobytes), and generated icon folders no
  longer reach the build context.
- **Unexpected errors say more than "Internal error".** An admin action that fails for an unforeseen reason now
  answers "Unexpected server error (reference 3f9a2c1b) — the details are in the server log", with the page's own
  wording in front ("Save failed — …"); the same reference is in the log line with the traceback. The same
  goes for uploads, icon library installs and the export/import/demo requests, which used to show "Server error: 500"
  or a parse error; the usual statuses (401, 403, 413, 502–504) have a plain explanation too.
- Two concurrent changes to the same rows (two admins deleting a layout and its container at the same moment)
  answer with "changed or deleted by someone else, reload and try again" instead of "Internal error".
- Admin socket handlers answer in one format (`{success, …}`) and the admin's large views are split into
  smaller parts with tests (no change in behaviour; the end-to-end suite and screenshots were compared).
- The screen package is named `displayhive-screen` and uses the official Socket.IO client 4 types.

### Fixed

- The screen page showed the design-CSS script as text on screen and did not apply the design CSS (a closing
  script tag inside a comment ended the script early).
- The Logger page did not show lines of screens that connected while it was already open.
- The Layout editor's settings card did not follow a drag, a resize or *Reset to Default Position*; typing a
  number there put the old size back.
- Superfluous reloads of lists after saving (layouts, content types, media previews) that could briefly show an
  older list.

## [0.1.0] — 2026-07-10

First public release.
