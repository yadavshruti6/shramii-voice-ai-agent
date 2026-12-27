"""Mock data only — no real customers. 10 visits tomorrow, 3 technicians, 4 waitlist."""
from __future__ import annotations

VISIT_DATE = "2026-12-27"  # "tomorrow" relative to the 26 Dec 2026 assignment email
SLOTS = ["09:00", "11:00", "13:00", "15:00", "17:00"]  # 2-hour visit windows

TECHNICIANS = [
    {"id": "T1", "name": "Ravi Kumar", "skills": ["ac", "fridge", "cooler"], "area": "North"},
    {"id": "T2", "name": "Imran Sheikh", "skills": ["washing_machine", "geyser", "microwave"], "area": "Central"},
    {"id": "T3", "name": "Deepak Singh", "skills": ["ac", "fridge", "washing_machine", "geyser", "tv", "fan", "microwave", "cooler"], "area": "South"},
]

# keypress: "1" confirm, "2" cancel, "3" reschedule, other = wrong key, None = no answer
CUSTOMERS = [
    {"id": "C01", "name": "Asha Verma", "phone": "+91-9000000001", "appliance": "ac",
     "technician_id": "T1", "slot": "09:00", "keypress": "1",
     "free_text": "AC is not cooling at all. Address near City Mall, opposite the metro gate. 9 baje theek hai."},
    {"id": "C02", "name": "Rohan Mehta", "phone": "+91-9000000002", "appliance": "fridge",
     "technician_id": "T1", "slot": "11:00", "keypress": "1",
     "free_text": "Fridge mein thanda nahi ho raha, paani bhi tapak raha hai. Ghar school ke paas hai. Subah 11 baje aa jaiye."},
    {"id": "C03", "name": "Priya Nair", "phone": "+91-9000000003", "appliance": "washing_machine",
     "technician_id": "T2", "slot": "09:00", "keypress": "2",
     "free_text": "Sorry, I have to cancel tomorrow, we are travelling."},
    {"id": "C04", "name": "Karan Malhotra", "phone": "+91-9000000004", "appliance": "washing_machine",
     "technician_id": "T2", "slot": "11:00", "keypress": "3",
     "free_text": "Washing machine is making a loud noise. Please come at 3 baje instead. Landmark: near Green Park gate."},
    {"id": "C05", "name": "Sunita Devi", "phone": "+91-9000000005", "appliance": "geyser",
     "technician_id": "T2", "slot": "13:00", "keypress": "1",
     "free_text": "Geyser se jalne ki smell aa rahi hai, bahut urgent hai. Mandir ke saamne wala ghar hai."},
    {"id": "C06", "name": "Vikram Rao", "phone": "+91-9000000006", "appliance": "ac",
     "technician_id": "T3", "slot": "09:00", "keypress": None, "free_text": ""},
    {"id": "C07", "name": "Neha Gupta", "phone": "+91-9000000007", "appliance": "tv",
     "technician_id": "T3", "slot": "11:00", "keypress": "7", "free_text": ""},
    {"id": "C08", "name": "Arjun Singh", "phone": "+91-9000000008", "appliance": "fridge",
     "technician_id": "T3", "slot": "13:00", "keypress": "1",
     "free_text": "फ्रिज चालू नहीं हो रहा है। घर बस स्टॉप के पास है। दोपहर 1 बजे ठीक रहेगा। धन्यवाद।"},
    {"id": "C09", "name": "Meera Joshi", "phone": "+91-9000000009", "appliance": "microwave",
     "technician_id": "T2", "slot": "17:00", "keypress": "3",
     "free_text": "Microwave spark kar raha hai. Come sometime after lunch, maybe. Ghar hospital ke peeche hai."},
    {"id": "C10", "name": "Sanjay Patil", "phone": "+91-9000000010", "appliance": "ac",
     "technician_id": "T1", "slot": "13:00", "keypress": "1",
     "free_text": "AC leaking water. Near railway station. 1 baje confirm. Aur batao, visit fee kitni hai?"},
]

WAITLIST = [
    {"id": "W01", "name": "Divya Iyer", "phone": "+91-9000000101", "appliance": "washing_machine",
     "problem": "not spinning", "preferred_slot": "09:00", "landmark": "near lake gate"},
    {"id": "W02", "name": "Manoj Kumar", "phone": "+91-9000000102", "appliance": "ac",
     "problem": "not cooling", "preferred_slot": "09:00", "landmark": "opposite bus depot"},
    {"id": "W03", "name": "Kavita Sharma", "phone": "+91-9000000103", "appliance": "geyser",
     "problem": "no hot water", "preferred_slot": "11:00", "landmark": "near post office"},
    {"id": "W04", "name": "Rahul Verma", "phone": "+91-9000000104", "appliance": "fridge",
     "problem": "compressor noise", "preferred_slot": "13:00", "landmark": "near college gate"},
]
