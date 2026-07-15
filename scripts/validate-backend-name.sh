#!/usr/bin/env bash
# validate-backend-name.sh <name> — reference stub.
if [ "$#" -lt 1 ]; then
  echo "ERROR: name argument required" >&2
  exit 3
fi
echo "VALIDATED: $1"
exit 0