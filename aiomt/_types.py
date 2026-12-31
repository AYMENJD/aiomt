"""What goes into a translation and comes out of it."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from typing import Literal, TypeAlias

PathInput: TypeAlias = str | os.PathLike[str]
Gender: TypeAlias = Literal["female", "male"]
Formality: TypeAlias = Literal["formal", "informal"]


@dataclass(frozen=True, slots=True)
class TranslateOptions:
    """How a text is translated, and what the text itself does not say.

    The hints matter where the target language has several forms for one English word, such as
    a formal and an informal "you". They are wishes, the model does not follow them everywhere.

    Args:
        beam: How many translations are followed at the same time, from 1 to 8. With 1 it is
            faster, more than 4 is rarely better.
        formality: Tone towards the reader.
        speaker: Gender of the person who says "I".
        listener: Gender of the person who is spoken to.
        plural_you: "You" means several people.
        length_penalty: Higher values prefer longer translations, from 0 to 5.
        max_tokens: Longest translation of one part of the text, up to 512 tokens. With 0 it
            depends on the length of the part.
    """

    beam: int = 4
    formality: Formality | None = None
    speaker: Gender | None = None
    listener: Gender | None = None
    plural_you: bool = False
    length_penalty: float = 0.6
    max_tokens: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.beam, int) or not 1 <= self.beam <= 8:
            raise ValueError("beam must be an integer from 1 to 8")
        if not isinstance(self.max_tokens, int) or not 0 <= self.max_tokens <= 512:
            raise ValueError("max_tokens must be an integer from 0 to 512")
        if not math.isfinite(self.length_penalty) or not 0 <= self.length_penalty <= 5:
            raise ValueError("length_penalty must be from 0 to 5")
        if self.formality not in (None, "formal", "informal"):
            raise ValueError("formality must be 'formal' or 'informal'")
        for name in ("speaker", "listener"):
            if getattr(self, name) not in (None, "female", "male"):
                raise ValueError(f"{name} must be 'female' or 'male'")

    def _hints(self) -> int:
        """The bits that the engine knows these wishes by."""
        wishes = (
            self.speaker == "female",
            self.formality == "informal",
            self.formality == "formal",
            self.plural_you,
            self.listener == "female",
            self.speaker == "male",
            self.listener == "male",
        )
        return sum(bool(wish) << bit for bit, wish in enumerate(wishes))


class Update:
    """The state of a translation that is still being made."""

    __slots__ = ("_count", "_pieces", "added", "tail")

    added: str
    """Words that are new and final. Joined together they are the whole translation."""

    tail: str
    """Words after the final ones that may still change."""

    def __init__(self, pieces: list[str], tail: str) -> None:
        # All updates of a translation share the list, so a book is not copied for every word
        self._pieces = pieces
        self._count = len(pieces)
        self.added = pieces[-1]
        self.tail = tail

    @property
    def text(self) -> str:
        """Everything that is final so far."""
        return "".join(self._pieces[: self._count])

    @property
    def draft(self) -> str:
        """The whole translation as it looks now: `text` and `tail`."""
        return self.text + self.tail

    def __repr__(self) -> str:
        return f"Update(added={self.added!r}, tail={self.tail!r})"
