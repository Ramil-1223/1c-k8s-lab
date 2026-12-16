#!/bin/sh
set -eu

: "${RAS_BIN:?RAS_BIN is required}"
: "${RAS_PORT:?RAS_PORT is required}"
: "${RAS_CLUSTER_ADDRESS:?RAS_CLUSTER_ADDRESS is required}"
: "${MONITOR_PORT:?MONITOR_PORT is required}"

exec ${RAS_BIN} \
     cluster \
     --port=${RAS_PORT} \
     --monitor-port=${MONITOR_PORT} \
     ${RAS_CLUSTER_ADDRESS}
