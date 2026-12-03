# Per-call / per-batch limits live here so a model change only touches one number.
IMAGES_PER_BATCH = 4    # images generated in parallel at a time
VIDEO_PER_BATCH = 2     # video clips in parallel (quota is tight; 429s are retried)


def chunk(items: list, size: int) -> list[list]:
    """chunk([1..6], 4) -> [[1,2,3,4], [5,6]]"""
    if size < 1:
        raise ValueError("size must be >= 1")
    return [items[i:i + size] for i in range(0, len(items), size)]
