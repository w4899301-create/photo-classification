import io

from PIL import Image


def compute_image_hash(image_bytes: bytes) -> str:
    """Average-hash (aHash) for near-duplicate photo detection. Returns 16-char hex."""
    image = Image.open(io.BytesIO(image_bytes)).convert("L").resize((8, 8), Image.Resampling.LANCZOS)
    pixels = list(image.getdata())
    avg = sum(pixels) / len(pixels)
    bits = "".join("1" if p >= avg else "0" for p in pixels)
    return f"{int(bits, 2):016x}"


def hamming_distance(hash_a: str, hash_b: str) -> int:
    """Bit-wise Hamming distance between two hex-encoded hashes."""
    try:
        xor = int(hash_a, 16) ^ int(hash_b, 16)
    except ValueError:
        return 64
    return xor.bit_count()
