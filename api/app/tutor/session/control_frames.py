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
class TutorInputStateFrame(Frame):
    """How the child can answer right now: opening, ready, or typing.

    The browser reports this separately from ``TutorReadyFrame`` because audio
    playback can be ready while the microphone prompt is still unresolved, or
    while the child is typing. The tutor must not spend an idle assist in
    either state.
    """

    state: str = "ready"


@dataclass
class TutorReadbackFrame(Frame):
    """The child finished reading the model answer back."""

    text: str = ""


@dataclass
class TutorRepeatFrame(Frame):
    """The child asked Tara to read the current question again."""


@dataclass
class TutorStillThereFrame(Frame):
    """The session was paused a while ago; Senpai checks the child is back."""


@dataclass
class TutorPlaybackDoneFrame(Frame):
    """The browser finished playing one correlated reveal clip."""

    question_id: str = ""
    reveal_id: str = ""
    reason: str = "ended"
