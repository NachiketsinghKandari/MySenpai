from __future__ import annotations

from dataclasses import dataclass

from pipecat.frames.frames import Frame


@dataclass
class TutorEndFrame(Frame):
    """The child ended the recitation session."""


@dataclass
class TutorReadyFrame(Frame):
    """The browser has unlocked audio and resolved the microphone prompt."""


@dataclass
class TutorSilenceFrame(Frame):
    """The child has been silent or asked for help."""


@dataclass
class TutorHintFrame(Frame):
    """The child asked for a spoken nudge."""


@dataclass
class TutorReadbackFrame(Frame):
    """The child finished reading the model answer back."""

    text: str = ""


@dataclass
class TutorRepeatFrame(Frame):
    """The child asked Tara to read the current question again."""
