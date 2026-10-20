# API sources

Some content shows live data from the internet: a conference schedule, later the weather or public transport
departures. Such content does not call the API itself. You register the API once as an **API source**; DisplayHive
fetches it in the background, keeps the **last good answer**, and renders the content again whenever new data
arrived. A screen therefore keeps showing the last data when the API is down, and a slow API never slows a screen.

## The API Sources page

*Admin → Integrations → API Sources* (`/apisources`). Each source has:

- a **name**,
- a **kind of API** — *Generic JSON* (any address that answers with JSON) or one a plugin brings, such as
  *Pretalx schedule*. The kind decides how the answer is checked: an address that answers with something else is
  marked invalid and its answer is not kept,
- the **address** (fixed after creation; delete and add the source again to change it),
- **polling**: switch it on and pick an interval (at least 30 seconds) for automatic fetching. Without polling a
  source is fetched once when it is added and when you click **Fetch now**,
- the state of the last fetch (a tooltip on the red icon says why it failed) and a viewer for the cached answer,
  which helps when a feed looks wrong.

Adding a source fetches the address once. An address DisplayHive never fetches (a private network, see
[Where Pretalx may be](pretalx.md#where-pretalx-may-be)) is refused; one that does not answer is saved but marked
invalid.

## Using a source

A content type's field with a handler that shows API data (for example *Pretalx Table*) lets you pick one of the
sources of the right kind. Several fields and content elements can share one source.

## Rights

*View API sources page* (`apisources.page`) and *Manage API sources* (`apisources.manage`). On an upgrade, whoever
held the Pretalx page's rights gets these as well.

## Export and import

API sources are a node of their own in the export tree. Content refers to a source by its number: an import in
*reset* mode keeps the numbers, a *merge* gives new sources new numbers, so content imported along with them has to
be pointed at the new source once. The cached answers are not exported; they are fetched again.
