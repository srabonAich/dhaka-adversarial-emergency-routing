from typing import List, Dict, Any

# Prominent Dhaka Landmark coordinates for realistic incident sampling and GIS context
DHAKA_LANDMARKS: List[Dict[str, Any]] = [
    {"name": "Shahbagh Intersection", "area": "Shahbagh", "lat": 23.7383, "lng": 90.3958},
    {"name": "Dhanmondi Lake & Rd 27", "area": "Dhanmondi", "lat": 23.7525, "lng": 90.3752},
    {"name": "Farmgate Junction", "area": "Farmgate", "lat": 23.7570, "lng": 90.3880},
    {"name": "Mirpur 10 Circle", "area": "Mirpur", "lat": 23.8069, "lng": 90.3687},
    {"name": "Gulshan 2 Circle", "area": "Gulshan", "lat": 23.7925, "lng": 90.4167},
    {"name": "Banani Road 11", "area": "Banani", "lat": 23.7937, "lng": 90.4042},
    {"name": "Motijheel Commercial Area", "area": "Motijheel", "lat": 23.7330, "lng": 90.4172},
    {"name": "Uttara Sector 7 Plaza", "area": "Uttara", "lat": 23.8728, "lng": 90.3984},
    {"name": "Mohammadpur Town Hall", "area": "Mohammadpur", "lat": 23.7658, "lng": 90.3584},
    {"name": "Badda Link Road", "area": "Badda", "lat": 23.7785, "lng": 90.4255},
    {"name": "Tejgaon Industrial Area", "area": "Tejgaon", "lat": 23.7600, "lng": 90.3980},
    {"name": "Mohakhali Wireless Gate", "area": "Mohakhali", "lat": 23.7780, "lng": 90.4010},
    {"name": "Bashundhara R/A Gate", "area": "Bashundhara", "lat": 23.8150, "lng": 90.4280},
    {"name": "Rampura Bridge", "area": "Rampura", "lat": 23.7610, "lng": 90.4210},
    {"name": "Old Dhaka Sadarghat", "area": "Old Dhaka", "lat": 23.7100, "lng": 90.4110},
    {"name": "Kawran Bazar SAARC Fountain", "area": "Kawran Bazar", "lat": 23.7500, "lng": 90.3930},
    {"name": "Gabtoli Bus Terminal", "area": "Gabtoli", "lat": 23.7840, "lng": 90.3450},
    {"name": "Hatirjheel Amphitheater", "area": "Hatirjheel", "lat": 23.7675, "lng": 90.4120},
    {"name": "Bijoy Sarani Intersection", "area": "Bijoy Sarani", "lat": 23.7640, "lng": 90.3870},
    {"name": "Agargaon Metro Station", "area": "Agargaon", "lat": 23.7780, "lng": 90.3780},
    {"name": "Malibagh Railgate", "area": "Malibagh", "lat": 23.7550, "lng": 90.4150},
]

