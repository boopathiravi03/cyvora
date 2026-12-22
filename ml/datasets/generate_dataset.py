"""Synthetic dataset generator for CYVORA Sprint 2.

Generates a balanced, made-up English dataset (SMS, WhatsApp, Email) for scam and
phishing detection with strict template-group separation so train/validation/test
splits do NOT suffer template leakage.

Output files:
- ml/datasets/synthetic_messages.csv (exact schema: message_id,message,label,category,channel)
- ml/datasets/synthetic_messages_groups.csv (message_id,template_group,label,category,channel)
- ml/datasets/dataset_manifest.json (generation metadata & leakage-audit summary)

All content is 100% synthetic. No personal data, real brand credentials, or
Sprintathon sample test messages are included.
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

RANDOM_SEED = 42
DATASET_VERSION = "synthetic-v1.0"
DATASETS_DIR = Path(__file__).resolve().parent

# Slot pools — intentionally broad, generic, and synthetic (.example domains or clearly fake TLDs)
NAMES = [
    "Arun", "Meera", "Karthik", "Divya", "Sanjay", "Nisha", "Vikram", "Lakshmi",
    "Rohan", "Anjali", "Prakash", "Sneha", "Harish", "Kavya", "Deepak", "Pooja",
    "Nikhil", "Shruti", "Suresh", "Aarti", "Manoj", "Bhavna", "Ganesh", "Rekha",
    "Rahul", "Tara", "Varun", "Isha", "Kiran", "Maya", "Amit", "Neha",
]
SENDERS = [
    "the coordinator", "your project lead", "the clinic desk", "campus admin",
    "Prof. Rao", "Dr. Menon", "Coach Verma", "Ms. Iyer", "the HR team", "the store team",
]
BRANDS_SAFE = [
    "Riverbank Credit", "Northstar Parcel", "Greenleaf Pharmacy", "Brightpath Health",
    "MetroLib Portal", "Sunrise Utility", "Oakridge Academy", "Clearview Optical",
    "Harbor Courier", "Cedar Bank", "Apex Campus Store", "Cityline Transit",
]
BRANDS_FAKE = [
    "GlobalBank", "SwiftPay", "PrimeVault", "NationalTrust", "ExpressDrop",
    "SkyCourier", "MegaCash", "RoyalDraw", "TrustShield", "QuickWallet",
]
AMOUNTS_BIG = [
    "Rs. 50,000", "Rs. 1,25,000", "Rs. 3,00,000", "Rs. 7,50,000", "Rs. 10,00,000",
    "$1,500", "$5,000", "$12,000", "$25,000", "$50,000", "GBP 8,000", "EUR 15,000",
]
AMOUNTS_FEE = [
    "Rs. 499", "Rs. 999", "Rs. 1,499", "Rs. 2,500", "Rs. 3,200",
    "$9.99", "$14.50", "$29.00", "$45.00", "$75.00", "GBP 19.00",
]
AMOUNTS_SMALL = [
    "Rs. 180", "Rs. 320", "Rs. 640", "Rs. 1,200", "$18.40", "$34.00", "$52.75", "$89.00",
]
TIMES_URGENT = [
    "10 minutes", "15 minutes", "30 minutes", "1 hour", "2 hours", "3 hours", "6 hours",
    "midnight tonight", "end of day", "today at 5 PM",
]
TIMES_NORMAL = [
    "9:30 AM", "10:15 AM", "11:00 AM", "2:30 PM", "3:45 PM", "4:15 PM", "6:00 PM",
]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "tomorrow"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October"]
ROOMS = ["Room 104", "Lab 202", "Hall B", "Floor 3", "Wing A", "Desk 4", "Suite 12"]
CODES = ["TRK-4021", "ORD-8834", "PKG-1907", "REF-5520", "BK-7741", "APT-3192", "INV-6480", "LB-9015"]
BAD_URLS = [
    "http://claim-bonus-now.xyz/start",
    "http://verify-account-alert.top/signin",
    "http://parcel-customs-fee.click/pay",
    "http://lucky-winner-desk.vip/redeem",
    "http://bit.ly/instant-reward-check",
    "http://tinyurl.com/update-bank-now",
    "http://secure-access-check.info/auth",
    "http://quick-job-payout.buzz/apply",
    "http://free-voucher-claim.xyz/form",
    "http://198.51.100.42/portal/login",
    "http://203.0.113.19/verify",
    "http://wallet-unlock-help.top/reset",
    "http://shipping-hold-clear.click/order",
    "http://hr-offer-bonus.vip/confirm",
    "http://mega-jackpot-claim.loan/win",
]
SAFE_DOMAINS = [
    "riverbank.example", "northstarparcel.example", "greenleaf.example",
    "metrolib.example", "oakridge.example", "harborcourier.example",
    "citylinetransit.example", "brightpath.example",
]
JOBS = [
    "remote data-entry partner", "part-time rating assistant", "online review clerk",
    "weekend order processor", "home-based video liker", "digital task coordinator",
]
ITEMS = [
    "Bluetooth speaker", "cookbook", "running shoes", "desk lamp", "backpack",
    "coffee mug", "study notebook", "headphones", "water bottle", "jacket",
]
BOOKS = [
    "Linear Algebra Essentials", "Modern Operating Systems", "Clean Software Design",
    "Foundations of Cryptography", "Applied Statistics", "Computer Networks Guide",
]
SPORTS = ["chess tournament", "badminton match", "quiz bowl", "spelling bee", "debating round", "coding sprint"]
DATES = ["12th", "15th", "18th", "21st", "24th", "28th"]
PHONE_FAKE = ["+91-90000-11223", "+44-70000-55441", "+1-555-019-2834", "+91-91111-44332"]
PHONE_SAFE = ["044-2400-1900", "080-2211-4500", "1800-000-0123", "555-0142"]


def _fmt_choices(rng: random.Random) -> dict[str, str]:
    return {
        "name": rng.choice(NAMES),
        "sender": rng.choice(SENDERS),
        "brand_safe": rng.choice(BRANDS_SAFE),
        "brand_fake": rng.choice(BRANDS_FAKE),
        "big_amt": rng.choice(AMOUNTS_BIG),
        "fee_amt": rng.choice(AMOUNTS_FEE),
        "small_amt": rng.choice(AMOUNTS_SMALL),
        "t_urgent": rng.choice(TIMES_URGENT),
        "t_norm": rng.choice(TIMES_NORMAL),
        "day": rng.choice(DAYS),
        "month": rng.choice(MONTHS),
        "room": rng.choice(ROOMS),
        "code": rng.choice(CODES),
        "bad_url": rng.choice(BAD_URLS),
        "safe_dom": rng.choice(SAFE_DOMAINS),
        "job": rng.choice(JOBS),
        "item": rng.choice(ITEMS),
        "book": rng.choice(BOOKS),
        "sport": rng.choice(SPORTS),
        "date": rng.choice(DATES),
        "p_fake": rng.choice(PHONE_FAKE),
        "p_safe": rng.choice(PHONE_SAFE),
        "num6": str(rng.randint(100000, 999999)),
        "num4": str(rng.randint(1000, 9999)),
        "days_n": str(rng.randint(2, 7)),
        "hrs": str(rng.randint(2, 5)),
    }


# Each category has 10-12 structurally distinct template families.
# Because train/val/test split is performed strictly by `template_group`,
# no template family ever leaks across splits.
FRAUD_TEMPLATES: dict[str, list[str]] = {
    "prize_reward": [
        "Congrats {name}! You won {big_amt} in our anniversary reward draw. Pay a {fee_amt} handling charge at {bad_url} within {t_urgent} to collect.",
        "Reward Desk Notice: Your phone number was picked for a {big_amt} shopping voucher. Claim right now before {t_urgent}: {bad_url}",
        "Hello {name}, you are eligible for a complimentary festival gift worth {big_amt}. Send your address plus the {fee_amt} shipping fee via {bad_url}.",
        "Hooray! A mystery bonus of {big_amt} is sitting unclaimed under your ID {code}. Unlock it immediately here: {bad_url}.",
        "Exclusive Winner Alert — because you shopped this {month}, we reserved a {big_amt} cash gift for you. Reply with your bank account or tap {bad_url}.",
        "Final reminder regarding your unclaimed {big_amt} giveaway payout. If you do not redeem before {t_urgent}, it passes to another caller: {bad_url}.",
        "From {brand_fake} Promotions: You scored first place in our subscriber raffle! Transfer a refundable {fee_amt} deposit to release {big_amt}.",
        "Good news {name} — we selected three loyal users for a {big_amt} cashback award. Enter your card details and 6-digit code at {bad_url}.",
        "Dear Member, claim your guaranteed gift box and {big_amt} wallet credit before {t_urgent}. Do not miss out: {bad_url}",
        "Surprise credit waiting! Our sponsor released {big_amt} to your mobile profile. Contact agent {p_fake} and keep this offer private until paid.",
    ],
    "lottery_scam": [
        "OFFICIAL DRAW: Ticket #{num6} matched the {month} international jackpot of {big_amt}. Wire {fee_amt} clearance tax within {t_urgent} to receive funds.",
        "Dear Lucky Participant, your SIM card won second tier in the {brand_fake} global lottery ({big_amt}). Keep this strictly confidential and email your ID.",
        "Jackpot notice! Out of millions of entries, your number won {big_amt}. Release begins after paying {fee_amt} registration charge at {bad_url}.",
        "We tried reaching you twice about your {month} sweepstakes prize of {big_amt}. Call {p_fake} now before the claim window closes in {t_urgent}.",
        "Sweepstakes Treasury: Award ref {code} worth {big_amt} is approved for payout. Submit UPI transfer of {fee_amt} to finalize verification.",
        "You have been secretly shortlisted for a {big_amt} charity lottery grant. Do not tell anyone while your banker checks the code {num4}.",
        "International Ballot Winner: {name}, collect {big_amt} without buying a ticket! Simply verify your passport number and debit PIN via {bad_url}.",
        "Mega Bumper Result: Winning serial {num6} belongs to your email! Claim within {t_urgent} at {bad_url} or forfeit the entire {big_amt}.",
        "Lucky Draw Payout Ready: Confirm your 6-digit OTP to our claims officer at {p_fake} so we can deposit {big_amt} straight into your wallet.",
        "Second Notice — {brand_fake} Raffle prize {big_amt} remains pending. Pay stamp duty of {fee_amt} right away to unlock instant remittance.",
    ],
    "bank_impersonation": [
        "{brand_fake} Fraud Desk: We froze your debit card ending {num4} due to irregular spending. Re-activate immediately at {bad_url} using your CVV.",
        "Alert from {brand_fake}: Your online banking profile faces permanent closure in {t_urgent}. Complete mandatory KYC verification at {bad_url}.",
        "Urgent Banking Notice — a transfer of {big_amt} is queued on your account. If not you, cancel at once by sharing your OTP with {p_fake}.",
        "Dear Customer, RBI rules require re-linking your PAN before {t_urgent} or withdrawals stop. Update securely via {bad_url}.",
        "{brand_fake} Support: Someone added a new beneficiary to your savings account. Reply with your ATM PIN and login password to reverse it.",
        "Your netbanking token expires today at {t_urgent}. Avoid losing access to your balance by entering your card number here: {bad_url}.",
        "Compliance Warning: Suspicious login detected from overseas on {brand_fake}. Confirm your identity with the 6-digit verification code at {bad_url}.",
        "Final KYC Warning! Your savings account {code} will be deactivated in {t_urgent}. Tap {bad_url} and upload your card photo right now.",
        "{brand_fake} Notice: Overdue wallet fee of {fee_amt} detected. Settle instantly at {bad_url} or penalties will be deducted automatically.",
        "Hello {name}, this is {brand_fake} security team. Call {p_fake} urgently and read back the SMS code sent to your handset to protect funds.",
    ],
    "account_verification": [
        "Action needed: Unusual sign-in attempt on your email inbox. Confirm your password within {t_urgent} at {bad_url} to keep messages accessible.",
        "Security alert: Your cloud storage password expires in {t_urgent}. Re-enter your credentials here to prevent deletion: {bad_url}.",
        "We noticed two failed logins on profile {code}. Verify ownership immediately by typing your 6-digit code at {bad_url}.",
        "Dear user, your social profile violates recent guidelines and will be disabled unless you appeal with your password at {bad_url}.",
        "Two-factor check required: Send the one-time passcode you just received so our desk can finish syncing your device today.",
        "Account Hold Notice — confirm your date of birth, mobile PIN, and recovery email at {bad_url} within {t_urgent}.",
        "Mandatory Device Re-Auth: Your session key lapsed unexpectedly. Click {bad_url} right now to sign back in and keep your history.",
        "Subscription billing failed for {month}. Update your card number and expiry date at {bad_url} before {t_urgent} to avoid cancellation.",
        "Admin Desk: Mailbox quota reached 99 percent. Validate your username and password at {bad_url} or incoming emails will bounce.",
        "Identity check pending for account {num4}. Failure to confirm your credentials within {t_urgent} triggers automatic suspension: {bad_url}.",
    ],
    "delivery_scam": [
        "{brand_fake} Courier: Package {code} is stuck at the regional hub due to unpaid customs duty of {fee_amt}. Pay here: {bad_url}.",
        "Missed delivery notice — our driver could not locate your flat address. Rebook drop-off and pay {fee_amt} redelivery fee at {bad_url}.",
        "Final Notice: Your parcel will be returned to sender in {t_urgent} unless you confirm your zip code and card details at {bad_url}.",
        "Customs Clearance Alert for shipment {code}: remit {fee_amt} tax online right now to release your {item}: {bad_url}.",
        "Express Tracking Update: An import surcharge of {fee_amt} applies to parcel #{num4}. Complete UPI payment within {t_urgent} via {bad_url}.",
        "Hello {name}, your international box failed address validation. Update your phone, PIN, and billing card at {bad_url}.",
        "Warehouse Hold: Unclaimed {item} expires on the {date}. Settle the small {fee_amt} storage charge immediately at {bad_url}.",
        "Courier Dispatch Desk: Reply with the 6-digit OTP to authorize doorstep release of cod order #{num4} or call {p_fake}.",
        "Delivery exception! Incomplete door number halted your shipment. Correct details and pay {fee_amt} verification charge: {bad_url}.",
        "Urgent post update: You have a pending parcel requiring signature fee of {fee_amt}. Tap {bad_url} before {t_urgent}.",
    ],
    "fake_job_offer": [
        "Hiring urgently! Work {hrs} hours daily as a {job} and earn {big_amt} monthly. Register with a refundable {fee_amt} kit deposit at {bad_url}.",
        "Hello {name}, our HR team reviewed your profile and offers an immediate {job} role paying {small_amt} per hour. Pay {fee_amt} onboarding fee first.",
        "Easy work-from-home income! No interview needed for {job}. Join our private chat via {p_fake} and activate your task wallet with {fee_amt}.",
        "Congratulations! You are selected for a remote {job} position. Receive your laptop after transferring {fee_amt} courier insurance to {bad_url}.",
        "Earn {small_amt} in 20 minutes just liking videos and rating hotels! Start today — send a message to {p_fake} and keep this private.",
        "Immediate Part-Time Offer: Flexible shifts, daily bank payout of {small_amt}. Buy a starter membership for {fee_amt} at {bad_url} to unlock tasks.",
        "Dear Candidate, we pre-approved your application for {job}. Submit your bank details, ID scan, and {fee_amt} verification fee before {t_urgent}.",
        "Work anywhere on your phone! Guaranteed {big_amt} bonus on completing 10 prepaid orders. Recharge your task balance right now at {bad_url}.",
        "Recruiter Alert: Your resume matched an executive {job} slot. Confirm acceptance by paying {fee_amt} background check charge via {bad_url}.",
        "Daily cash job — withdraw profits every evening! Simply complete 3 starter ratings and send {fee_amt} security deposit via UPI.",
    ],
    "phishing_link": [
        "Check this leaked photo album someone uploaded of you before it spreads further: {bad_url}",
        "New voicemail recorded from {p_fake} ({t_norm}). Sign in with your email password to listen right away: {bad_url}",
        "You received a confidential tax refund document for {month}. Download it and confirm your bank login at {bad_url}.",
        "Shared spreadsheet 'Bonus_List_{month}.xlsx' awaits your review. Enter your work credentials to view: {bad_url}",
        "Important policy update from IT support — every employee must re-verify laptop encryption keys today via {bad_url}.",
        "Hey, I sent you {small_amt} by mistake on instant pay! Click {bad_url} quickly and enter your PIN to send it back.",
        "Limited flash deal: get a brand-new phone for {fee_amt} only! Only 2 units left — check out right now at {bad_url}.",
        "Government relief payout portal is open for {month}. Verify your Aadhaar/ID and bank OTP within {t_urgent} at {bad_url}.",
        "Urgent invoice #{num4} attached for {big_amt} is overdue. Dispute or inspect payment proof immediately here: {bad_url}.",
        "Someone tagged your name in a private complaint file. Log in right away at {bad_url} to read the full statement.",
    ],
}

GENUINE_TEMPLATES: dict[str, list[str]] = {
    "genuine_banking": [
        "Your monthly statement for {month} is ready inside the official {brand_safe} app. No link is included in this notice for your protection.",
        "{brand_safe} Alert: A debit of {small_amt} was completed at Apex Store using card ending {num4}. If you recognize this, no action is needed.",
        "Thank you for your payment of {small_amt} toward bill ref {code}. You can inspect the receipt anytime by typing {safe_dom} in your browser.",
        "Reminder: Your recurring utility autopay of {small_amt} is scheduled on the {date} from account ending {num4}. Manage settings inside the app.",
        "{brand_safe} info: Your cheque book request {code} has been dispatched and should arrive within {days_n} working days.",
        "Notice: Scheduled maintenance for {brand_safe} online portal runs {day} from 1:00 AM to 3:00 AM. Branches and cards remain active.",
        "Direct deposit received: {small_amt} was credited to your account ending {num4} on the {date}. View details directly in your banking app.",
        "Safety reminder from {brand_safe}: We never ask for your OTP, CVV, or password by phone, SMS, or chat. Call {p_safe} if anything seems wrong.",
        "Your savings account interest credit for {month} has been posted. Please open the official app to download your summary PDF.",
        "Fixed deposit {code} will mature on the {date}. Visit your home branch or check renewal options in {brand_safe} mobile banking.",
    ],
    "genuine_delivery": [
        "{brand_safe}: Order {code} ({item}) has left our warehouse and should reach you on {day} between {t_norm} and 6:30 PM.",
        "Your {item} order {code} is out for delivery with our local courier today. No extra payment is due at the doorstep.",
        "Delivered: Shipment {code} was left at your front reception at {t_norm}. Contact {p_safe} if you did not receive it.",
        "Thank you for ordering from {brand_safe}! Your {item} is being packed and tracking updates will appear inside your official account.",
        "Update on parcel {code}: weather slowed transit slightly, so expected arrival shifted to {day}. We appreciate your patience.",
        "Pickup confirmed! Return package {code} ({item}) was collected at {t_norm}. Refunds post to your original payment method in {days_n} days.",
        "Store pickup ready: your {item} order {code} is waiting at {room} until 8:00 PM on {day}. Bring your order number when collecting.",
        "{brand_safe} receipt: order {code} total {small_amt} is paid in full. Track status anytime inside the official {brand_safe} app.",
        "Hi {name}, the replacement {item} for ticket {code} shipped this morning. You do not need to reply to this update.",
        "Scheduled delivery reminder: furniture team expects to drop off order {code} on {day} morning. Call {p_safe} only if you need to reschedule.",
    ],
    "genuine_appointment": [
        "Appointment confirmed with {sender} on {day} at {t_norm} in {room}. Please arrive 10 minutes early and carry your ID card.",
        "Friendly reminder: your dental checkup at {brand_safe} is booked for {day}, {t_norm}. Call our front desk at {p_safe} to change the slot.",
        "Lab test confirmation for {name}: fasting sample slot on {day} at {t_norm}, {room}. Drink plain water normally beforehand.",
        "Your service visit ({code}) is set for {day} afternoon. Our technician wears a {brand_safe} badge and never asks for OTP codes.",
        "Hi {name}, your advising meeting with {sender} moved from {room} to Wing C at {t_norm} on {day}. Calendar invite has been updated.",
        "Consultation summary from your visit on the {date} is available on the patient desk portal inside {safe_dom}.",
        "Reminder: Parent-teacher review for {month} runs on {day} starting {t_norm} in {room}. Feel free to bring any questions.",
        "Library booking confirmed! Study pod {room} is reserved under {name} on {day} from {t_norm} for 2 hours.",
        "Check-in confirmation for ticket {code}: workshop registration opens {day} at {t_norm} at the main lobby.",
        "Thank you for rescheduling. Your updated follow-up appointment with {sender} is now confirmed for {day} at {t_norm}.",
    ],
    "personal_message": [
        "Hey {name}, are you free for lunch near the campus cafe on {day} around {t_norm}? No rush if you are busy!",
        "Just reached home safely. Thanks again for dropping me off earlier and lending me the {item}.",
        "Congrats on winning the {sport} today!! We are all grabbing tea at {t_norm} to celebrate — come join us!",
        "Did you finish reading '{book}' yet? No hurry at all, I just wondered if you want to borrow the next volume.",
        "Morning {name}! Could you grab milk and a loaf of bread on your way back tonight? I can pay you back {small_amt} later.",
        "Happy birthday {name}! Wishing you a really good year ahead — let's catch up properly over the weekend.",
        "Hey, I left my blue notebook in {room} after class. If you spot it tomorrow morning, could you hold onto it for me?",
        "Traffic is pretty slow near the bridge, so I might be 15 minutes late for our movie at {t_norm}. Go ahead and grab seats!",
        "Quick question — are we still bringing snacks for the potluck on {day}? I thought of making lemon rice.",
        "Thanks for the birthday card and the sweet note! It honestly made my whole week.",
    ],
    "work_school": [
        "Hi team, quick reminder that our sprint review meeting is at {t_norm} on {day} in {room}. Bring your slides and demo notes.",
        "Dear Student, '{book}' is due back at {brand_safe} in {days_n} days. Renew online through your student portal during working hours.",
        "Urgent schedule change: lab session for {day} shifts to {room} at {t_norm} because the projector is being repaired.",
        "Minutes from today's planning call are posted in our shared workspace folder. No need to reply if your assigned task looks accurate.",
        "Reminder from {sender}: submit your project abstract PDF by {day} evening. Late drafts can be discussed during office hours.",
        "Hey {name}, I pushed my frontend fixes to the branch and opened a pull request. Take a look whenever you have a spare moment.",
        "Notice: Campus shuttle leaves gate 2 every 20 minutes on {day} starting {t_norm}. Student IDs are checked upon boarding.",
        "Please bring your payment fee receipt for the lab workshop to {room} on {day} so attendance records can be updated.",
        "Congratulations to the whole team on wrapping the prototype! Feedback from {sender} was genuinely positive.",
        "Our office desk will close at 4:00 PM on {day} for inventory. Reach out to {sender} beforehand for printing supplies.",
    ],
    "service_receipt": [
        "Receipt #{num4} from {brand_safe}: thank you for your {small_amt} purchase of {item}. Keep this confirmation for warranty queries.",
        "Your monthly transit pass renewal ({small_amt}) went through for {month}. Pass ID {code} is active inside the app.",
        "Thank you for renewing your {brand_safe} membership for {month}. Next billing date is the {date}; cancel anytime in settings.",
        "Parking session closed at Lot 3. Duration {hrs} hours, total charged {small_amt}. No further action is required.",
        "Donation acknowledgment: {brand_safe} received your {small_amt} contribution on the {date}. Official PDF receipt sent via your account.",
        "Electricity bill summary for {month}: amount {small_amt} due on the {date}. Pay through your usual bank app or branch counter.",
        "Ticket confirmed: 2 seats for the {month} auditorium concert on {day} at {t_norm}. Show booking ref {code} at the entrance.",
        "Warranty registration completed for your {item} (serial {code}). Support desk phone is {p_safe}.",
        "Your Wi-Fi plan invoice for {month} ({small_amt}) has been paid via autopay. Thank you for staying connected with {brand_safe}.",
        "Cafe loyalty update: you earned 25 reward points on your visit today. Redeem next time at the counter — points never require a fee or link.",
    ],
    "community_reminder": [
        "Neighborhood notice: water supply check runs on {day} between {t_norm} and 2:00 PM. Please store drinking water in advance.",
        "Apartment committee update: society meeting is scheduled on {day} at {t_norm} in {room}. Agenda includes garden lighting.",
        "Blood donation camp hosted by {brand_safe} happens this {day} from 9:00 AM at {room}. Walk-ins are welcome.",
        "Weather advisory: light evening showers expected tomorrow near the station. Carry an umbrella if commuting late.",
        "Recycling pickup shifts to {day} morning this week because of the public holiday. Please separate dry and wet bins.",
        "Hi everyone, someone found a pair of glasses near {room}. Please check with the security desk if they might be yours.",
        "Volunteer sign-up reminder: tree-planting drive starts {day} at 7:30 AM near the park gate. Gloves and water will be provided.",
        "Community book club meets on {day} at {t_norm} to discuss '{book}'. Feel free to bring a friend!",
        "Building lift maintenance wraps up by {t_norm} on {day}. Thanks to all residents for using the stairs patiently.",
        "Annual cultural rehearsal begins on {day} at {t_norm} in {room}. Contact {sender} if you want to help backstage.",
    ],
}

CHANNELS = ["SMS", "WhatsApp", "Email"]


def _style_for_channel(rng: random.Random, channel: str, text: str) -> str:
    """Apply subtle natural channel phrasing without altering template group identity."""
    if channel == "Email":
        subject_prefix = rng.choice([
            "Subject: Update — ",
            "Subject: Notice — ",
            "Subject: Action Note — ",
            "Subject: Quick reminder — ",
            "",
        ])
        signoff = rng.choice([
            "\nRegards,\nSupport Desk",
            "\nBest,\nTeam",
            "\nThank you.",
            "",
        ])
        return f"{subject_prefix}{text}{signoff}".strip()
    if channel == "WhatsApp":
        if rng.random() < 0.25:
            return text.replace("Please ", "Pls ").replace("you are ", "you're ")
    return text


def _apply_safe_variation(rng: random.Random, text: str, label: str) -> str:
    """Small stylistic variations so records aren't verbatim copies inside a group."""
    r = rng.random()
    if label == "fraudulent" and r < 0.22:
        # Occasional loud uppercase prefix
        prefix = rng.choice(["URGENT: ", "ALERT!! ", "NOTICE: ", "FINAL CALL: "])
        if not text.upper().startswith(("URGENT", "ALERT", "FINAL")):
            text = prefix + text
    elif r > 0.86:
        text = text.replace("!", ".")
    return text


