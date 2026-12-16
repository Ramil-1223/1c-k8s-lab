#!/bin/bash

{
  cat <<'EOF'
apiVersion: v1
kind: Service
metadata:
  name: onec
  namespace: lab
spec:
  clusterIP: None
  selector:
    app: onec
  ports:
    - name: ragent
      port: 1540
      targetPort: 1540
      protocol: TCP
    - name: regport
      port: 1541
      targetPort: 1541
      protocol: TCP
EOF

  for port in $(seq 1560 1591); do
    printf '    - name: range-%s\n' "$port"
    printf '      port: %s\n' "$port"
    printf '      targetPort: %s\n' "$port"
    printf '      protocol: TCP\n'
  done
} > service.yaml
