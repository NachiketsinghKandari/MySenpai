"""Compatibility shim for `app.tutor.pedagogy.coverage`."""

from app.tutor.pedagogy.coverage import _parse as _parse
from app.tutor.pedagogy.coverage import _points_block as _points_block
from app.tutor.pedagogy.coverage import check_coverage

__all__ = ["check_coverage"]
