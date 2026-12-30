"""Measure retaining all synthetic training maps versus consuming one batch."""
import hashlib
import json
from time import perf_counter
import tracemalloc
from unittest.mock import patch

import numpy as np
from sheetrelink import model

def replay():
    rng = np.random.default_rng(1555)
    rows = []
    for n in (1, 7, 64):
        pages = rng.random((n, model.SIDE, model.SIDE), dtype=np.float32)
        stream = model._training_feature_stream
        def retain_all(sample, pairs, count):
            return stream(sample, list(pairs), count)
        results = []
        outputs = []
        for name, implementation in (("retain_all",retain_all),("stream",stream)):
            with patch.object(model, "_training_feature_stream", implementation):
                tracemalloc.start()
                try:
                    start = perf_counter()
                    params = model.fit(pages)
                    duration = perf_counter() - start
                    _, peak = tracemalloc.get_traced_memory()
                finally:
                    tracemalloc.stop()
            outputs.append(params)
            results.append(dict(mode=name, seconds=duration, traced_peak_bytes=peak,
                parameter_sha256=hashlib.sha256(params.tobytes()).hexdigest()))
        np.testing.assert_array_equal(*outputs)
        rows.append(dict(sample_pages=n, pairs=n*16, identical_parameters=True, measurements=results))
    return dict(numpy=np.__version__, cases=rows,
        scope="tracemalloc peak during fit only; not process RSS or total PDF job allocation")

if __name__ == "__main__":
    print(json.dumps(replay(),indent=2))
