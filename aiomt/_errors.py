"""Exceptions raised by aiomt."""


class MTError(Exception):
    """Base class of all errors of this library."""


class LanguageError(MTError):
    """A language is unknown, or it is not said which one to use."""


class ModelError(MTError):
    """A model cannot be downloaded, checked or loaded."""


class ModelNotCachedError(ModelError):
    """A model is not on the disk and downloads are turned off."""


class ClosedError(MTError):
    """The translator was closed."""
