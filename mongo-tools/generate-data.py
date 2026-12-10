from open5gs import Open5GS
from collections import defaultdict
from logger import log
from ruamel.yaml import YAML
from copy import deepcopy
import argparse
from pathlib import Path
yaml = YAML()

######################### CONFIGURATION ###################################
DEFAULT_CONFIG = {
    "NUM_SLICES": 2,  # Number of network slices to create
    "NUM_COTS_SUBSCRIBERS": 0,  # Number of COTS subscribers
    "NUM_SAMPLE_SUBSCRIBERS": 0,  # Number of simulated subscribers
    "NUM_AUTO_GENERATED_SUBSCRIBERS": 20,  # Number of auto-generated subscribers (for MSD deployment only)
    "DEFAULT_UPLINK_SPEED": {"value": 15, "unit": Open5GS.Unit.Mbps},
    "DEFAULT_DOWNLINK_SPEED": {"value": 15, "unit": Open5GS.Unit.Mbps},
    "DEFAULT_QOS_INDEX": 9,
    "DEFAULT_ARP_VALUES": {
        "priority_level": 8,
        "pre_emption_capability": Open5GS.Status.DISABLED,
        "pre_emption_ƒavulnerability": Open5GS.Status.DISABLED,
    },
    "DEFAULT_KEY": "465B5CE8B199B49FAA5F0A2EE238A6BC",
    "DEFAULT_OPC": "E8ED289DEBA952E4283B54E88E6183CA",
    "DATA_DIR": "data",
    "SLICE_FILE_PATH": "data/slices.yaml",
    "SUBSCRIBER_FILE_PATH": "data/subscribers.yaml",
    "REGENERATE_SLICES": False,
}

