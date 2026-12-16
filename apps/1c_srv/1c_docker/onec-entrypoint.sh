#!/bin/sh
set -eu

: "${SRV1CV8_DATA:?SRV1CV8_DATA is required}"
: "${SRV1CV8_PORT:=1540}"
: "${SRV1CV8_REGPORT:=1541}"
: "${SRV1CV8_RANGE:=1560:1591}"
: "${SRV1CV8_SECLEV:=0}"
: "${SRV1CV8_PINGPERIOD:=1000}"
: "${SRV1CV8_PINGTIMEOUT:=5000}"
: "${SRV1CV8_DEBUG:=}"

exec ${SRV1CV8_RAGENT} \
     -d ${SRV1CV8_DATA} \
     -port ${SRV1CV8_PORT} \
     -regport ${SRV1CV8_REGPORT} \
     -range ${SRV1CV8_RANGE} \
     -seclev ${SRV1CV8_SECLEV} \
     -pingPeriod ${SRV1CV8_PINGPERIOD} \
     -pingTimeout ${SRV1CV8_PINGTIMEOUT} \
     $SRV1CV8_DEBUG

