#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if [[ -z "$DUGAO_BASE_URL" ]]; then read -r -p '网关 Base URL（包含版本路径）: ' DUGAO_BASE_URL; fi
if [[ -z "$DUGAO_MODEL" ]]; then read -r -p '网关列出的 Gemini 模型 ID: ' DUGAO_MODEL; fi
export DUGAO_BASE_URL DUGAO_MODEL
if [[ -z "$DUGAO_KEY_ENV" && -z "$DUGAO_KEY_FILE" && -z "$DUGAO_API_KEY" ]]; then
 read -r -s -p '网关密钥（本次进程使用，不回显）: ' DUGAO_API_KEY
 printf '\n'
 export DUGAO_API_KEY
fi
exec node server.mjs