def _normalize_text(text: str) -> str:
    return " ".join(text.lower().split())


def generate_dataset(target_per_class: int = 1200, seed: int = RANDOM_SEED) -> dict:
    rng = random.Random(seed)
    records: list[dict[str, str]] = []
    seen_texts: set[str] = set()

    def build_class(template_map: dict[str, list[str]], label: str, prefix: str) -> None:
        categories = list(template_map.keys())
        per_cat = target_per_class // len(categories)
        remainder = target_per_class % len(categories)
        seq = 1

        for c_idx, category in enumerate(categories):
            templates = template_map[category]
            cat_target = per_cat + (1 if c_idx < remainder else 0)
            made = 0
            attempts = 0
            while made < cat_target and attempts < cat_target * 25:
                attempts += 1
                t_idx = made % len(templates)
                template = templates[t_idx]
                channel = rng.choice(CHANNELS)
                slots = _fmt_choices(rng)
                raw = template.format(**slots)
                raw = _apply_safe_variation(rng, raw, label)
                final = _style_for_channel(rng, channel, raw)
                norm = _normalize_text(final)
                if norm in seen_texts:
                    continue
                seen_texts.add(norm)
                group_id = f"{label}:{category}:tpl_{t_idx:02d}"
                records.append({
                    "message_id": f"{prefix}-{seq:04d}",
                    "message": final,
                    "label": label,
                    "category": category,
                    "channel": channel,
                    "template_group": group_id,
                })
                seq += 1
                made += 1

    build_class(GENUINE_TEMPLATES, "genuine", "GEN")
    build_class(FRAUD_TEMPLATES, "fraudulent", "FRD")
    rng.shuffle(records)

    csv_path = DATASETS_DIR / "synthetic_messages.csv"
    groups_path = DATASETS_DIR / "synthetic_messages_groups.csv"
    manifest_path = DATASETS_DIR / "dataset_manifest.json"

    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["message_id", "message", "label", "category", "channel"])
        writer.writeheader()
        for row in records:
            writer.writerow({k: row[k] for k in ["message_id", "message", "label", "category", "channel"]})

    with groups_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["message_id", "template_group", "label", "category", "channel"],
        )
        writer.writeheader()
        for row in records:
            writer.writerow({
                "message_id": row["message_id"],
                "template_group": row["template_group"],
                "label": row["label"],
                "category": row["category"],
                "channel": row["channel"],
            })

    label_counts = Counter(r["label"] for r in records)
    cat_counts = Counter(r["category"] for r in records)
    chan_counts = Counter(r["channel"] for r in records)
    group_counts = len({r["template_group"] for r in records})

    digest = hashlib.sha256(csv_path.read_bytes()).hexdigest()[:16]
    manifest = {
        "dataset_version": DATASET_VERSION,
        "dataset_type": "synthetic",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "random_seed": seed,
        "total_messages": len(records),
        "unique_normalized_messages": len(seen_texts),
        "unique_template_groups": group_counts,
        "label_distribution": dict(label_counts),
        "category_distribution": dict(sorted(cat_counts.items())),
        "channel_distribution": dict(chan_counts),
        "sha256_prefix": digest,
        "notes": (
            "100% synthetic made-up messages generated for Sprintathon C-I development. "
            "Template groups enable leak-free Group-based train/val/test splitting. "
            "Contains zero personal data and zero copies of the 10 Sprintathon sample messages."
        ),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    info = generate_dataset()
    print(json.dumps(info, indent=2))
