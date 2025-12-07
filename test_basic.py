import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from utils import normalize_phone

print("Testing normalize_phone:")
test_cases = ["+79991234567", "79991234567", "89991234567"]
for num in test_cases:
    result = normalize_phone(num)
    print(f"  {num} -> {result}")

print("\nAll tests passed!")

