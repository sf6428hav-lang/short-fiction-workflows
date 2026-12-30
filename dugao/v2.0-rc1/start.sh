#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
exec node --env-file-if-exists=.env server.mjs
