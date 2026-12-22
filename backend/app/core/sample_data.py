"""Clearly labelled Sprint 1 sample messages and demo analytics datasets.

Contains exactly 10 sample messages (5 genuine, 5 fraudulent) tailored for the
Sprintathon C-I problem statement: "The Prize Message".
"""

SAMPLE_MESSAGES = [
    # --- 5 Genuine Messages ---
    {
        "id": "gen-1",
        "title": "Team Standup Reminder",
        "channel": "WhatsApp",
        "expected_label": "genuine",
        "sender": "Ananya (Project Lead)",
        "content": (
            "Hi team, quick reminder that our Sprintathon review meeting is at 4:00 PM today "
            "in Lab 204. Please bring your slide deck and test demo notes. No need to reply if "
            "you are already on the calendar invite."
        ),
    },
    {
        "id": "gen-2",
        "title": "Parcel Delivery Update",
        "channel": "SMS",
        "expected_label": "genuine",
        "sender": "BlueDart-Info",
        "content": (
            "Your package #BD482910 has been shipped and is scheduled for delivery tomorrow "
            "between 10:00 AM and 6:00 PM. You can view status anytime inside the official app "
            "or on bluedart.com. We never ask for payment over chat."
        ),
    },
    {
        "id": "gen-3",
        "title": "Clinic Appointment Confirmation",
        "channel": "SMS",
        "expected_label": "genuine",
        "sender": "CityCareClinic",
        "content": (
            "Appointment confirmed with Dr. Meera Nair on Friday, 10:30 AM at CityCare Clinic, "
            "Room 12. Please arrive 10 minutes early and carry your patient ID card. Call our "
            "front desk at 044-24501920 to reschedule."
        ),
    },
    {
        "id": "gen-4",
        "title": "University Library Return Notice",
        "channel": "Email",
        "expected_label": "genuine",
        "sender": "library@campus.edu",
        "content": (
            "Dear Student, this is a friendly notice that 'Introduction to Cybersecurity' is due "
            "in 3 days. You may renew it online through your student library portal during "
            "working hours. Thank you for returning books on time."
        ),
    },
    {
        "id": "gen-5",
        "title": "Bank Monthly Statement Ready",
        "channel": "Email",
        "expected_label": "genuine",
        "sender": "statements@nationalbank.example",
        "content": (
            "Your monthly account statement for November is now ready to view. For your safety, "
            "this email does not contain any login links. Please open your official banking app "
            "or type the bank website address directly into your browser."
        ),
    },
    # --- 5 Fraudulent Messages ---
    {
        "id": "fraud-1",
        "title": "Lucky Draw Cash Prize Scam",
        "channel": "WhatsApp",
        "expected_label": "fraudulent",
        "sender": "+91-98XXX-00412",
        "content": (
            "CONGRATULATIONS! You have WON Rs. 5,00,000 in the Grand Lucky Draw Prize! "
            "Act NOW within 15 minutes to claim your prize by paying a small processing fee of "
            "Rs. 1,999. Click here immediately: http://claim-prize-reward.xyz/win and send your "
            "OTP to verify your bank account."
        ),
    },
    {
        "id": "fraud-2",
        "title": "Urgent KYC Account Suspension",
        "channel": "SMS",
        "expected_label": "fraudulent",
        "sender": "VK-KYC-ALRT",
        "content": (
            "URGENT ALERT: Your bank account will be suspended today due to expired KYC! "
            "Verify your identity immediately using this link: http://bank-kyc-update.top/login "
            "and enter your card number, CVV, and password to avoid permanent account block."
        ),
    },
    {
        "id": "fraud-3",
        "title": "WhatsApp Lottery Winner Notice",
        "channel": "WhatsApp",
        "expected_label": "fraudulent",
        "sender": "+44-70XXX-88219",
        "content": (
            "Dear Winner, your mobile number was selected for a $25,000 international lottery "
            "gift voucher! Keep this strictly confidential and do not tell anyone. Transfer the "
            "registration charge via UPI or wire transfer within 2 hours to unlock your reward: "
            "http://bit.ly/free-cash-claim-now"
        ),
    },
    {
        "id": "fraud-4",
        "title": "Fake Courier Customs Fee",
        "channel": "SMS",
        "expected_label": "fraudulent",
        "sender": "DL-PARCELX",
        "content": (
            "Final Notice: Your parcel is held at customs and requires immediate action. "
            "Pay a clearance fee of $12.50 right now to release delivery or it will be returned "
            "in 24 hours. Pay securely here: http://track-parcel-customs.click/pay-now"
        ),
    },
    {
        "id": "fraud-5",
        "title": "Phishing Security Breach Email",
        "channel": "Email",
        "expected_label": "fraudulent",
        "sender": "security-verify@support-alert.info",
        "content": (
            "Immediate Action Required: Unusual sign-in detected on your account. Your password "
            "expires in 30 minutes. Confirm your credentials and share the 6-digit verification "
            "code at http://secure-login-verify.vip/auth to prevent unauthorized access."
        ),
    },
]

