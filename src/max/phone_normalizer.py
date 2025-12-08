from .config import PHONE_SUFFIX_LENGTH


class PhoneNormalizer:
    @staticmethod
    def normalize(phone: str) -> str:
        return "".join(ch for ch in phone if ch.isdigit())

    @staticmethod
    def variants(phone: str) -> list[str]:
        clean = PhoneNormalizer.normalize(phone)
        suffix = clean[-PHONE_SUFFIX_LENGTH:] if len(clean) >= PHONE_SUFFIX_LENGTH else clean
        variants = [clean, suffix]
        if len(clean) >= 9:
            variants.append(clean[-9:])
        if len(clean) >= 8:
            variants.append(clean[-8:])
        return list(dict.fromkeys(v for v in variants if v))

    @staticmethod
    def collect(*texts: str) -> list[str]:
        variants: list[str] = []
        for text in texts:
            if not text:
                continue
            clean = PhoneNormalizer.normalize(text)
            if clean:
                variants.append(clean)
        return list(dict.fromkeys(variants))