######################### DATA STRUCTURES #################################
# Example slice and subscriber data for testing.
slice_data = {
    "slice_1": {
        "sst": 1,
        "sd": "000001",
        "default_indicator": True,
        "session": [
            {
                "name": "internet",
                "type": Open5GS.Type.IPv4,
                "pcc_rule": [],
                "ambr": {
                    "uplink": {"value": 1, "unit": Open5GS.Unit.Gbps},
                    "downlink": {"value": 1, "unit": Open5GS.Unit.Gbps},
                },
                "qos": {
                    "index": 9,
                    "arp": {
                        "priority_level": 8,
                        "pre_emption_capability": Open5GS.Status.DISABLED,
                        "pre_emption_vulnerability": Open5GS.Status.DISABLED,
                    },
                },
            }
        ],
    },
    "slice_2": {
        "sst": 2,
        "sd": "000002",
        "default_indicator": True,
        "session": [
            {
                "name": "streaming",
                "type": Open5GS.Type.IPv4,
                "pcc_rule": [],
                "ambr": {
                    "uplink": {"value": 15, "unit": Open5GS.Unit.Mbps},
                    "downlink": {"value": 15, "unit": Open5GS.Unit.Mbps},
                },
                "qos": {
                    "index": 7,
                    "arp": {
                        "priority_level": 8,
                        "pre_emption_capability": Open5GS.Status.DISABLED,
                        "pre_emption_vulnerability": Open5GS.Status.DISABLED,
                    },
                },
            }
        ],
    },
}
simulated_subscriber_data = {
        "subscriber_1": {
        "_id": "",
        "imsi": "001010000000001",
        "subscribed_rau_tau_timer": 12,
        "network_access_mode": 0,
        "subscriber_status": 0,
        "access_restriction_data": 32,
        "slice": [slice_data["slice_2"]],
        "ambr": {
            "uplink": {"value": 15, "unit": Open5GS.Unit.Mbps},
            "downlink": {"value": 15, "unit": Open5GS.Unit.Mbps},
        },
        "security": {
            "k": "465B5CE8B199B49FAA5F0A2EE238A6BC",
            "amf": "8000",
            "op": None,
            "opc": "E8ED289DEBA952E4283B54E88E6183CA",
        },
        "schema_version": 1,
        "__v": 0,
    },
    "subscriber_2": {
        "_id": "",
        "imsi": "001010000000002",
        "subscribed_rau_tau_timer": 12,
        "network_access_mode": 0,
        "subscriber_status": 0,
        "access_restriction_data": 32,
        "slice": [slice_data["slice_2"]],
        "ambr": {
            "uplink": {"value": 15, "unit": Open5GS.Unit.Mbps},
            "downlink": {"value": 15, "unit": Open5GS.Unit.Mbps},
        },
        "security": {
            "k": "B199B49F465B5CE8E238A6BCAA5F0A2E",
            "amf": "8000",
            "op": None,
            "opc": "283B54E8E8ED289D8E6183CAEBA952E4",
        },
        "schema_version": 1,
        "__v": 0,
    },

    "subscriber_3": {
        "_id": "",
        "imsi": "001010000000003",
        "subscribed_rau_tau_timer": 12,
        "network_access_mode": 0,
        "subscriber_status": 0,
        "access_restriction_data": 32,
        "slice": [slice_data["slice_2"]],
        "ambr": {
            "uplink": {"value": 15, "unit": Open5GS.Unit.Mbps},
            "downlink": {"value": 15, "unit": Open5GS.Unit.Mbps},
        },
        "security": {
            "k": "465B5CE8B199B49FAA5F0A2EE238A6BD",
            "amf": "8000",
            "op": None,
            "opc": "E8ED289DEBA952E4283B54E88E6183CB",
        },
        "schema_version": 1,
        "__v": 0,
    },
        "subscriber_4": {
        "_id": "",
        "imsi": "001010000000004",
        "subscribed_rau_tau_timer": 12,
        "network_access_mode": 0,
        "subscriber_status": 0,
        "access_restriction_data": 32,
        "slice": [slice_data["slice_2"]],
        "ambr": {
            "uplink": {"value": 15, "unit": Open5GS.Unit.Mbps},
            "downlink": {"value": 15, "unit": Open5GS.Unit.Mbps},
        },
        "security": {
            "k": "465B5CE8B199B49FAA5F0A2EE238A6BE",
            "amf": "8000",
            "op": None,
            "opc": "E8ED289DEBA952E4283B54E88E6183CC",
        },
        "schema_version": 1,
        "__v": 0,
    },
        "subscriber_5": {
        "_id": "",
        "imsi": "001010000000005",
        "subscribed_rau_tau_timer": 12,
        "network_access_mode": 0,
        "subscriber_status": 0,
        "access_restriction_data": 32,
        "slice": [slice_data["slice_2"]],
        "ambr": {
            "uplink": {"value": 15, "unit": Open5GS.Unit.Mbps},
            "downlink": {"value": 15, "unit": Open5GS.Unit.Mbps},
        },
        "security": {
            "k": "465B5CE8B199B49FAA5F0A2EE238A6BF",
            "amf": "8000",
            "op": None,
            "opc": "E8ED289DEBA952E4283B54E88E6183CD",
        },
        "schema_version": 1,
        "__v": 0,
    },
        "subscriber_6": {
        "_id": "",
        "imsi": "001010000000006",
        "subscribed_rau_tau_timer": 12,
        "network_access_mode": 0,
        "subscriber_status": 0,
        "access_restriction_data": 32,
        "slice": [slice_data["slice_2"]],
        "ambr": {
            "uplink": {"value": 15, "unit": Open5GS.Unit.Mbps},
            "downlink": {"value": 15, "unit": Open5GS.Unit.Mbps},
        },
        "security": {
            "k": "465B5CE8B199B49FAA5F0A2EE238A6C0",
            "amf": "8000",
            "op": None,
            "opc": "E8ED289DEBA952E4283B54E88E6183CE",
        },
        "schema_version": 1,
        "__v": 0,
    },
        "subscriber_7": {
        "_id": "",
        "imsi": "001010000000007",
        "subscribed_rau_tau_timer": 12,
        "network_access_mode": 0,
        "subscriber_status": 0,
        "access_restriction_data": 32,
        "slice": [slice_data["slice_2"]],
        "ambr": {
            "uplink": {"value": 15, "unit": Open5GS.Unit.Mbps},
            "downlink": {"value": 15, "unit": Open5GS.Unit.Mbps},
        },
        "security": {
            "k": "465B5CE8B199B49FAA5F0A2EE238A6C1",
            "amf": "8000",
            "op": None,
            "opc": "E8ED289DEBA952E4283B54E88E6183CF",
        },
        "schema_version": 1,
        "__v": 0,
    },
    "subscriber_8": {
        "_id": "",
        "imsi": "001010000000008",
        "subscribed_rau_tau_timer": 12,
        "network_access_mode": 0,
        "subscriber_status": 0,
        "access_restriction_data": 32,
        "slice": [slice_data["slice_2"]],
        "ambr": {
            "uplink": {"value": 15, "unit": Open5GS.Unit.Mbps},
            "downlink": {"value": 15, "unit": Open5GS.Unit.Mbps},
        },
        "security": {
            "k": "465B5CE8B199B49FAA5F0A2EE238A6C2",
            "amf": "8000",
            "op": None,
            "opc": "E8ED289DEBA952E4283B54E88E6183D0",
        },
        "schema_version": 1,
        "__v": 0,
    },
    "subscriber_9": {
        "_id": "",
        "imsi": "001010000000009",
        "subscribed_rau_tau_timer": 12,
        "network_access_mode": 0,
        "subscriber_status": 0,
        "access_restriction_data": 32,
        "slice": [slice_data["slice_2"]],
        "ambr": {
            "uplink": {"value": 15, "unit": Open5GS.Unit.Mbps},
            "downlink": {"value": 15, "unit": Open5GS.Unit.Mbps},
        },
        "security": {
            "k": "465B5CE8B199B49FAA5F0A2EE238A6C3",
            "amf": "8000",
            "op": None,
            "opc": "E8ED289DEBA952E4283B54E88E6183D1",
        },
        "schema_version": 1,
        "__v": 0,
    },
    "subscriber_10": {
        "_id": "",
        "imsi": "001010000000010",
        "subscribed_rau_tau_timer": 12,
        "network_access_mode": 0,
        "subscriber_status": 0,
        "access_restriction_data": 32,
        "slice": [slice_data["slice_2"]],
        "ambr": {
            "uplink": {"value": 15, "unit": Open5GS.Unit.Mbps},
            "downlink": {"value": 15, "unit": Open5GS.Unit.Mbps},
        },
        "security": {
            "k": "465B5CE8B199B49FAA5F0A2EE238A6C4",
            "amf": "8000",
            "op": None,
            "opc": "E8ED289DEBA952E4283B54E88E6183D2",
        },
        "schema_version": 1,
        "__v": 0,
    },
}
cots_subscriber_data = {
    "pixel_1": {
        "_id": "",
        "imsi": "001010000060592",
        "subscribed_rau_tau_timer": 12,
        "network_access_mode": 0,
        "subscriber_status": 0,
        "access_restriction_data": 32,
        "slice": [slice_data["slice_2"]],
        "ambr": {
            "uplink": {"value": 1, "unit": Open5GS.Unit.Gbps},
            "downlink": {"value": 1, "unit": Open5GS.Unit.Gbps},
        },
        "security": {
            "k": "1B9DC14B6E16A8FE83AA0E8A0AB56FCB",
            "amf": "8000",
            "op": None,
            "opc": "8CD505786285C50FEC35AD9D328816EA",
        },
        "schema_version": 1,
        "__v": 0,
    },
    "pixel_2": {
        "_id": "",
        "imsi": "001010000060594",
        "subscribed_rau_tau_timer": 12,
        "network_access_mode": 0,
        "subscriber_status": 0,
        "access_restriction_data": 32,
        "slice": [slice_data["slice_2"]],
        "ambr": {
            "uplink": {"value": 1, "unit": Open5GS.Unit.Gbps},
            "downlink": {"value": 1, "unit": Open5GS.Unit.Gbps},
        },
        "security": {
            "k": "6526B07605B6D5663FD947C5BA65D141",
            "amf": "8000",
            "op": None,
            "opc": "FA25065FAC14E0EB5196BAD382B72C09",
        },
        "schema_version": 1,
        "__v": 0,
    },

}
########################## Example PCC Rules (GBR) ###############################
voice_media_pcc = {
    "id": "voip-media",
    "precedence": 200,  
    "qos": {
        "index": 1, 
        "gbr": {  
            "uplink":   {"value": 64,  "unit": Open5GS.Unit.Kbps},
            "downlink": {"value": 64,  "unit": Open5GS.Unit.Kbps},
        },
        "mbr": {  # Max bit rate for the QoS Flow
            "uplink":   {"value": 128, "unit": Open5GS.Unit.Kbps},
            "downlink": {"value": 128, "unit": Open5GS.Unit.Kbps},
        },
        "arp": {  
            "priority_level": 2,
            "pre_emption_capability": Open5GS.Status.ENABLED,
            "pre_emption_vulnerability": Open5GS.Status.DISABLED,
        },
    },
    "flow": [
        {"direction": Open5GS.Direction.DOWNLINK,
         "description": "permit out 17 from any to assigned 16384-20000"},
        {"direction": Open5GS.Direction.UPLINK,
         "description": "permit out 17 from assigned to any 16384-20000"},
    ],
}
mc_video_pcc = {
    "id": "mc_video",
    "precedence": 200,  
    "qos": {
        "index": 67, 
        "gbr": {  
            "uplink":   {"value": 150,  "unit": Open5GS.Unit.Kbps},
            "downlink": {"value": 200,  "unit": Open5GS.Unit.Kbps},
        },
        "mbr": {  # Max bit rate for the QoS Flow
            "uplink":   {"value": 4000, "unit": Open5GS.Unit.Kbps},
            "downlink": {"value": 4000, "unit": Open5GS.Unit.Kbps},
        },
        "arp": {  
            "priority_level": 2,
            "pre_emption_capability": Open5GS.Status.ENABLED,
            "pre_emption_vulnerability": Open5GS.Status.DISABLED,
        },
    },
    "flow": [
         {"direction": Open5GS.Direction.DOWNLINK,
         "description": "permit out 6 from any 1-65535 to assigned 50020-50120"},
         {"direction": Open5GS.Direction.UPLINK,
         "description": "permit out 6 from assigned 50020-50120 to any 1-65535"},
    ],
}
gaming_pcc = {
    "id": "realtime-gaming",
    "precedence": 250,
    "qos": {
        "index": 3, 
        "gbr": {
            "uplink":   {"value": 5,  "unit": Open5GS.Unit.Mbps},
            "downlink": {"value": 10, "unit": Open5GS.Unit.Mbps},
        },
        "mbr": {
            "uplink":   {"value": 10, "unit": Open5GS.Unit.Mbps},
            "downlink": {"value": 20, "unit": Open5GS.Unit.Mbps},
        },
        "arp": {
            "priority_level": 4,
            "pre_emption_capability": Open5GS.Status.ENABLED,
            "pre_emption_vulnerability": Open5GS.Status.DISABLED,
        },
    },
    "flow": [
        {"direction": Open5GS.Direction.DOWNLINK,
         "description": "permit out 17 from any to assigned 27000-27999"},
        {"direction": Open5GS.Direction.UPLINK,
         "description": "permit out 17 from assigned to any 27000-27999"},
    ],
}

