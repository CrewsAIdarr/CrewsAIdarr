#!/bin/bash

# exit when any command fails
set -e

# Add verbosity flag to see more details about dependency resolution
VERBOSITY="-v"  # Use -v for less detail, -vvv for even more detail

# Pin the resolution interpreter explicitly. uv evaluates python_version-
# bounded markers (e.g. tree_sitter_languages, <= "3.12") against the
# default interpreter -- even under --universal -- so a machine whose
# default Python is 3.13+ silently drops such packages from the lock.
# 3.12 is the version this lock was generated against; it keeps the
# <= 3.12-gated packages in the constraint set for the whole matrix.
RESOLVE_PYTHON="3.12"

# First compile the common constraints of the full requirement suite
# to make sure that all versions are mutually consistent across files
uv pip compile \
    $VERBOSITY \
    --python "$RESOLVE_PYTHON" \
    --no-strip-extras \
    --generate-hashes \
    --output-file=requirements/common-constraints.txt \
    requirements/requirements.in \
    requirements/requirements-*.in \
    $1

# Compile the base requirements
uv pip compile \
    $VERBOSITY \
    --python "$RESOLVE_PYTHON" \
    --no-strip-extras \
    --generate-hashes \
    --universal \
    --constraint=requirements/common-constraints.txt \
    --output-file=tmp.requirements.txt \
    requirements/requirements.in \
    $1

# uv's --universal resolution collapses tree-sitter to a single version, so
# the per-Python pins in requirements/tree-sitter.in are appended verbatim
# instead. Drop the whole emitted tree-sitter== entry -- header, its
# --hash continuation lines, and its "# via" block -- up to (not including)
# the next package header. A plain `grep -v ^tree-sitter=` only drops the
# header and leaves orphaned --hash lines behind, which makes the lock
# unparsable (uv: "Unexpected '-', expected ... the start of a requirement").
awk '
  /^tree-sitter==/ { skip = 1; next }
  skip && /^[A-Za-z0-9_.-]+==/ { skip = 0 }
  skip { next }
  { print }
' tmp.requirements.txt \
    | cat - requirements/tree-sitter.in \
    > requirements.txt

# Compile additional requirements files
SUFFIXES=(dev help)

for SUFFIX in "${SUFFIXES[@]}"; do
    uv pip compile \
        $VERBOSITY \
        --python "$RESOLVE_PYTHON" \
        --no-strip-extras \
        --generate-hashes \
        --constraint=requirements/common-constraints.txt \
        --output-file=requirements/requirements-${SUFFIX}.txt \
        requirements/requirements-${SUFFIX}.in \
        --universal
        $1
done