DEMO_RISK_DISTRIBUTION = [
    {"label": "Genuine", "count": 58, "color": "#10B981"},
    {"label": "Suspicious", "count": 24, "color": "#F59E0B"},
    {"label": "High-Risk", "count": 18, "color": "#EF4444"},
]

DEMO_SCAM_CATEGORIES = [
    {"category": "Prize & Lottery", "count": 14},
    {"category": "Bank / KYC Phishing", "count": 11},
    {"category": "Fake Delivery Fees", "count": 8},
    {"category": "OTP / Credential Theft", "count": 6},
    {"category": "Impersonation", "count": 3},
]

DEMO_SCANNING_TRENDS = [
    {"period": "Mon", "genuine": 8, "suspicious": 3, "high_risk": 2},
    {"period": "Tue", "genuine": 9, "suspicious": 4, "high_risk": 3},
    {"period": "Wed", "genuine": 7, "suspicious": 2, "high_risk": 4},
    {"period": "Thu", "genuine": 10, "suspicious": 5, "high_risk": 2},
    {"period": "Fri", "genuine": 8, "suspicious": 4, "high_risk": 3},
    {"period": "Sat", "genuine": 9, "suspicious": 3, "high_risk": 2},
    {"period": "Sun", "genuine": 7, "suspicious": 3, "high_risk": 2},
]

DEMO_INITIAL_HISTORY = [
    {
        "id": "scan-1001",
        "timestamp": "2026-12-22T19:42:00Z",
        "channel": "WhatsApp",
        "snippet": "CONGRATULATIONS! You have WON Rs. 5,00,000 in the Grand Lucky Draw Prize!",
        "message": SAMPLE_MESSAGES[5]["content"],
        "risk_score": 96,
        "verdict": "high_risk",
        "category": "Prize & Lottery",
        "is_demo": True,
    },
    {
        "id": "scan-1002",
        "timestamp": "2026-12-22T18:15:00Z",
        "channel": "SMS",
        "snippet": "URGENT ALERT: Your bank account will be suspended today due to expired KYC!",
        "message": SAMPLE_MESSAGES[6]["content"],
        "risk_score": 94,
        "verdict": "high_risk",
        "category": "Bank / KYC Phishing",
        "is_demo": True,
    },
    {
        "id": "scan-1003",
        "timestamp": "2026-12-22T16:50:00Z",
        "channel": "WhatsApp",
        "snippet": "Hi team, quick reminder that our Sprintathon review meeting is at 4:00 PM today.",
        "message": SAMPLE_MESSAGES[0]["content"],
        "risk_score": 6,
        "verdict": "genuine",
        "category": "Normal Conversation",
        "is_demo": True,
    },
    {
        "id": "scan-1004",
        "timestamp": "2026-12-22T15:20:00Z",
        "channel": "SMS",
        "snippet": "Final Notice: Your parcel is held at customs and requires immediate action.",
        "message": SAMPLE_MESSAGES[8]["content"],
        "risk_score": 78,
        "verdict": "high_risk",
        "category": "Fake Delivery Fees",
        "is_demo": True,
    },
    {
        "id": "scan-1005",
        "timestamp": "2026-12-22T13:05:00Z",
        "channel": "Email",
        "snippet": "Your monthly account statement for November is now ready to view.",
        "message": SAMPLE_MESSAGES[4]["content"],
        "risk_score": 8,
        "verdict": "genuine",
        "category": "Account Notice",
        "is_demo": True,
    },
    {
        "id": "scan-1006",
        "timestamp": "2026-12-22T11:30:00Z",
        "channel": "WhatsApp",
        "snippet": "Limited-time cashback offer: confirm your email today to receive bonus points.",
        "message": (
            "Hi! There is a limited-time cashback offer available for your account. "
            "Confirm your email address today to claim bonus points before midnight."
        ),
        "risk_score": 52,
        "verdict": "suspicious",
        "category": "Prize & Lottery",
        "is_demo": True,
    },
    {
        "id": "scan-1007",
        "timestamp": "2026-12-22T09:10:00Z",
        "channel": "SMS",
        "snippet": "Your package #BD482910 has been shipped and is scheduled for delivery tomorrow.",
        "message": SAMPLE_MESSAGES[1]["content"],
        "risk_score": 9,
        "verdict": "genuine",
        "category": "Delivery Update",
        "is_demo": True,
    },
    {
        "id": "scan-1008",
        "timestamp": "2026-12-21T21:18:00Z",
        "channel": "Email",
        "snippet": "Immediate Action Required: Unusual sign-in detected on your account.",
        "message": SAMPLE_MESSAGES[9]["content"],
        "risk_score": 91,
        "verdict": "high_risk",
        "category": "OTP / Credential Theft",
        "is_demo": True,
    },
]