########################## Example PCC Rules (NON-GBR) ###############################
ims_signalling_pcc = {
    "id": "ims-signalling",
    "precedence": 100,
    "qos": {
        "index": 5,   
        "arp": {
            "priority_level": 1,
            "pre_emption_capability": Open5GS.Status.ENABLED,
            "pre_emption_vulnerability": Open5GS.Status.DISABLED,
        },
    },
    "flow": [
       
        {"direction": Open5GS.Direction.DOWNLINK, "description": "permit out 17 from any 5060-5061 to assigned 1-65535"},
        {"direction": Open5GS.Direction.UPLINK,   "description": "permit out 17 from assigned 1-65535 to any 5060-5061"},

        {"direction": Open5GS.Direction.DOWNLINK, "description": "permit out 6 from any 5060-5061 to assigned 1-65535"},
        {"direction": Open5GS.Direction.UPLINK,   "description": "permit out 6 from assigned 1-65535 to any 5060-5061"},
    ],
}

buffered_streaming_pcc = {
    "id": "buffered-streaming",
    "precedence": 400,  
    "qos": {
        "index": 9, 
        "arp": {
            "priority_level": 8,
            "pre_emption_capability": Open5GS.Status.DISABLED,
            "pre_emption_vulnerability": Open5GS.Status.ENABLED,
        },
    },
    "flow": [

        {"direction": Open5GS.Direction.DOWNLINK,
         "description": "permit out 6 from any to assigned 28000-28999"},
        {"direction": Open5GS.Direction.UPLINK,
         "description": "permit out 6 from assigned to any 28000-28999"},
    ],
}
######################### HELPER FUNCTIONS #################################
def slice_with_pcc(slice_temp, pcc_by_session):
    s = deepcopy(slice_temp)
    for sess in s.get("session", []):
        rules = list(sess.get("pcc_rule", []))
        name = sess.get("name")
        if pcc_by_session.get(name):
            rules += deepcopy(pcc_by_session[name])
        sess["pcc_rule"] = rules
    return s


