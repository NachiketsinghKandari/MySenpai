from __future__ import annotations

from dataclasses import dataclass

from pipecat.frames.frames import Frame


@dataclass
class TutorEndFrame(Frame):
    """The child ended the recitation session."""


@dataclass
class TutorSilenceFrame(Frame):
    """The child has been silent or asked for help."""


@dataclass
class TutorHintFrame(Frame):
    """The child asked for a spoken nudge."""
