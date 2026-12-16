import argparse
import collections
import sys


def count_words(text):
    return collections.Counter(text.split())


def main(argv=None):
    parser = argparse.ArgumentParser(description="Count words in a file.")
    parser.add_argument("path")
    args = parser.parse_args(argv)
    with open(args.path, encoding="utf-8") as handle:
        counts = count_words(handle.read())
    for word, n in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        print(f"{word} {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
