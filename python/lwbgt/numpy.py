"""Optional NumPy interface to the native batch calculation."""

from __future__ import annotations

import ctypes

import numpy as np
from numpy.typing import ArrayLike, NDArray

from ._ffi import _InputV1, _Kernel, _OutputV1, _run_batch, _validate_options

__all__ = ["calculate_batch"]

_INPUT_DTYPE = np.dtype(_InputV1)
_OUTPUT_DTYPE = np.dtype(_OutputV1)
_INT32 = np.iinfo(np.int32)


def calculate_batch(
    *, psychrometric: bool = True, kernel: _Kernel = "v1", **columns: ArrayLike
) -> NDArray[np.void]:
    """Calculate from broadcastable columns named after the fields of ``Input``.

    Use integer or boolean columns for integer fields, with values in int32
    range. The result is a structured array with the broadcast shape and the
    fields of ``Result``. Status and failure values follow the native ABI.
    """
    _validate_options(psychrometric, kernel)

    expected = _INPUT_DTYPE.fields.keys()
    if columns.keys() != expected:
        missing = sorted(expected - columns.keys())
        unexpected = sorted(columns.keys() - expected)
        raise TypeError(
            f"expected lwbgt.Input fields (missing={missing}, unexpected={unexpected})"
        )

    arrays = {name: np.asarray(column) for name, column in columns.items()}
    shape = np.broadcast_shapes(*(column.shape for column in arrays.values()))
    inputs = np.empty(shape, dtype=_INPUT_DTYPE)
    for name, column in arrays.items():
        target = _INPUT_DTYPE[name]
        if target.kind == "i":
            if column.dtype.kind not in "biu":
                raise TypeError(f"{name} must contain integers or booleans")
            if (
                column.size
                and not np.can_cast(column.dtype, target, casting="safe")
                and (int(column.min()) < _INT32.min or int(column.max()) > _INT32.max)
            ):
                raise OverflowError(f"{name} contains values outside the int32 range")
        elif column.dtype.kind not in "biuf":
            raise TypeError(f"{name} must contain real numbers")
        inputs[name] = column

    outputs = np.empty(shape, dtype=_OUTPUT_DTYPE)
    if inputs.size:
        _run_batch(
            inputs.ctypes.data_as(ctypes.POINTER(_InputV1)),
            outputs.ctypes.data_as(ctypes.POINTER(_OutputV1)),
            inputs.size,
            psychrometric,
            kernel,
        )
    return outputs
