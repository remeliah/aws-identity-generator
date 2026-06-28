"""Generate Gmail dot-variant email list.

Usage:
    python3 generate_email_list.py yourgmailuser -o email_list.txt
"""

import argparse
import itertools
from pathlib import Path


def generate_dot_variants(base_user: str, max_variants: int = 1000) -> list[str]:
    """Generate all Gmail dot-variants for base username.

    Gmail ignores dots in usernames, so user@gmail.com == u.ser@gmail.com == us.er@gmail.com
    """
    if not base_user:
        return []

    variants = set()
    n = len(base_user)

    for r in range(n):
        for positions in itertools.combinations(range(1, n), r):
            chars = list(base_user)
            for pos in sorted(positions, reverse=True):
                chars.insert(pos, ".")
            variant = "".join(chars)
            variants.add(variant)
            if len(variants) >= max_variants:
                return sorted(variants)

    return sorted(variants)


def main():
    parser = argparse.ArgumentParser(
        description="Generate Gmail dot-variant email list"
    )
    parser.add_argument("base_user", help="Base Gmail username (without @gmail.com)")
    parser.add_argument("-o", "--output", default="email_list.txt", help="Output file")
    parser.add_argument("--domain", default="gmail.com", help="Email domain")
    parser.add_argument(
        "--max", type=int, default=1000, help="Max variants to generate"
    )
    args = parser.parse_args()

    print(f"Generating dot-variants for {args.base_user}@{args.domain}...")

    variants = generate_dot_variants(args.base_user, args.max)
    emails = [f"{v}@{args.domain}" for v in variants]

    output = Path(args.output)
    output.write_text("\n".join(emails) + "\n")

    print(f"Generated {len(emails)} variants → {output}")


if __name__ == "__main__":
    main()