def convert_defaultdict_to_dict(obj):
    """Recursively converts defaultdict to dict."""
    if isinstance(obj, defaultdict):
        obj = dict(obj)  # Convert the defaultdict to a regular dict
    if isinstance(obj, dict):
        for key, value in obj.items():
            obj[key] = convert_defaultdict_to_dict(value)  # Recursively convert nested defaultdicts
    return obj

def load_existing_data():
    """Load existing slice and subscriber data if available."""
    global slice_data, simulated_subscriber_data, cots_subscriber_data
    if DEFAULT_CONFIG["REGENERATE_SLICES"]:
        log.info("Ignoring existing slice data and regenerating slices from configured defaults.")
    else:
        try:
            with open(DEFAULT_CONFIG["SLICE_FILE_PATH"], "r") as file:
                slice_data = yaml.load(file)
        except FileNotFoundError:
            log.warning(f"No existing slice data found at {DEFAULT_CONFIG['SLICE_FILE_PATH']}")

    try:
        with open(DEFAULT_CONFIG["SUBSCRIBER_FILE_PATH"], "r") as file:
            subscribers = yaml.load(file)
    except FileNotFoundError:
        log.warning(f"No existing subscriber data found at {DEFAULT_CONFIG['SUBSCRIBER_FILE_PATH']}")

