#!/bin/bash

# Set the namespace
NAMESPACE="open5gs"

# Get the IP address of the service with 'pcf' in its name
PCF_IP=$(kubectl get svc -n $NAMESPACE \
    | grep pcf \
    | awk '{print $3}')

# Check if an IP was found
if [[ -z "$PCF_IP" ]]; then
  echo "No PCF service IP found in namespace $NAMESPACE"
  exit 1
fi

# Make the curl request
echo "Sending request to http://$PCF_IP:8081/subscribe"
curl http://$PCF_IP:8081/subscribe
