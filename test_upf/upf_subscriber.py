import http.server
import threading
import requests
import json
import os
import socket
import time
import sys

# Configuration
SUBSCRIPTION_URL = os.getenv("SUBSCRIPTION_URL", "http://upf2-service.open5gs.svc.cluster.local:4355/nupf-ee/v1/ee-subscriptions")
LISTEN_PORT = int(os.getenv("LISTEN_PORT", "5000"))

def get_pod_ip():
    """Get the pod's internal IP address."""
    return socket.gethostbyname(socket.gethostname())

class NotificationHandler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        """Handles incoming notifications."""
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)
        try:
            obj = json.loads(post_data.decode('utf-8', errors='strict'))
            print(json.dumps(obj, separators=(",", ":")), flush=True)
        except json.JSONDecodeError:
            # send non-JSON noise to stderr, not stdout
            sys.stderr.write("Non-JSON payload received; ignoring\n")
        self.send_response(200)
        self.end_headers()
    def log_message(self, fmt, *args):
        return
def start_http_server():
    """Starts an HTTP server to listen for incoming notifications."""
    server_address = ("", LISTEN_PORT)
    httpd = http.server.HTTPServer(server_address, NotificationHandler)
    sys.stderr.write(f"Listening for notifications on port {LISTEN_PORT}\n")
    httpd.serve_forever()

def subscribe():
    callback_url = f"http://{get_pod_ip()}:{LISTEN_PORT}/"

    request_string = (
        '{'
        '  "subscription": {'
        '    "eventList": ['
        '      {'
        '        "type": "QOS_MONITORING",'
        '        "immediateFlag": false,'
        '        "measurementTypes": ['
        '          "VOLUME_MEASUREMENT"'
        '        ],'
        '        "appIds": null,'
        '        "trafficFilters": null,'
        '        "granularityOfMeasurement": "PER_FLOW",'
        '        "reportingSuggestionInfo": {'
        '          "reportingUrgency": "",'
        '          "reportingTimeInfo": 0'
        '        }'
        '      }'
        '    ],'
        '    "eventNotifyUri": "http://nwdaf-sbi:5000/",'
        '    "notifyCorrelationId": "string",'
        '    "eventReportingMode": {'
        '      "trigger": "PERIODIC",'
        '      "maxReports": 0,'
        '      "expiry": "",'
        '      "repPeriod":1,'
        '      "sampRatio": 0,'
        '      "partitioningCriteria": null,'
        '      "notifFlag": "",'
        '      "mutingExcInstructions": {'
        '        "subscription": "",'
        '        "bufferedNotifs": ""'
        '      }'
        '    },'
        '    "nfId": "3",'
        '    "ueIpAddressVersion": "",'
        '    "ueIpAddress": {'
        '      "ipv4Addr": "",'
        '      "ipv6Addr": "",'
        '      "ipv6Prefix": ""'
        '    },'
        '    "supi": "",'
        '    "gpsi": "",'
        '    "pei": "",'
        '    "anyUe": true,'
        '    "dnn": "",'
        '    "snssai": {'
        '      "sst": 0,'
        '      "sd": ""'
        '    }'
        '  },'
        '  "supportedFeatures": ""'
        '}'
    )

    request_data = json.loads(request_string)
    
    request_data["subscription"]["eventNotifyUri"] = callback_url

    response = requests.post(
        "http://upf2-service.open5gs.svc.cluster.local:4355/nupf-ee/v1/ee-subscriptions",
        json=request_data
    )
    sys.stderr.write(f"Subscription response: {response.status_code} - {response.text}\n")
if __name__ == "__main__":
    # Start the thread that handles incoming HTTP requests
    server_thread = threading.Thread(target=start_http_server, daemon=True)
    server_thread.start()

    # Perform the subscription
    subscribe()
    while True:
      time.sleep(3600)