def generate_slice_data(slice_number, qos_index=DEFAULT_CONFIG["DEFAULT_QOS_INDEX"]):
    slice_name = f"slice_{slice_number}"
    sd = f"{slice_number:06x}"
    session_name = f"dnn{slice_number}"

    return {
        slice_name: {
            "sst": slice_number,
            "sd": sd,
            "default_indicator": True,
            "session": [
                {
                    "name": session_name,
                    "type": Open5GS.Type.IPv4,
                    "pcc_rule": [],
                    "ambr": {
                        "uplink": DEFAULT_CONFIG["DEFAULT_UPLINK_SPEED"],
                        "downlink": DEFAULT_CONFIG["DEFAULT_DOWNLINK_SPEED"],
                    },
                    "qos": {"index": qos_index, "arp": DEFAULT_CONFIG["DEFAULT_ARP_VALUES"]},
                }
            ],
        }
    }

def create_slices(num_slices):
    """Create slices based on the number specified and add to slice_data."""
    last_slice_number = max(slice_data.keys(), key=lambda x: int(x.split("_")[1]), default="slice_0")
    starting_slice_number = int(last_slice_number.split("_")[1]) + 1

    for i in range(starting_slice_number, starting_slice_number + num_slices):
        slice_data.update(generate_slice_data(i))

