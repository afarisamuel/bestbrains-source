"""Storage backends for the school app."""

from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateMediaStorage(FileSystemStorage):
    """Storage for sensitive uploads that must never be served publicly.

    Files are written to ``settings.PRIVATE_MEDIA_ROOT`` and have no public
    URL. Access is granted only through authenticated staff views.
    """

    def __init__(self, **kwargs):
        kwargs.setdefault("location", settings.PRIVATE_MEDIA_ROOT)
        kwargs.setdefault("base_url", None)
        super().__init__(**kwargs)

    def deconstruct(self):
        # Keep migrations portable: never bake an absolute path into state.
        return ("school.storage.PrivateMediaStorage", [], {})


private_media_storage = PrivateMediaStorage()
