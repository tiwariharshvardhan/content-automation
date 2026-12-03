# Per-call / per-batch limits live here so a model change only touches one number.
IMAGES_PER_BATCH = 4    # wallpapers generated in parallel at a time
TELEGRAM_ALBUM_MAX = 10  # Telegram media group limit


def chunk(items: list, size: int) -> list[list]:
    """chunk([1..6], 4) -> [[1,2,3,4], [5,6]]"""
    if size < 1:
        raise ValueError("size must be >= 1")
    return [items[i:i + size] for i in range(0, len(items), size)]