def generate_subscriber_data(slice_name, subscriber_index, pcc_by_session):
    slice_info = slice_with_pcc(slice_data[slice_name], pcc_by_session)
    slice_number = int(slice_name.split("_")[1])
    subscriber_name = f"subscriber_{slice_number}{subscriber_index:02d}"

    padding_length = 15 - len(f"00101{slice_name.split('_')[1]}{subscriber_index:02d}")
    imsi = f"00101{'0' * padding_length}{slice_name.split('_')[1]}{subscriber_index:02d}"

    return {
        subscriber_name: {
            "_id": "",
            "imsi": imsi,
            "subscribed_rau_tau_timer": 12,
            "network_access_mode": 0,
            "subscriber_status": 0,
            "access_restriction_data": 32,
            "slice": [slice_info],
            "ambr": {
                "uplink": DEFAULT_CONFIG["DEFAULT_UPLINK_SPEED"],
                "downlink": DEFAULT_CONFIG["DEFAULT_DOWNLINK_SPEED"],
            },
            "security": {
                "k": DEFAULT_CONFIG["DEFAULT_KEY"],
                "amf": "8000",
                "op": None,
                "opc": DEFAULT_CONFIG["DEFAULT_OPC"],
            },
            "schema_version": 1,
            "__v": 0,
        }
    }

def create_auto_generated_subscribers():
    """Create subscribers and assign them to slices in a round-robin fashion."""
    subscribers = {}

    num_auto_generated_subscribers = DEFAULT_CONFIG["NUM_AUTO_GENERATED_SUBSCRIBERS"]

    if num_auto_generated_subscribers > 0:
        log.info(f"Generating {num_auto_generated_subscribers} auto generated subscribers ...")

        num_slices = DEFAULT_CONFIG["NUM_SLICES"]
        # slice_counter = 0
        subscriber_assignments = defaultdict(list)
        for i in range(1, num_auto_generated_subscribers + 1):
            # slice_index = slice_counter % num_slices + 1
            slice_index = 2
            slice_name = f"slice_{slice_index}"
            global gaming_pcc
            global voice_media_pcc
            global ims_signalling_pcc
            global buffered_streaming_pcc

            pcc_by_session = { "streaming" :  [voice_media_pcc, gaming_pcc, ims_signalling_pcc, buffered_streaming_pcc]}

            subscriber_index = len(subscriber_assignments[slice_name]) + 1
            subscriber_assignments[slice_name].append(subscriber_index)
            subscriber = generate_subscriber_data(slice_name, subscriber_index, pcc_by_session)
            subscribers.update(subscriber)
            # slice_counter += 1

    return subscribers

def create_cots_subscribers(subscribers):
    num_cots_subscribers = DEFAULT_CONFIG["NUM_COTS_SUBSCRIBERS"]
    if num_cots_subscribers > 0:
        log.info(f"Adding {num_cots_subscribers} COTS subscribers ...")
        from itertools import islice
        for key, value in islice(cots_subscriber_data.items(), num_cots_subscribers):
            subscribers[key] = value

def create_simulated_subscribers(subscribers):
    num_simulated_subscribers = DEFAULT_CONFIG["NUM_SAMPLE_SUBSCRIBERS"]
    if  num_simulated_subscribers > 0:
        log.info(f"Adding {num_simulated_subscribers} sample subscribers ...")
        from itertools import islice
        for key, value in islice(simulated_subscriber_data.items(), num_simulated_subscribers):
            global gaming_pcc
            global voice_media_pcc

            # ims_signalling_pcc, buffered_streaming_pcc
            pcc_by_session = { "streaming" :  [voice_media_pcc, gaming_pcc]}
            slice_list = list(value.get("slice", []))
            slice_info = slice_list[0]
            slice_info = slice_with_pcc(slice_info, pcc_by_session)
            value["slice"][0] = slice_info
            subscribers[key] = value



