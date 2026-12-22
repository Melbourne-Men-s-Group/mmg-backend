#!/usr/bin/env python3
"""Check that every graphql/*.graphql operation matches a Mobilizon schema.

Sends each document with no variables and no token, so an operation that takes
arguments is rejected before it runs and nothing is written.

Usage: ./check.py <api-url>   (or set MMG_API)
"""
import json
import os
import pathlib
import re
import sys
import urllib.request

SCHEMA_ERROR = re.compile(r"Cannot query field|Unknown argument|Unknown type|used in position|syntax error|must (not )?have a selection")


def schema_errors(api, document):
    request = urllib.request.Request(api, json.dumps({"query": document}).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            body = json.load(response)
    except urllib.error.HTTPError as error:
        body = json.load(error)
    return [e["message"] for e in body.get("errors", []) if SCHEMA_ERROR.search(str(e["message"]))]


def main():
    api = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MMG_API")
    if not api:
        sys.exit("Usage: ./check.py <api-url>   (or set MMG_API)")
    # A deliberately wrong field proves the check can fail against this server.
    if not schema_errors(api, "query { loggedPerson { noSuchField } }"):
        sys.exit("FAIL: the check did not detect a bad field")
    failed = False
    for path in sorted((pathlib.Path(__file__).parent / "graphql").glob("*.graphql")):
        errors = schema_errors(api, path.read_text())
        failed |= bool(errors)
        print("FAIL" if errors else "ok  ", path.name, *errors)
    sys.exit(failed)


if __name__ == "__main__":
    main()
