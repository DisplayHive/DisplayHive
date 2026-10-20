"""API adapters: the kinds of API a source can be.

A plugin that shows data from an API (a schedule, the weather, departures) registers an ``ApiAdapter`` with
``api.apiadapters.add`` and a field handler that reads the cached answer of a source with
:func:`application.apisources.service.read_cache`. The host does the rest: it keeps the address, fetches it in the
background, caches the answer and renders the content that uses the source again.
"""

from application.plugins.registry import registry

GENERIC = 'generic'


class ApiAdapter:
    """Base class of an API adapter. A plugin subclasses it and registers an instance."""

    #: What ``ApiSource.adapter`` stores: stable, lower case.
    id: str = ''
    #: Name shown in the "kind of API" choice.
    label: str = ''
    #: One line about what the API gives.
    description: str = ''
    #: An example address, shown as a hint in the form.
    url_example: str = ''

    def validate(self, data) -> None:
        """Called with the decoded answer of a fetch. Raise ``ValueError('why')`` if this is not the API the adapter
        stands for; the source is then marked invalid and the answer is not kept."""
        return None


class GenericAdapter(ApiAdapter):
    id = GENERIC
    label = 'Generic JSON'
    description = 'Any address that answers with JSON.'
    url_example = 'https://example.org/data.json'


_generic = GenericAdapter()


def get_adapter(adapter_id: str) -> ApiAdapter:
    """The adapter with this id; a source whose adapter's plugin is switched off is still fetched as plain JSON."""
    if adapter_id == GENERIC:
        return _generic
    return registry.apiadapters().get(adapter_id) or _generic


def adapter_choices() -> list:
    """``[{'id', 'label', 'description', 'url_example'}]`` of the generic adapter and those of the loaded plugins."""
    adapters = [_generic] + sorted(registry.apiadapters().values(), key=lambda a: a.label.lower())
    return [{'id': a.id, 'label': a.label, 'description': a.description, 'url_example': a.url_example} for a in adapters]
