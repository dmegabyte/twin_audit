#!/usr/bin/env sh

# Source this file from ~/.bashrc, ~/.zshrc, or a similar shell startup file.
# It adds the repo-local bin directory to PATH so `tw` is available directly.

TWIN_AUDIT_ROOT=${TWIN_AUDIT_ROOT:-/home/ser/projects/TWIN_AUDIT}

case ":${PATH}:" in
  *":${TWIN_AUDIT_ROOT}/bin:"*) ;;
  *)
    export PATH="${TWIN_AUDIT_ROOT}/bin:${PATH}"
    ;;
esac
