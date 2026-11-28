"""V0 baseline: one dense query over fixed-word chunks."""


def retrieve(query, index, k=5):
    return index.dense([query], k)[0]
