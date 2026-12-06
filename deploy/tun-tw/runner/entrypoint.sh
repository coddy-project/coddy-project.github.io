#!/bin/bash
set -euo pipefail

persist_state() {
    local file
    for file in .runner .credentials .credentials_rsaparams .env .path; do
        if [[ -f "/opt/actions-runner/$file" && ! -L "/opt/actions-runner/$file" ]]; then
            cp -p "/opt/actions-runner/$file" "/runner/$file"
            rm "/opt/actions-runner/$file"
        fi
        if [[ -e "/runner/$file" && ! -e "/opt/actions-runner/$file" ]]; then
            ln -s "/runner/$file" "/opt/actions-runner/$file"
        fi
    done
}

persist_state

if [[ ! -f /runner/.runner ]]; then
    : "${REPO_URL:?REPO_URL is required}"
    : "${RUNNER_NAME:?RUNNER_NAME is required}"
    : "${RUNNER_TOKEN_FILE:?RUNNER_TOKEN_FILE is required}"
    [[ -r "$RUNNER_TOKEN_FILE" ]] || { echo "Runner token file is not readable" >&2; exit 1; }

    token="$(<"$RUNNER_TOKEN_FILE")"
    /opt/actions-runner/config.sh \
        --url "$REPO_URL" \
        --token "$token" \
        --name "$RUNNER_NAME" \
        --labels "${RUNNER_LABELS:-self-hosted,Linux,X64}" \
        --work /runner/_work \
        --unattended \
        --replace \
        --disableupdate
    unset token
fi

persist_state
exec /opt/actions-runner/run.sh
