#!/usr/bin/env sh

# Source this file from ~/.bashrc, ~/.zshrc, or a similar shell startup file.
# It adds the repo-local bin directory to PATH so `tw` is available directly.

# Установи переменную окружения TWIN_AUDIT_ROOT перед source, либо экспорт не сработает
# Пример: export TWIN_AUDIT_ROOT=/path/to/twin_audit
# По умолчанию — определяется автоматически, если файл source-нут из самого репозитория
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]:-$0}")" && pwd)
TWIN_AUDIT_ROOT=${TWIN_AUDIT_ROOT:-$(dirname "$SCRIPT_DIR")}

case ":${PATH}:" in
  *":${TWIN_AUDIT_ROOT}/bin:"*) ;;
  *)
    export PATH="${TWIN_AUDIT_ROOT}/bin:${PATH}"
    ;;
esac
