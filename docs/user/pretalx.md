# Conference Schedule

!!! note "Conference Schedule is a plugin (formerly Pretalx)"
    The integration ships with DisplayHive but is **off** on a new installation: switch it on under
    *Admin → System → Plugins* (see [Plugins](plugins.md)). An instance that used Pretalx before it became a
    plugin has it switched on automatically on upgrade, with its addresses, settings and rights unchanged.
    While it is off the Conference Schedule page and the *Schedule Table* field handler are not offered, and content that uses
    the handler shows that field empty.

DisplayHive can pull a conference schedule from a [Pretalx](https://pretalx.com/)
instance, or from the CCC Hub (c3voc "schedule v2"), and render it as live content — useful for "next up in this room"
displays at conferences.

## Configuring a source

On the **API Sources** page (*Admin → Integrations → API Sources*, see [API sources](api-sources.md)):

1. Add a source of the kind **Conference schedule**: a name plus the schedule URL for the event (see
   [Formats](#formats)).
2. DisplayHive validates it with a test fetch; an answer that is not a schedule marks it invalid.
3. Optionally enable **polling** with an interval (minimum 30 seconds) so
   the schedule refreshes automatically in the background.

On the **Conference Schedule** page (*Admin → Integrations → Conference Schedule*, `/pretalx`) the display settings are configured: time format, an
"end of day" cutoff, the text shown for "no session running" / "coming up
next" / invalid data, and an optional simulated date/time for previewing how
the schedule will look at a future point.

## Formats

Both are read by the same source kind; DisplayHive recognises the format from the answer.

| Format | Typical address |
|---|---|
| Pretalx / frab `schedule.json` | `https://pretalx.example.org/event/schedule/export/schedule.json` |
| c3voc [schedule v2](https://c3voc.de/schedule/schema2.json) (CCC Hub) | `https://fahrplan.events.ccc.de/congress/2026/schedules/fahrplan.v2.json` |

With schedule v2:

- Room filters and track names are those of the schedule; pick rooms again after switching a field to another source.
- Texts given in several languages are shown in the talk's (first) language, else English.
- Cancelled and draft sessions and breaks are left out.
- A track's colour is its *light* colour.
- Days at a CCC event run past midnight: set the end of day to `06:00`.

## Where the server may be

DisplayHive fetches the address you enter from the server, so it does not
connect to addresses inside your own network by default — otherwise whoever can
add a source could make the server reach internal services. An address that
points to a private network (10.x.x.x, 192.168.x.x, 172.16–31.x.x, `localhost`,
`fc00::/7`, …) is refused when you add it, with a message saying so. Public
addresses work as before; so does a name that resolves to a public address.

If your Pretalx really runs inside the network, a **Superadmin** switches on
**Settings → Security → Allow requests to private networks** (or the operator
sets `OUTBOUND_ALLOW_PRIVATE=1`). The cloud metadata address
(`169.254.169.254`) and other special-purpose addresses stay blocked either way,
and redirects are checked address by address. The same applies to the SSO
provider addresses.

## Showing it on a screen

Create a **Content Type** (see
[Layouts, designs, content types & content](content-and-templates.md)) with
a field using the **Schedule Table** handler. When creating content of that
type, pick:

- which schedule (API source)/room to pull from,
- a room name filter,
- how many sessions to show,
- which schedule fields/columns to display, in which order (drag a row by its handle),
- per column an optional width, typed with its unit (`12vw`, `5vh`; a number alone means `vw`; empty = automatic), and *Nowrap*, which keeps its content on one line,
- layout (list or track list),
- toggles like "show author under title" or "group by day".

The content re-renders and pushes to screens automatically every time the
schedule source is successfully re-fetched — no manual refresh needed.