######################### MAIN SCRIPT ###################################

def main():
    log.info("Loading existing data...")
    load_existing_data()

    log.info(f"Creating {DEFAULT_CONFIG['NUM_SLICES']} slices ...")
    slices_to_generate = DEFAULT_CONFIG["NUM_SLICES"] - len(slice_data)
    log.info(f"Generating {slices_to_generate} new slices...")
    create_slices(slices_to_generate)

    log.info(f"Saving slices to {DEFAULT_CONFIG['SLICE_FILE_PATH']}")
    with open(DEFAULT_CONFIG["SLICE_FILE_PATH"], "w") as file:
        yaml.dump(slice_data, file)

    subscribers = create_auto_generated_subscribers()
    create_cots_subscribers(subscribers)
    create_simulated_subscribers(subscribers)

    log.info(f"Saving subscribers to {DEFAULT_CONFIG['SUBSCRIBER_FILE_PATH']}")
    with open(DEFAULT_CONFIG["SUBSCRIBER_FILE_PATH"], "w") as file:
        yaml.dump(subscribers, file)

    log.info("Slice and subscriber creation complete.")

def parse_args():
    parser = argparse.ArgumentParser(description="Generate Open5GS slice and subscriber data.")
    parser.add_argument(
        "--num-auto-generated-subscribers",
        type=int,
        default=DEFAULT_CONFIG["NUM_AUTO_GENERATED_SUBSCRIBERS"],
        help="Number of auto-generated subscribers to create."
    )
    parser.add_argument(
        "--num-cots-subscribers",
        type=int,
        default=DEFAULT_CONFIG["NUM_COTS_SUBSCRIBERS"],
        help="Number of COTS subscribers to include."
    )
    parser.add_argument(
        "--num-sample-subscribers",
        type=int,
        default=DEFAULT_CONFIG["NUM_SAMPLE_SUBSCRIBERS"],
        help="Number of sample subscribers to include."
    )
    parser.add_argument(
        "--num-slices",
        type=int,
        default=DEFAULT_CONFIG["NUM_SLICES"],
        help="Number of slices to keep in the generated slice data."
    )
    parser.add_argument(
        "--subscribers-file",
        type=Path,
        default=Path(DEFAULT_CONFIG["SUBSCRIBER_FILE_PATH"]),
        help="Output YAML path for generated subscribers."
    )
    parser.add_argument(
        "--slices-file",
        type=Path,
        default=Path(DEFAULT_CONFIG["SLICE_FILE_PATH"]),
        help="Output YAML path for generated slices."
    )
    parser.add_argument(
        "--regenerate-slices",
        action="store_true",
        help="Ignore an existing slices YAML file and recreate slices from this script's defaults."
    )
    return parser.parse_args()

if __name__ == "__main__":
    args = parse_args()
    DEFAULT_CONFIG["NUM_AUTO_GENERATED_SUBSCRIBERS"] = args.num_auto_generated_subscribers
    DEFAULT_CONFIG["NUM_COTS_SUBSCRIBERS"] = args.num_cots_subscribers
    DEFAULT_CONFIG["NUM_SAMPLE_SUBSCRIBERS"] = args.num_sample_subscribers
    DEFAULT_CONFIG["NUM_SLICES"] = args.num_slices
    DEFAULT_CONFIG["SUBSCRIBER_FILE_PATH"] = str(args.subscribers_file)
    DEFAULT_CONFIG["SLICE_FILE_PATH"] = str(args.slices_file)
    DEFAULT_CONFIG["REGENERATE_SLICES"] = args.regenerate_slices
    main()
