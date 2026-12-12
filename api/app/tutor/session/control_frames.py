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
class TutorReadbackFrame(Frame):
    """The child finished reading the model answer back."""

    text: str = ""


@dataclass
class TutorRepeatFrame(Frame):
    """The child asked Tara to read the current question again."""


@dataclass
class TutorPlaybackDoneFrame(Frame):
    """The browser finished playing one correlated reveal clip."""

    question_id: str = ""
    reveal_id: str = ""
    reason: str = "ended"