# EXACT 30 Real Dhaka Emergency Resource Centers
# Strictly covers 9 Hospitals, 5 Fire Stations, 10 Police/RAB Stations, and 6 Relief Centers
REAL_DHAKA_RESOURCE_CENTERS: List[Dict[str, Any]] = [
    # -------------------------------------------------------------------------
    # Hospitals (9 Centers — Primary: Ambulance)
    # -------------------------------------------------------------------------
    {
        "id": "RC-DMCH",
        "name": "Dhaka Medical College Hospital (DMCH)",
        "category_type": "Hospital",
        "area": "Shahbagh",
        "lat": 23.7257,
        "lng": 90.3971,
        "operational": True,
        "base_inventory": {
            "Ambulance": {"cap": 14, "cost": 150.0, "tags": ["ICU Support", "Trauma Unit", "Basic Transport"]},
            "Rescue Team": {"cap": 3, "cost": 280.0, "tags": ["Medical Triage"]}
        }
    },
    {
        "id": "RC-BSMMU",
        "name": "BSMMU (PG Hospital), Shahbagh",
        "category_type": "Hospital",
        "area": "Shahbagh",
        "lat": 23.7395,
        "lng": 90.3940,
        "operational": True,
        "base_inventory": {
            "Ambulance": {"cap": 10, "cost": 160.0, "tags": ["Specialized Care", "Emergency Transport"]}
        }
    },
    {
        "id": "RC-SQUARE",
        "name": "Square Hospital, Panthapath",
        "category_type": "Hospital",
        "area": "Panthapath",
        "lat": 23.7528,
        "lng": 90.3816,
        "operational": True,
        "base_inventory": {
            "Ambulance": {"cap": 10, "cost": 220.0, "tags": ["Cardiac Ambulance", "Trauma Life Support"]}
        }
    },
    {
        "id": "RC-UNITED",
        "name": "United Hospital, Gulshan",
        "category_type": "Hospital",
        "area": "Gulshan",
        "lat": 23.8047,
        "lng": 90.4157,
        "operational": True,
        "base_inventory": {
            "Ambulance": {"cap": 8, "cost": 240.0, "tags": ["ICU Ambulance", "Rapid Medical Transit"]}
        }
    },
    {
        "id": "RC-KURMITOLA-GEN",
        "name": "Kurmitola General Hospital, Cantonment",
        "category_type": "Hospital",
        "area": "Cantonment / Airport Rd",
        "lat": 23.8193,
        "lng": 90.4094,
        "operational": True,
        "base_inventory": {
            "Ambulance": {"cap": 12, "cost": 160.0, "tags": ["Armed Forces Support", "Isolation Unit"]},
            "Rescue Team": {"cap": 4, "cost": 260.0, "tags": ["Military Medical Squad"]}
        }
    },
    {
        "id": "RC-BD-MULTICARE",
        "name": "Bangladesh Multicare Hospital, West Rampura",
        "category_type": "Hospital",
        "area": "West Rampura (DIT Rd)",
        "lat": 23.7607,
        "lng": 90.4192,
        "operational": True,
        "base_inventory": {
            "Ambulance": {"cap": 6, "cost": 170.0, "tags": ["Standard Ambulance", "Emergency Transport"]}
        }
    },
    {
        "id": "RC-KHIDMAH",
        "name": "Khidmah Hospital Pvt. Ltd., Khilgaon",
        "category_type": "Hospital",
        "area": "Khilgaon (Bishwa Rd)",
        "lat": 23.7513,
        "lng": 90.4221,
        "operational": True,
        "base_inventory": {
            "Ambulance": {"cap": 6, "cost": 160.0, "tags": ["First Response Ambulance"]}
        }
    },
    {
        "id": "RC-AMZ",
        "name": "AMZ Hospital Ltd., Uttar Badda",
        "category_type": "Hospital",
        "area": "Uttar Badda (Progati Sarani)",
        "lat": 23.7843,
        "lng": 90.4260,
        "operational": True,
        "base_inventory": {
            "Ambulance": {"cap": 8, "cost": 175.0, "tags": ["Life Support", "Accident Response"]}
        }
    },
    {
        "id": "RC-IMPULSE",
        "name": "Impulse Hospital, Tejgaon Industrial Area",
        "category_type": "Hospital",
        "area": "Tejgaon",
        "lat": 23.7678,
        "lng": 90.3988,
        "operational": True,
        "base_inventory": {
            "Ambulance": {"cap": 8, "cost": 190.0, "tags": ["Critical Care Transport"]}
        }
    },

    # -------------------------------------------------------------------------
    # Fire Brigade & Rescue Stations (5 Centers — Fire Brigade, Rescue Team)
    # -------------------------------------------------------------------------
    {
        "id": "RC-SIDDIQUE-FS",
        "name": "Fire Service & Civil Defence HQ, Siddique Bazar",
        "category_type": "Fire",
        "area": "Fulbaria / Siddique Bazar",
        "lat": 23.7224,
        "lng": 90.4062,
        "operational": True,
        "base_inventory": {
            "Fire Brigade": {"cap": 12, "cost": 400.0, "tags": ["Turntable Ladder", "Chemical Foam Unit", "Heavy Water Tender"]},
            "Rescue Team": {"cap": 8, "cost": 320.0, "tags": ["Urban Search & Rescue", "Collapsed Structure Specialist"]},
            "Ambulance": {"cap": 4, "cost": 140.0, "tags": ["Fire Service Medic"]}
        }
    },
    {
        "id": "RC-MIRPUR-FS",
        "name": "Mirpur Fire Station & Training Complex",
        "category_type": "Fire",
        "area": "Mirpur-10",
        "lat": 23.8046,
        "lng": 90.3631,
        "operational": True,
        "base_inventory": {
            "Fire Brigade": {"cap": 8, "cost": 380.0, "tags": ["Hydraulic Snorkel", "Water Tender"]},
            "Rescue Team": {"cap": 6, "cost": 310.0, "tags": ["Industrial Zone Rescue", "Boat Squad"]},
            "Ambulance": {"cap": 4, "cost": 150.0, "tags": ["Burn & Trauma Transport"]}
        }
    },
    {
        "id": "RC-TEJGAON-FS",
        "name": "Tejgaon Fire Station, Tejgaon",
        "category_type": "Fire",
        "area": "Tejgaon",
        "lat": 23.7640,
        "lng": 90.3917,
        "operational": True,
        "base_inventory": {
            "Fire Brigade": {"cap": 9, "cost": 390.0, "tags": ["Chemical Fire Unit", "Heavy Water Tender"]},
            "Rescue Team": {"cap": 5, "cost": 300.0, "tags": ["Heavy Hydraulic Rescue"]},
            "Ambulance": {"cap": 3, "cost": 150.0, "tags": ["Emergency Medic"]}
        }
    },
    {
        "id": "RC-MOHAMMADPUR-FS",
        "name": "Mohammadpur Fire Station",
        "category_type": "Fire",
        "area": "Mohammadpur",
        "lat": 23.7658,
        "lng": 90.3584,
        "operational": True,
        "base_inventory": {
            "Fire Brigade": {"cap": 7, "cost": 370.0, "tags": ["Water Tender", "Ladder Unit"]},
            "Rescue Team": {"cap": 4, "cost": 290.0, "tags": ["Flood & Cyclone Rescue"]}
        }
    },
    {
        "id": "RC-BARIDHARA-FS",
        "name": "Baridhara / Gulshan Fire Station",
        "category_type": "Fire",
        "area": "Baridhara",
        "lat": 23.7985,
        "lng": 90.4240,
        "operational": True,
        "base_inventory": {
            "Fire Brigade": {"cap": 8, "cost": 380.0, "tags": ["High-Rise Snorkel", "Water Tender"]},
            "Rescue Team": {"cap": 5, "cost": 300.0, "tags": ["Urban Search Squad"]}
        }
    },

    # -------------------------------------------------------------------------
    # Police Stations & RAB Centers (10 Centers — Police Personnel, Rescue Team)
    # -------------------------------------------------------------------------
    {
        "id": "RC-DHANMONDI-PS",
        "name": "Dhanmondi Police Station",
        "category_type": "Police",
        "area": "Dhanmondi",
        "lat": 23.7450,
        "lng": 90.3767,
        "operational": True,
        "base_inventory": {
            "Police Personnel": {"cap": 20, "cost": 90.0, "tags": ["Patrol Squad", "Rapid Incident Team"]},
            "Rescue Team": {"cap": 2, "cost": 220.0, "tags": ["First Response"]}
        }
    },
    {
        "id": "RC-GULSHAN-PS",
        "name": "Gulshan Police Station",
        "category_type": "Police",
        "area": "Gulshan",
        "lat": 23.7914,
        "lng": 90.4153,
        "operational": True,
        "base_inventory": {
            "Police Personnel": {"cap": 22, "cost": 100.0, "tags": ["Diplomatic Zone Security", "Armed Escort"]}
        }
    },
    {
        "id": "RC-TEJGAON-PS",
        "name": "Tejgaon Police Station",
        "category_type": "Police",
        "area": "Tejgaon",
        "lat": 23.7639,
        "lng": 90.3917,
        "operational": True,
        "base_inventory": {
            "Police Personnel": {"cap": 24, "cost": 95.0, "tags": ["Crime Prevention", "Highway Patrol"]}
        }
    },
    {
        "id": "RC-MIRPUR-PS",
        "name": "Mirpur Model Police Station",
        "category_type": "Police",
        "area": "Mirpur",
        "lat": 23.8040,
        "lng": 90.3635,
        "operational": True,
        "base_inventory": {
            "Police Personnel": {"cap": 25, "cost": 90.0, "tags": ["Community Police", "Crowd Control"]}
        }
    },
    {
        "id": "RC-RAB-2",
        "name": "RAB-2 Headquarters, Agargaon",
        "category_type": "Police",
        "area": "Agargaon",
        "lat": 23.7792,
        "lng": 90.3737,
        "operational": True,
        "base_inventory": {
            "Police Personnel": {"cap": 26, "cost": 110.0, "tags": ["Special Weapons & Tactics", "Rapid Action"]},
            "Rescue Team": {"cap": 6, "cost": 290.0, "tags": ["Tactical Rescue Squad"]}
        }
    },
    {
        "id": "RC-RAMPURA-PS",
        "name": "Rampura Police Station",
        "category_type": "Police",
        "area": "Rampura",
        "lat": 23.7612,
        "lng": 90.4207,
        "operational": True,
        "base_inventory": {
            "Police Personnel": {"cap": 18, "cost": 90.0, "tags": ["Sector Patrol", "Traffic Unit"]}
        }
    },
    {
        "id": "RC-BADDA-PS",
        "name": "Badda Police Station",
        "category_type": "Police",
        "area": "Badda",
        "lat": 23.7767,
        "lng": 90.4258,
        "operational": True,
        "base_inventory": {
            "Police Personnel": {"cap": 20, "cost": 90.0, "tags": ["Emergency Patrol", "Mobile Unit"]}
        }
    },
    {
        "id": "RC-KHILGAON-PS",
        "name": "Khilgaon Police Station",
        "category_type": "Police",
        "area": "Khilgaon",
        "lat": 23.7508,
        "lng": 90.4264,
        "operational": True,
        "base_inventory": {
            "Police Personnel": {"cap": 18, "cost": 90.0, "tags": ["Sector Patrol", "Emergency Unit"]}
        }
    },
    {
        "id": "RC-RAB-HQ",
        "name": "RAB Headquarters, Kurmitola",
        "category_type": "Police",
        "area": "Kurmitola",
        "lat": 23.8510,
        "lng": 90.4088,
        "operational": True,
        "base_inventory": {
            "Police Personnel": {"cap": 30, "cost": 120.0, "tags": ["Elite Task Force", "Helicopter Response Unit"]},
            "Rescue Team": {"cap": 8, "cost": 300.0, "tags": ["Special Operations Rescue"]}
        }
    },
    {
        "id": "RC-RAB-3",
        "name": "RAB-3 Office, Hatirjheel Corridor",
        "category_type": "Police",
        "area": "Hatirjheel",
        "lat": 23.7530,
        "lng": 90.4070,
        "operational": True,
        "base_inventory": {
            "Police Personnel": {"cap": 22, "cost": 105.0, "tags": ["Rapid Strike", "Waterway Patrol"]},
            "Rescue Team": {"cap": 4, "cost": 270.0, "tags": ["Hatirjheel Water Rescue"]}
        }
    },

    # -------------------------------------------------------------------------
    # Relief & Disaster Response Centers (6 Centers — Relief Team, Rescue Team)
    # -------------------------------------------------------------------------
    {
        "id": "RC-RED-CRESCENT",
        "name": "Bangladesh Red Crescent Society National HQ",
        "category_type": "Relief",
        "area": "Moghbazar",
        "lat": 23.7539,
        "lng": 90.4017,
        "operational": True,
        "base_inventory": {
            "Relief Team": {"cap": 15, "cost": 140.0, "tags": ["Emergency Food & Water", "Shelter Kits", "Medical Relief"]},
            "Rescue Team": {"cap": 8, "cost": 260.0, "tags": ["Volunteer Disaster Responders"]}
        }
    },
    {
        "id": "RC-DDM",
        "name": "Department of Disaster Management (DDM)",
        "category_type": "Relief",
        "area": "Mohakhali",
        "lat": 23.7781,
        "lng": 90.4055,
        "operational": True,
        "base_inventory": {
            "Relief Team": {"cap": 20, "cost": 130.0, "tags": ["National Relief Stockpile", "Civil Protection Supplies"]},
            "Rescue Team": {"cap": 10, "cost": 270.0, "tags": ["Disaster Emergency Operations"]}
        }
    },
    {
        "id": "RC-ISLAMIC-RELIEF",
        "name": "Islamic Relief Bangladesh, Baridhara",
        "category_type": "Relief",
        "area": "Baridhara (Block K, Rd 10)",
        "lat": 23.8028,
        "lng": 90.4218,
        "operational": True,
        "base_inventory": {
            "Relief Team": {"cap": 12, "cost": 135.0, "tags": ["Emergency Food Aid", "Water Sanitation Kits"]},
            "Rescue Team": {"cap": 4, "cost": 250.0, "tags": ["Community Rescue Volunteers"]}
        }
    },
    {
        "id": "RC-MUSLIM-AID",
        "name": "Muslim Aid - UK, Banani",
        "category_type": "Relief",
        "area": "Banani (Block J, Rd 27)",
        "lat": 23.7944,
        "lng": 90.4063,
        "operational": True,
        "base_inventory": {
            "Relief Team": {"cap": 10, "cost": 140.0, "tags": ["Medical Supplies", "Temporary Shelter"]}
        }
    },
    {
        "id": "RC-AHSANIA-MISSION",
        "name": "Dhaka Ahsania Mission, Dhanmondi",
        "category_type": "Relief",
        "area": "Dhanmondi (Rd 12)",
        "lat": 23.7495,
        "lng": 90.3761,
        "operational": True,
        "base_inventory": {
            "Relief Team": {"cap": 12, "cost": 130.0, "tags": ["Hot Meals", "Emergency Relief Depot"]},
            "Rescue Team": {"cap": 4, "cost": 240.0, "tags": ["Disaster Support Squad"]}
        }
    },
    {
        "id": "RC-AMAN",
        "name": "AMAN, Mohammadpur (Dhaka Uddyan)",
        "category_type": "Relief",
        "area": "Mohammadpur (Dhaka Uddyan)",
        "lat": 23.7675,
        "lng": 90.3465,
        "operational": True,
        "base_inventory": {
            "Relief Team": {"cap": 10, "cost": 130.0, "tags": ["Community Outreach", "Essential Supplies"]},
            "Rescue Team": {"cap": 5, "cost": 250.0, "tags": ["Lowland Flood Evacuation"]}
        }
    }
]

# Alias for backwards compatibility
RAW_RESOURCE_CENTERS = REAL_DHAKA_RESOURCE_CENTERS
