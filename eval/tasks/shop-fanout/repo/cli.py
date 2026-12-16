import argparse
import json
import sys


def main(argv=None):
    parser = argparse.ArgumentParser(prog="shop")
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="print the stock")
    listing.add_argument("--stock", required=True)
    args = parser.parse_args(argv)
    if args.command == "list":
        with open(args.stock, encoding="utf-8") as handle:
            stock = json.load(handle)
        for item in sorted(stock):
            print(f"{item} {stock[item]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
