"""Generate realistic normalized synthetic VoC, Orders, Policy KB & Incident data.

All outputs are deterministic (seed=42) and written to data/raw/.
Includes realistic informal text, typos, light Hinglish phrasing, and 4 injected
operational incidents plus post-intervention recovery for causal evaluation.
"""
from __future__ import annotations

import json
import numpy as np
import pandas as pd

from config import (
    BUSINESS_TYPES,
    CHANNELS,
    CITY_TIERS,
    GROUND_TRUTH_SPIKES,
    INTENTS,
    N_AGENTS,
    N_CUSTOMERS,
    N_ORDERS,
    N_SKUS,
    NUM_DAYS,
    PAYMENT_MODES,
    POLICY_KB_PATH,
    RANDOM_SEED,
    RAW_DIR,
    SLA_TARGET_HOURS,
    START_DATE,
    ensure_dirs,
)

# --- Domain reference catalogs ---
BRAND_CATALOG = [
    ("BRD-01", "VelvetKnot", "Apparel", "Mid-Premium"),
    ("BRD-02", "KoraStudio", "Apparel", "Premium"),
    ("BRD-03", "ThreadLoom", "Apparel", "Value"),
    ("BRD-04", "AetherWear", "Apparel", "Mid"),
    ("BRD-05", "IndigoNest", "Apparel", "Mid"),
    ("BRD-06", "UrbanSutra", "Apparel", "Value"),
    ("BRD-07", "StrideLab", "Footwear", "Mid-Premium"),
    ("BRD-08", "SoleCraft", "Footwear", "Mid"),
    ("BRD-09", "CloudStep", "Footwear", "Value"),
    ("BRD-10", "PeakWalk", "Footwear", "Premium"),
    ("BRD-11", "AuraGlow", "Beauty", "Premium"),
    ("BRD-12", "PureBotanica", "Beauty", "Mid"),
    ("BRD-13", "DewDrop", "Beauty", "Value"),
    ("BRD-14", "LuxeTint", "Beauty", "Mid-Premium"),
    ("BRD-15", "BrassAndCo", "Accessories", "Mid"),
    ("BRD-16", "CarryEdge", "Accessories", "Mid-Premium"),
    ("BRD-17", "TickTheory", "Accessories", "Premium"),
    ("BRD-18", "BlinkBits", "Accessories", "Value"),
]

WAREHOUSE_CATALOG = [
    ("WH-DEL", "Delhi NCR Hub", "North", "Metro", 28.6139, 77.2090),
    ("WH-BOM", "Mumbai Bhiwandi Hub", "West", "Metro", 19.2968, 73.0631),
    ("WH-BLR", "Bengaluru Hoskote Hub", "South", "Metro", 13.0706, 77.7982),
    ("WH-CCU", "Kolkata Uluberia Hub", "East", "Metro", 22.4707, 88.1056),
    ("WH-HYD", "Hyderabad Shamshabad Hub", "South", "Metro", 17.2403, 78.4294),
]

CITIES_BY_TIER = {
    "Metro": ["Mumbai", "Delhi", "Bengaluru", "Hyderabad", "Kolkata", "Pune", "Chennai"],
    "Tier-2": ["Jaipur", "Lucknow", "Indore", "Chandigarh", "Surat", "Kochi", "Nagpur", "Bhopal"],
    "Tier-3": ["Udaipur", "Jodhpur", "Gaya", "Siliguri", "Gorakhpur", "Warangal", "Mysuru", "Hubballi"],
}

CATEGORY_BY_BT = {
    "Apparel": ["Kurta Set", "Dress", "T-Shirt", "Jeans", "Jacket", "Saree"],
    "Footwear": ["Sneakers", "Loafers", "Heels", "Sandals", "Running Shoes"],
    "Beauty": ["Serum", "Lipstick", "Moisturizer", "Perfume", "Sunscreen"],
    "Accessories": ["Handbag", "Watch", "Wallet", "Sunglasses", "Belt"],
}

PRICE_RANGE_BY_TIER = {
    "Value": (399, 1099),
    "Mid": (1000, 2499),
    "Mid-Premium": (2200, 4499),
    "Premium": (3800, 8999),
}

# --- Rich templates for realistic customer messages (with Indian e-commerce flavor) ---
MESSAGE_TEMPLATES = {
    "Late Delivery": [
        "My {product} order {oid} from {brand} is stuck in transit for {days} days, expected delivery passed.",
        "Still waiting for delivery of {product}, tracking hasn't moved since {city} hub.",
        "Mera order {oid} abhi tak nahi aaya, it's already {days} days late! Please expedite.",
        "Delivery date keeps shifting for {brand} {product}. Very frustrating delay.",
        "Courier says attempted delivery but nobody called me. Where is my parcel {oid}?",
        "Urgent: ordered {product} for a wedding, shipment delayed beyond SLA at {city}.",
        "delivry is super late for {oid}, app shows dispatched {days} days ago.",
        "Package stuck at sorting center near {city}, when will {product} actually reach me?",
    ],
    "Wrong Item Delivered": [
        "I ordered {brand} {product} in size {size} but received a completely different item inside the packet.",
        "Wrong product delivered for {oid}! Got a cheap T-shirt instead of my {product}.",
        "Galat product bhej diya! Ordered {product}, box has another brand item altogether.",
        "Package label says {oid} but the item inside is wrong color and wrong style.",
        "Received size XL men's shirt instead of my ordered {brand} {product}. Please replace immediately.",
        "Completely wrong item sent from warehouse for {oid}, barcode sticker doesn't match the product.",
        "Wrong product inside sealed bag — expected {product}, got something else.",
        "Opened parcel {oid} and it's not even close to what I ordered from {brand}.",
    ],
    "Refund Delay": [
        "My return for {oid} was picked up {days} days ago and refund of Rs {amt} is still pending.",
        "It's been over a week since QC passed for {product}, abhi tak refund nahi aaya.",
        "App shows refund initiated for {oid} but nothing credited to my UPI account.",
        "Where is my Rs {amt} refund? Bank statement shows no credit after {days} days.",
        "refnd still stuck in processing for {brand} {product}, please credit immediately.",
        "Cancelled order {oid} {days} days back, refund timeline already crossed.",
        "Support promised refund within 48 hrs for {oid}, still waiting with no ARN number.",
        "Prepaid refund for {product} delayed, please share transaction reference number.",
    ],
    "Size / Fit Issue": [
        "The {brand} {product} size {size} runs way too tight around shoulders, size chart is misleading.",
        "Ordered my usual size {size} in {product} but it fits like two sizes smaller.",
        "Fit is very loose and awkward compared to the {brand} size guide on the app.",
        "Shoe size {size} in {product} pinches badly at toe, need an exchange to a bigger size.",
        "Length of {product} is much shorter than shown on model, size {size} doesn't match measurements.",
        "Exchange size unavailable for {brand} {product}, why is the size chart inaccurate?",
        "Size {size} fitting is totally off for this {brand} festive batch, please update chart.",
        "Received size {size} as ordered but {product} is way oversized and unwearable.",
    ],
    "Damaged / Quality Defect": [
        "My {brand} {product} arrived with broken zipper and loose stitching right out of the bag.",
        "Very poor fabric quality for {product}, color bled heavily on the very first wash.",
        "Received damaged {product} box, bottle was leaking inside parcel {oid}.",
        "Stitching came apart within 2 days of wearing {brand} {product}. Defective piece.",
        "Watch clasp on {product} was cracked and scratched when I unboxed {oid}.",
        "Material feels cheap and faded, definitely a defective batch from {brand}.",
        "Sole started peeling off {product} after one walk, terrible quality check.",
        "Found a visible tear and oil stain on my new {brand} {product}.",
    ],
    "Missing Item": [
        "Only 1 item arrived in parcel {oid}, the {brand} {product} is missing from the box.",
        "Packet had empty pouch inside, main {product} was missing even though app says delivered.",
        "Ordered combo set from {brand} for {oid} but the dupatta/accessory is missing.",
        "Delivery box was intact yet {product} worth Rs {amt} was not packed inside.",
        "Partial order delivered for {oid}, missing item still shows as delivered in tracking.",
        "Missing item! Paid Rs {amt} for two items and courier handed over only one.",
        "Seal looked fine but {product} wasn't inside the parcel from warehouse.",
        "Count mismatch in order {oid}: missing free gift and one ordered {product}.",
    ],
    "Payment / Double Charge": [
        "Money Rs {amt} got deducted twice via UPI for order {oid}, please reverse extra debit.",
        "Paise kat gaye for {product} but order failed and isn't showing in my orders list!",
        "Charged Rs {amt} on credit card twice during checkout for {oid}. Need urgent reversal.",
        "Payment failed message popped up after OTP, yet bank debited Rs {amt}.",
        "Duplicate charge appeared on my statement for {brand} {product} order {oid}.",
        "UPI transaction succeeded for {oid} but checkout timed out without confirming order.",
        "Card charged full price Rs {amt} even after debit went through once already.",
        "Need payment reconciliation proof for double debit on failed order {oid}.",
    ],
    "Return Pickup Failed": [
        "Return pickup for {oid} was cancelled twice without anyone calling or visiting {city}.",
        "Delivery executive didn't show up for scheduled reverse pickup of {brand} {product}.",
        "Pickup agent refused to take {product} saying tags mismatch even though tags are intact.",
        "App rescheduled my return pickup for the 3rd time, pickup keeps failing at {city}.",
        "Reverse pickup marked 'customer unavailable' falsely for {oid}, I was home all day!",
        "Return window is closing because your pickup partner never arrives for {product}.",
        "Unable to get {oid} picked up from {city}, pickup failed {days} times already.",
        "Please arrange manual pickup for {brand} {product}, courier keeps skipping slot.",
    ],
    "Order Cancellation Issue": [
        "Tried to cancel {oid} within 10 minutes of ordering but cancel button is disabled.",
        "Please cancel my {brand} {product} order before it ships, accidentally selected wrong address.",
        "Order {oid} was auto-cancelled by seller without my consent after price went up.",
        "App won't let me cancel {product} even though status still says order confirmed.",
        "Why was my prepaid order {oid} cancelled unilaterally? I waited {days} days for it.",
        "Cancellation request stuck in pending state for {oid}, please don't dispatch it.",
        "Need urgent cancellation of duplicate order {oid} for {brand} {product}.",
        "Selected wrong payment mode on {oid}, help cancel so I can reorder quickly.",
    ],
    "Coupon / Promo Issue": [
        "Promo code FESTIVE20 worked on cart but Rs {disc} discount disappeared after checkout on {oid}.",
        "Coupon code shows ineligible even though my {brand} {product} cart exceeds Rs {amt}.",
        "Bank cashback offer promise wasn't applied to my prepaid order {oid}.",
        "Why did the flat discount stop applying when I changed size of {product}?",
        "Voucher expired error even though banner says offer is valid till midnight.",
        "Applied referral coupon on {oid} but got charged full Rs {amt} without discount.",
        "Promo discount Rs {disc} missing from invoice of {brand} {product}.",
        "App advertised extra 10% off on {brand} but coupon refuses to apply at checkout.",
    ],
    "Counterfeit / Dispute": [
        "I suspect this {brand} {product} is fake/counterfeit — packaging and batch code look forged.",
        "Escalating formal dispute for {oid}: seller refuses return claiming used item which is false.",
        "Filing chargeback if dispute isn't resolved! Sent genuine photos of {product} for {oid}.",
        "Item serial code doesn't verify on {brand} official website, feels like a duplicate product.",
        "Return QC rejected my genuine {product} unfairly saying seal broken. I have unboxing video.",
        "Raising consumer forum dispute for {oid}, received suspicious replica worth Rs {amt}.",
        "Wrongful return rejection on {brand} {product} — I want senior escalation immediately.",
        "Fraudulent seller listing! Received knock-off instead of original {brand} {product}.",
    ],
    "Wallet / Loyalty Query": [
        "My loyalty coins from {oid} were not credited even after the return window closed.",
        "How do I redeem my wallet balance of Rs {disc} on my next {brand} purchase?",
        "Insider tier points dropped unexpectedly, please check my account ledger.",
        "Store credit expiry date wasn't clear and Rs {disc} vanished from wallet yesterday.",
        "When will referral bonus points show up in my wallet for inviting my friend?",
        "Can I transfer my refund wallet credit back to my bank account instead?",
        "Membership renewal benefits aren't reflecting on checkout for {product}.",
        "Just checking my reward points balance after buying {brand} {product} order {oid}.",
    ],
}

# Subtle noisy / ambiguous cross-talk templates for realistic NLP eval (prevents artificial 100% F1)
AMBIGUOUS_SNIPPETS = {
    "Late Delivery": "Still no update on {oid}, taking way too long, please check status.",
    "Wrong Item Delivered": "Order {oid} issue — what came in the box isn't what I wanted, check photos.",
    "Refund Delay": "Order {oid} money still not back in my account, need update asap.",
    "Size / Fit Issue": "Bought {product} {size} from {brand} but I can't wear it, need help.",
    "Damaged / Quality Defect": "Very unhappy with condition of {product} received in {oid}.",
    "Missing Item": "Something is off with parcel {oid}, incomplete order received.",
    "Payment / Double Charge": "Problem with Rs {amt} payment during checkout on {oid}.",
    "Return Pickup Failed": "My return for {oid} is still sitting at home waiting.",
    "Order Cancellation Issue": "Don't want {oid} anymore, please stop it now.",
    "Coupon / Promo Issue": "Checkout total looks wrong on {oid}, offer didn't work.",
    "Counterfeit / Dispute": "Not original / unfair rejection on {oid}, escalate this ticket.",
    "Wallet / Loyalty Query": "Quick question about credits and points on my account after {oid}.",
}

# Cross-intent generic complaints (~8% of tickets) that mirror real noisy support queues
GENERIC_OVERLAP_MSGS = [
    "Very frustrated with order {oid} from {brand}, please call me back and fix this today.",
    "Need urgent help with {oid}! App isn't showing proper status for {product}.",
    "Not happy with {brand} {product} order {oid}, want refund or replacement asap.",
    "Raised request twice for {oid} and still no resolution, pathetic experience.",
    "Please look into {oid} worth Rs {amt}, something went wrong with my order.",
    "Hi, small issue with my recent order {oid}, can someone check and respond?",
    "Customer care isn't helping on {oid}, I paid Rs {amt} and need immediate action.",
    "Confused about the status of {product} order {oid}, kindly update me.",
]

SENTIMENT_PHRASES = {
    "Negative": [
        "Very disappointed and frustrated.",
        "Worst experience, totally unacceptable!",
        "Really angry about this hassle.",
        "Pathetic service, please fix immediately.",
        "Not happy at all with how this was handled.",
        "",
    ],
    "Neutral": [
        "Please check and share an update.",
        "Kindly clarify the next steps.",
        "Requesting status information when possible.",
        "Just wanted to confirm the process.",
        "",
    ],
    "Positive": [
        "Thanks in advance, love shopping with you usually!",
        "Appreciate the great app experience otherwise, happy to resolve this.",
        "Awesome service last time—thank you for helping quickly!",
        "Overall really satisfied with the brand, just need this small check.",
    ],
}

POLICY_KB = [
    {
        "policy_id": "POL-01",
        "intent": "Late Delivery",
        "title": "Late Delivery & Transit Delay SOP",
        "sla_target": "First response in 4h (Critical) / 12h (High); carrier trace within 24h",
        "eligibility": "Orders past promised EDD by >24h qualify for priority hub trace; >72h delay qualifies for Rs 100 goodwill credit or free cancellation.",
        "checklist": [
            "Check latest carrier hub scan timestamp and confirm if shipment exceeded EDD.",
            "Trigger priority line-haul trace with 3PL partner if no scan in >24 hours.",
            "Offer customer free cancellation with instant prepaid refund if EDD breach >72 hours.",
            "Share revised realistic ETA and issue Rs 100 goodwill wallet credit for Metro/Tier-2 breaches >72h.",
        ],
        "recommended_channel": "WhatsApp Proactive Alert + App Chat",
        "tone": "Empathetic, transparent, proactive with concrete ETA",
        "reply_template": "We're sorry for the delay on your order {order_id} ({product}). Per our Late Delivery SOP (POL-01), we have raised a priority trace with our courier hub and requested an expedited delivery slot. You will receive a live tracking update within 24 hours; if the delay exceeds 72 hours past your promised date, you may cancel for a full instant refund or accept a goodwill credit. We're closely tracking this until delivered.",
    },
    {
        "policy_id": "POL-02",
        "intent": "Wrong Item Delivered",
        "title": "Wrong Item / Mis-Pick Resolution SOP",
        "sla_target": "Resolution within 12h; replacement dispatch or refund upon pickup scan",
        "eligibility": "Customer shares product + outer barcode photo within 7 days of delivery; no restocking fee.",
        "checklist": [
            "Request photo of received item and outer shipping/barcode label.",
            "Verify SKU-barcode match against warehouse packing log (flag warehouse QA if repeated).",
            "Schedule priority doorstep reverse pickup (no QC wait penalty for verified mis-picks).",
            "Dispatch free replacement or initiate full refund immediately upon pickup scan.",
        ],
        "recommended_channel": "App Chat / Call (for high-value orders)",
        "tone": "Apologetic, accountable, action-first",
        "reply_template": "We sincerely apologize for sending the wrong item for order {order_id} ({product}). Under our Mis-Pick Resolution Policy (POL-02), please upload a quick photo of the received item and the outer package barcode label. Once verified, we will prioritize a free doorstep pickup and immediately process either a replacement dispatch or a full refund—no waiting on standard QC cycles.",
    },
    {
        "policy_id": "POL-03",
        "intent": "Refund Delay",
        "title": "Delayed Refund & ARN Escalation SOP",
        "sla_target": "Finance check in 6h; provide ARN/UTR reference within 12h",
        "eligibility": "Prepaid refunds >5 business days post-QC or >3 business days post-cancellation qualify for FinOps escalation and ARN/UTR sharing.",
        "checklist": [
            "Verify QC-pass or cancellation timestamp and original payment method.",
            "Check payment gateway settlement log for stuck webhook or failed transfer.",
            "Share official bank ARN/UTR reference number with customer so they can track with bank.",
            "Trigger instant wallet fallback credit if customer opts for immediate resolution.",
        ],
        "recommended_channel": "WhatsApp / Email (with ARN/UTR receipt)",
        "tone": "Reassuring, precise, transparent with dates and reference IDs",
        "reply_template": "We understand how frustrating it is to wait for your refund on order {order_id}. Under our Refund Escalation SOP (POL-03), we are checking the settlement status with our payments team right away and will share your bank ARN/UTR tracking reference within 12 hours. If the bank transfer has stalled, we can also trigger an expedited re-attempt or instant wallet credit—just let us know your preference.",
    },
    {
        "policy_id": "POL-04",
        "intent": "Size / Fit Issue",
        "title": "Size & Fit Exchange SOP",
        "sla_target": "Exchange booking in 12h; doorstep swap where serviceable",
        "eligibility": "Unused items with original tags within 14-day return/exchange window.",
        "checklist": [
            "Confirm tags are intact and item is within the 14-day exchange window.",
            "Check stock availability for preferred alternate size and book doorstep exchange.",
            "If requested size is out of stock, offer instant refund or alternate style suggestion.",
            "Log SKU fit feedback (runs small/large) to flag catalog size-chart review.",
        ],
        "recommended_channel": "App Self-Serve Flow / App Chat",
        "tone": "Helpful, solution-oriented, friction-free",
        "reply_template": "Sorry the fit on your {product} (order {order_id}) wasn't right! Per our Size & Fit Policy (POL-04), you can book a free doorstep size exchange within 14 days as long as original tags are intact. If your preferred size is currently out of stock, we can process an easy return and full refund right away. We've also logged your fit feedback to improve this brand's size chart.",
    },
    {
        "policy_id": "POL-05",
        "intent": "Damaged / Quality Defect",
        "title": "Damaged or Defective Merchandise SOP",
        "sla_target": "Approve return/replacement within 12h; flag batch QA if >=3 SKU reports/week",
        "eligibility": "Damage/defect reported with clear photo proof within 7 days of delivery.",
        "checklist": [
            "Collect 2 clear photos showing the defect/damage and brand tag.",
            "Approve free return pickup or instant replacement (waive return shipping).",
            "For low-value beauty leaks (<Rs 600), consider refund-without-return to cut reverse-logistics cost.",
            "Escalate SKU batch ID to Brand QA team when defect pattern clusters.",
        ],
        "recommended_channel": "App Chat / Email",
        "tone": "Empathetic, quality-committed, decisive",
        "reply_template": "We're really sorry your {product} (order {order_id}) arrived with a quality issue/damage. Under our Defective Merchandise Policy (POL-05), please share 1–2 quick photos of the defect so we can immediately approve a free replacement or full refund. We are also logging this batch ID with our Quality Assurance team to prevent it from happening again.",
    },
    {
        "policy_id": "POL-06",
        "intent": "Missing Item",
        "title": "Missing Item & Partial Shipment SOP",
        "sla_target": "Weight-check investigation in 12h; reship or refund in 24h",
        "eligibility": "Missing item reported within 48 hours of delivery; package weight & pack-station log verified.",
        "checklist": [
            "Verify warehouse pack-station weight vs courier hub weight scan.",
            "Check if order was split into multiple shipments before declaring item missing.",
            "Collect outer-box photo showing intact/tampered tape condition.",
            "Initiate immediate reshipment or full refund for confirmed shortages.",
        ],
        "recommended_channel": "App Chat / Call",
        "tone": "Calm, structured, trustworthy",
        "reply_template": "We're sorry part of your order {order_id} ({product}) appears missing. Per our Partial Shipment Policy (POL-06), we are immediately verifying warehouse pack-weight records and confirming whether your order shipped in multiple parcels. Please share a quick photo of the outer package if available—we will complete verification and initiate a refund or replacement within 24 hours.",
    },
    {
        "policy_id": "POL-07",
        "intent": "Payment / Double Charge",
        "title": "Payment Failure & Duplicate Debit SOP",
        "sla_target": "Critical triage in 4h; auto-reversal verification within 24h",
        "eligibility": "Failed orders or duplicate authorizations confirmed via gateway transaction log.",
        "checklist": [
            "Obtain last 4 digits of card/UPI ref ID and exact timestamp of duplicate debit.",
            "Check payment gateway logs to confirm settlement vs pending authorization hold.",
            "Auto-reversals for failed UPI settle within 24–48h; cards within 3–5 business days.",
            "Escalate to FinOps with transaction ID if duplicate capture is confirmed.",
        ],
        "recommended_channel": "Call / Priority App Chat",
        "tone": "Urgent, calm, financially reassuring",
        "reply_template": "We understand duplicate or failed payment debits are stressful—this is marked high priority for order {order_id}. Under our Payment Reconciliation SOP (POL-07), pending debits on failed checkouts usually auto-reverse within 24–48 hours (UPI) or 3–5 business days (cards). Please confirm your UPI/bank reference ID so our FinOps team can verify the gateway log and push an immediate reversal if captured.",
    },
    {
        "policy_id": "POL-08",
        "intent": "Return Pickup Failed",
        "title": "Failed Reverse Pickup Recovery SOP",
        "sla_target": "Rebook priority pickup in 12h; auto-extend return window by 7 days",
        "eligibility": "After 2+ failed carrier attempts or false 'customer unavailable' scans, extend return window automatically.",
        "checklist": [
            "Confirm customer availability window and exact landmark/phone number.",
            "Automatically extend return window by 7 days so customer is not penalized.",
            "Assign backup courier partner if primary 3PL failed twice.",
            "Send SMS/WhatsApp confirmation with pickup OTP and agent contact window.",
        ],
        "recommended_channel": "WhatsApp / SMS + App Chat",
        "tone": "Apologetic, convenient, proactive",
        "reply_template": "Sorry for the repeated pickup trouble on order {order_id} ({product})! Per our Pickup Recovery SOP (POL-08), we have automatically extended your return window by 7 days so you won't lose eligibility, and scheduled a prioritized pickup slot with confirmed OTP alerts. Please confirm your preferred time slot and landmark so our partner reaches you without fail.",
    },
    {
        "policy_id": "POL-09",
        "intent": "Order Cancellation Issue",
        "title": "Order Cancellation & Pre-Dispatch Intercept SOP",
        "sla_target": "Attempt warehouse intercept within 4h before handover",
        "eligibility": "Orders in Confirmed/Packed status qualify for cancel/intercept; shipped orders may be refused at doorstep for full refund.",
        "checklist": [
            "Check live WMS state (`Confirmed`, `Packed`, `Manifested`, `Dispatched`).",
            "If `Confirmed`/`Packed`, cancel immediately and release prepaid refund.",
            "If `Dispatched`, advise doorstep refusal and flag return-to-origin (RTO).",
            "For seller auto-cancellations, send transparent apology + Rs 100 reorder coupon.",
        ],
        "recommended_channel": "App Chat / Push Notification",
        "tone": "Prompt, direct, honest about fulfillment stage",
        "reply_template": "We've checked the fulfillment status for order {order_id} ({product}). Under our Cancellation Policy (POL-09), orders not yet handed to the courier can be cancelled immediately with a full refund. If the parcel is already dispatched, you can simply refuse it at delivery and your full prepaid refund will trigger automatically once it scans back to our hub.",
    },
    {
        "policy_id": "POL-10",
        "intent": "Coupon / Promo Issue",
        "title": "Promo Code & Discount Adjustment SOP",
        "sla_target": "Eligibility check & resolution within 24h",
        "eligibility": "Verify T&C (min cart value, brand inclusion, single-use cap, payment method); grant goodwill credit only if UI/cart mismatch confirmed.",
        "checklist": [
            "Inspect coupon T&C against order SKU, cart subtotal, and payment method.",
            "Check checkout pricing snapshot for banner/cart mismatch bugs.",
            "If platform UI error confirmed, credit exact discount difference to wallet.",
            "If T&C excluded item, explain clearly and suggest qualifying alternative.",
        ],
        "recommended_channel": "App Chat / Email",
        "tone": "Clear, fair, concise",
        "reply_template": "Thank you for flagging the coupon issue on order {order_id}. Under our Promo Policy (POL-10), we are verifying the exact cart eligibility and offer terms (minimum value, brand inclusion, and payment method). If the discount was dropped due to a checkout display mismatch, we'll credit the exact difference straight to your wallet.",
    },
    {
        "policy_id": "POL-11",
        "intent": "Counterfeit / Dispute",
        "title": "Counterfeit Claim & Formal Dispute Escalation SOP",
        "sla_target": "Immediate L2 Dispute Desk escalation; 4h initial response",
        "eligibility": "All counterfeit, chargeback, consumer-forum, or wrongful-QC-rejection disputes go to senior L2 Trust & Safety team.",
        "checklist": [
            "Route ticket immediately to L2 Dispute Desk / Trust & Safety queue.",
            "Request serial/batch code photos, unboxing video if available, and invoice.",
            "Place temporary hold on seller payout pending authenticity verification.",
            "Provide written resolution commitment (48–72h) and full refund if claim upheld.",
        ],
        "recommended_channel": "Email + Senior Agent Callback",
        "tone": "Serious, neutral, respectful, evidence-based",
        "reply_template": "Thank you for bringing this serious concern regarding order {order_id} ({product}) to our attention. Under our Authenticity & Dispute Escalation SOP (POL-11), I have escalated your case directly to our senior Trust & Safety Dispute Desk. Please reply with photos of the product label/batch code (and unboxing video if available) so we can complete a thorough review within 48 hours and ensure a fair resolution.",
    },
    {
        "policy_id": "POL-12",
        "intent": "Wallet / Loyalty Query",
        "title": "Wallet, Credits & Loyalty Points SOP",
        "sla_target": "Standard resolution within 24h",
        "eligibility": "Loyalty points vest after the return window closes; promotional credits cannot transfer to bank accounts.",
        "checklist": [
            "Inspect wallet/points ledger for pending vs expired vs redeemed entries.",
            "Explain return-window vesting timeline for new order points.",
            "Clarify promotional wallet expiry rules vs refundable cash-back credits.",
            "Re-credit expired goodwill balance once if caused by technical glitch.",
        ],
        "recommended_channel": "App Chat / Self-Serve FAQ",
        "tone": "Friendly, informative, crystal clear",
        "reply_template": "Happy to clarify your wallet and loyalty points query! Per our Loyalty Policy (POL-12), reward points credit automatically once an order's return window closes. Please note that promotional store credits have an expiry window and apply directly at checkout, while refunded cash credits can be used immediately or traced back to source. I'm checking your ledger now to confirm the exact balance.",
    },
]


def _pick_urgency(intent: str, sentiment: str, amount: float, is_dispute: int) -> str:
    if is_dispute or intent in ("Counterfeit / Dispute", "Payment / Double Charge"):
        return "Critical" if (amount >= 1800 or sentiment == "Negative") else "High"
    if intent in ("Wrong Item Delivered", "Missing Item", "Refund Delay", "Damaged / Quality Defect"):
        return "High" if (sentiment == "Negative" or amount >= 2500) else "Medium"
    if intent in ("Late Delivery", "Return Pickup Failed", "Order Cancellation Issue"):
        return "High" if sentiment == "Negative" else "Medium"
    return "Low" if sentiment != "Negative" else "Medium"


def _add_light_noise(text: str, rng: np.random.Generator) -> str:
    """Inject realistic minor casing / punctuation variation."""
    r = rng.random()
    if r < 0.08:
        text = text.lower()
    elif r < 0.14:
        text = text.replace(".", "!!")
    elif r < 0.18:
        text = "Hi team, " + text
    elif r < 0.22:
        text = text + " Pls resolve ASAP."
    return text


def generate_all() -> dict[str, int]:
    ensure_dirs()
    rng = np.random.default_rng(RANDOM_SEED)

    # 1. Brands
    dim_brands = pd.DataFrame(
        BRAND_CATALOG, columns=["brand_id", "brand_name", "business_type", "price_tier"]
    )
    dim_brands.to_csv(RAW_DIR / "dim_brands.csv", index=False)

    # 2. Warehouses
    dim_warehouses = pd.DataFrame(
        WAREHOUSE_CATALOG,
        columns=["warehouse_id", "warehouse_name", "region", "hub_tier", "lat", "lon"],
    )
    dim_warehouses.to_csv(RAW_DIR / "dim_warehouses.csv", index=False)

    # 3. SKUs
    sku_rows = []
    start_dt = pd.Timestamp(START_DATE)
    for i in range(1, N_SKUS + 1):
        b = dim_brands.iloc[rng.integers(0, len(dim_brands))]
        cat = rng.choice(CATEGORY_BY_BT[b["business_type"]])
        lo, hi = PRICE_RANGE_BY_TIER[b["price_tier"]]
        mrp = int(round(rng.integers(lo, hi + 1) / 50) * 50)
        launch_offset = int(rng.integers(-180, 120))
        sku_rows.append(
            {
                "sku_id": f"SKU-{i:04d}",
                "brand_id": b["brand_id"],
                "brand_name": b["brand_name"],
                "business_type": b["business_type"],
                "category": cat,
                "product_name": f"{b['brand_name']} {cat}",
                "mrp_inr": mrp,
                "launch_date": (start_dt + pd.Timedelta(days=launch_offset)).strftime("%Y-%m-%d"),
            }
        )
    dim_skus = pd.DataFrame(sku_rows)
    dim_skus.to_csv(RAW_DIR / "dim_skus.csv", index=False)

    # 4. Customers
    tiers = rng.choice(CITY_TIERS, size=N_CUSTOMERS, p=[0.44, 0.34, 0.22])
    cities = [rng.choice(CITIES_BY_TIER[t]) for t in tiers]
    segments = rng.choice(["New", "Repeat", "VIP"], size=N_CUSTOMERS, p=[0.35, 0.50, 0.15])
    signup_offsets = rng.integers(-400, NUM_DAYS, size=N_CUSTOMERS)
    dim_customers = pd.DataFrame(
        {
            "customer_id": [f"CUST-{i:05d}" for i in range(1, N_CUSTOMERS + 1)],
            "city_tier": tiers,
            "city": cities,
            "customer_segment": segments,
            "signup_date": [(start_dt + pd.Timedelta(days=int(x))).strftime("%Y-%m-%d") for x in signup_offsets],
            "preferred_channel": rng.choice(CHANNELS, size=N_CUSTOMERS, p=[0.40, 0.16, 0.16, 0.22, 0.06]),
        }
    )
    dim_customers.to_csv(RAW_DIR / "dim_customers.csv", index=False)

    # 5. Agents
    agent_tiers = rng.choice(["L1", "L2", "Dispute Desk"], size=N_AGENTS, p=[0.62, 0.26, 0.12])
    dim_agents = pd.DataFrame(
        {
            "agent_id": [f"AGT-{i:03d}" for i in range(1, N_AGENTS + 1)],
            "agent_tier": agent_tiers,
            "shift": rng.choice(["Morning", "Afternoon", "Night"], size=N_AGENTS, p=[0.42, 0.40, 0.18]),
            "tenure_months": rng.integers(3, 42, size=N_AGENTS),
        }
    )
    dim_agents.to_csv(RAW_DIR / "dim_agents.csv", index=False)

    # 6. Policy KB JSON
    with open(POLICY_KB_PATH, "w", encoding="utf-8") as f:
        json.dump(POLICY_KB, f, indent=2, ensure_ascii=False)

    # 7. Ground-truth spikes CSV
    pd.DataFrame(GROUND_TRUTH_SPIKES).to_csv(RAW_DIR / "ground_truth_spikes.csv", index=False)

    # 8. Orders (60,000 orders across 180 days with realistic festive surge)
    day_indices = np.arange(NUM_DAYS)
    dates = [start_dt + pd.Timedelta(days=int(d)) for d in day_indices]
    day_weights = np.ones(NUM_DAYS)
    for idx, dt in enumerate(dates):
        if dt.dayofweek in (5, 6):  # weekend uplift
            day_weights[idx] *= 1.18
        if pd.Timestamp("2026-10-18") <= dt <= pd.Timestamp("2026-11-06"):  # Diwali peak
            day_weights[idx] *= 1.55
    day_weights /= day_weights.sum()

    order_day_idx = rng.choice(day_indices, size=N_ORDERS, p=day_weights)
    order_dates = [dates[i] for i in order_day_idx]
    cust_idx = rng.integers(0, N_CUSTOMERS, size=N_ORDERS)
    sku_idx = rng.integers(0, N_SKUS, size=N_ORDERS)
    wh_idx = rng.choice(len(dim_warehouses), size=N_ORDERS, p=[0.24, 0.25, 0.22, 0.14, 0.15])
    payment_modes = rng.choice(PAYMENT_MODES, size=N_ORDERS, p=[0.62, 0.38])
    discounts = rng.choice([0, 10, 15, 20, 30, 40, 50], size=N_ORDERS, p=[0.18, 0.18, 0.14, 0.20, 0.14, 0.10, 0.06])

    sku_mrp = dim_skus["mrp_inr"].values[sku_idx]
    order_values = np.round(sku_mrp * (1 - discounts / 100.0), 0)
    promised_days = np.where(dim_customers["city_tier"].values[cust_idx] == "Metro", 3,
                    np.where(dim_customers["city_tier"].values[cust_idx] == "Tier-2", 5, 7))
    promised_days = promised_days + rng.integers(0, 2, size=N_ORDERS)

    fact_orders = pd.DataFrame(
        {
            "order_id": [f"ORD-{i:06d}" for i in range(1, N_ORDERS + 1)],
            "order_date": [d.strftime("%Y-%m-%d") for d in order_dates],
            "customer_id": dim_customers["customer_id"].values[cust_idx],
            "sku_id": dim_skus["sku_id"].values[sku_idx],
            "brand_id": dim_skus["brand_id"].values[sku_idx],
            "warehouse_id": dim_warehouses["warehouse_id"].values[wh_idx],
            "city_tier": dim_customers["city_tier"].values[cust_idx],
            "city": dim_customers["city"].values[cust_idx],
            "payment_mode": payment_modes,
            "discount_pct": discounts,
            "order_value_inr": order_values,
            "promised_delivery_date": [
                (d + pd.Timedelta(days=int(p))).strftime("%Y-%m-%d")
                for d, p in zip(order_dates, promised_days)
            ],
        }
    )
    fact_orders.to_csv(RAW_DIR / "fact_orders.csv", index=False)

    # 9. Support tickets (~24K realistic baseline + 4 injected incidents + post-fix recovery)
    # Build lookup arrays for fast sampling
    base_intent_probs = np.array([
        0.16,  # Late Delivery
        0.07,  # Wrong Item Delivered
        0.12,  # Refund Delay
        0.14,  # Size / Fit Issue
        0.09,  # Damaged / Quality Defect
        0.05,  # Missing Item
        0.06,  # Payment / Double Charge
        0.09,  # Return Pickup Failed
        0.06,  # Order Cancellation Issue
        0.06,  # Coupon / Promo Issue
        0.04,  # Counterfeit / Dispute
        0.06,  # Wallet / Loyalty Query
    ])
    base_intent_probs /= base_intent_probs.sum()

    # Select orders that generate tickets (baseline ~34%, higher during incidents)
    ord_dates_ts = pd.to_datetime(fact_orders["order_date"])
    brand_names = dim_brands.set_index("brand_id")["brand_name"].to_dict()
    sku_cat_map = dim_skus.set_index("sku_id")["category"].to_dict()
    cust_seg_map = dim_customers.set_index("customer_id")["customer_segment"].to_dict()
    cust_ch_map = dim_customers.set_index("customer_id")["preferred_channel"].to_dict()

    l1_agents = dim_agents[dim_agents["agent_tier"] == "L1"]["agent_id"].values
    l2_agents = dim_agents[dim_agents["agent_tier"] == "L2"]["agent_id"].values
    disp_agents = dim_agents[dim_agents["agent_tier"] == "Dispute Desk"]["agent_id"].values

    ticket_rows = []
    t_counter = 1
    end_cap = start_dt + pd.Timedelta(days=NUM_DAYS - 1)

    for row in fact_orders.itertuples(index=False):
        odate = pd.Timestamp(row.order_date)
        bname = brand_names[row.brand_id]
        # Incident contact date approximation (1–4 days post-order)
        ticket_prob = 0.30
        in_inc1 = (row.warehouse_id == "WH-BOM") and (pd.Timestamp("2026-08-08") <= odate <= pd.Timestamp("2026-08-22"))
        in_inc2 = (bname == "VelvetKnot") and (pd.Timestamp("2026-09-03") <= odate <= pd.Timestamp("2026-09-20"))
        in_inc3 = (row.payment_mode == "Prepaid") and (pd.Timestamp("2026-10-01") <= odate <= pd.Timestamp("2026-10-08"))
        in_inc4 = (row.city_tier in ("Tier-2", "Tier-3")) and (pd.Timestamp("2026-10-20") <= odate <= pd.Timestamp("2026-11-03"))
        post_fix = odate >= pd.Timestamp("2026-11-06")

        if in_inc1:
            ticket_prob += 0.28
        if in_inc2:
            ticket_prob += 0.34
        if in_inc3:
            ticket_prob += 0.16
        if in_inc4:
            ticket_prob += 0.18
        if post_fix and row.warehouse_id == "WH-BOM":
            ticket_prob -= 0.05

        if rng.random() > ticket_prob:
            continue

        # Shift ticket date inside incident window when triggered
        lag_days = int(rng.integers(1, 5))
        tdate = min(odate + pd.Timedelta(days=lag_days), end_cap)

        # Compute conditional intent distribution
        probs = base_intent_probs.copy()
        if (row.warehouse_id == "WH-BOM") and (pd.Timestamp("2026-08-10") <= tdate <= pd.Timestamp("2026-08-24")):
            probs[INTENTS.index("Wrong Item Delivered")] += 0.72
            probs[INTENTS.index("Missing Item")] += 0.42
        if (bname == "VelvetKnot") and (pd.Timestamp("2026-09-05") <= tdate <= pd.Timestamp("2026-09-22")):
            probs[INTENTS.index("Size / Fit Issue")] += 0.78
            probs[INTENTS.index("Damaged / Quality Defect")] += 0.62
        if (row.payment_mode == "Prepaid") and (pd.Timestamp("2026-10-02") <= tdate <= pd.Timestamp("2026-10-09")):
            probs[INTENTS.index("Refund Delay")] += 0.62
            probs[INTENTS.index("Payment / Double Charge")] += 0.40
        if (row.city_tier in ("Tier-2", "Tier-3")) and (pd.Timestamp("2026-10-22") <= tdate <= pd.Timestamp("2026-11-05")):
            probs[INTENTS.index("Late Delivery")] += 0.56
            probs[INTENTS.index("Return Pickup Failed")] += 0.36
        # Post-fix improvements for DiD evaluation
        if tdate >= pd.Timestamp("2026-11-06"):
            if row.warehouse_id == "WH-BOM":
                probs[INTENTS.index("Wrong Item Delivered")] *= 0.45
                probs[INTENTS.index("Missing Item")] *= 0.55
            if row.payment_mode == "Prepaid":
                probs[INTENTS.index("Refund Delay")] *= 0.62
            if bname == "VelvetKnot":
                probs[INTENTS.index("Size / Fit Issue")] *= 0.55
                probs[INTENTS.index("Damaged / Quality Defect")] *= 0.55

        probs /= probs.sum()
        intent = str(rng.choice(INTENTS, p=probs))

        # Sentiment distribution realistic per intent
        if intent in ("Counterfeit / Dispute", "Payment / Double Charge", "Damaged / Quality Defect", "Wrong Item Delivered", "Missing Item"):
            sentiment = str(rng.choice(["Negative", "Neutral", "Positive"], p=[0.84, 0.14, 0.02]))
        elif intent in ("Wallet / Loyalty Query", "Coupon / Promo Issue"):
            sentiment = str(rng.choice(["Negative", "Neutral", "Positive"], p=[0.30, 0.56, 0.14]))
        else:
            sentiment = str(rng.choice(["Negative", "Neutral", "Positive"], p=[0.66, 0.29, 0.05]))

        # Dispute flag
        dispute_prob = 0.82 if intent == "Counterfeit / Dispute" else (
            0.22 if intent in ("Damaged / Quality Defect", "Wrong Item Delivered", "Missing Item", "Payment / Double Charge") else 0.05
        )
        is_dispute = int(rng.random() < dispute_prob)

        urgency = _pick_urgency(intent, sentiment, float(row.order_value_inr), is_dispute)
        sla_target = SLA_TARGET_HOURS[urgency]

        # Channel (prefer customer's channel 60%, else random; disputes skew Email/Call)
        if is_dispute and rng.random() < 0.45:
            channel = str(rng.choice(["Email", "Call", "Social"], p=[0.48, 0.37, 0.15]))
        elif rng.random() < 0.58:
            channel = cust_ch_map[row.customer_id]
        else:
            channel = str(rng.choice(CHANNELS, p=[0.38, 0.18, 0.16, 0.22, 0.06]))

        # Agent assignment by urgency/dispute
        if is_dispute or urgency == "Critical":
            agent_id = str(rng.choice(disp_agents))
        elif urgency == "High":
            agent_id = str(rng.choice(l2_agents))
        else:
            agent_id = str(rng.choice(l1_agents))

        # Operational SLA metrics (elevated during outages, improved post-fix)
        frt_mult = 1.0
        res_mult = 1.0
        if in_inc3 and intent in ("Refund Delay", "Payment / Double Charge"):
            frt_mult = 1.55
            res_mult = 1.80
        elif in_inc4 and intent in ("Late Delivery", "Return Pickup Failed"):
            frt_mult = 1.45
            res_mult = 1.65
        elif post_fix and intent in ("Refund Delay", "Wrong Item Delivered"):
            frt_mult = 0.72
            res_mult = 0.68

        first_resp_hrs = round(float(np.clip(rng.lognormal(np.log(sla_target * 0.22 * frt_mult), 0.55), 0.2, 72.0)), 2)
        resolution_hrs = round(float(np.clip(first_resp_hrs + rng.lognormal(np.log(sla_target * 0.58 * res_mult), 0.62), 0.8, 210.0)), 2)
        sla_breached = int(resolution_hrs > sla_target)

        repeat_prob = 0.12 + (0.24 if sla_breached else 0.0) + (0.14 if sentiment == "Negative" else 0.0) + (0.10 if intent == "Refund Delay" else 0.0)
        if post_fix and intent == "Refund Delay":
            repeat_prob -= 0.12
        repeat_contact_7d = int(rng.random() < np.clip(repeat_prob, 0.04, 0.75))
        reopened_flag = int(rng.random() < (0.16 if sla_breached else 0.05))

        csat_base = 4.35 - (1.45 if sla_breached else 0.0) - (0.75 if sentiment == "Negative" else 0.0) - (0.55 if repeat_contact_7d else 0.0) + (0.35 if sentiment == "Positive" else 0.0)
        csat_score = int(np.clip(round(rng.normal(csat_base, 0.65)), 1, 5))

        dispute_amt = round(float(row.order_value_inr), 0) if is_dispute else 0.0
        refund_amt = round(float(row.order_value_inr * rng.uniform(0.6, 1.0)), 0) if (
            intent in ("Refund Delay", "Wrong Item Delivered", "Damaged / Quality Defect", "Missing Item", "Payment / Double Charge", "Counterfeit / Dispute")
            and rng.random() < 0.72
        ) else 0.0

        status = str(rng.choice(["Resolved", "Escalated", "Open", "Pending Customer"], p=[0.81, 0.07, 0.06, 0.06]))
        if tdate >= pd.Timestamp("2026-11-24"):
            status = str(rng.choice(["Resolved", "Open", "Escalated", "Pending Customer"], p=[0.48, 0.26, 0.12, 0.14]))

        # Compose realistic free-text customer message with natural ambiguity & sentiment cues
        cat = sku_cat_map[row.sku_id]
        r_msg = rng.random()
        if r_msg < 0.08:
            template = str(rng.choice(GENERIC_OVERLAP_MSGS))
        elif r_msg < 0.17:
            template = AMBIGUOUS_SNIPPETS[intent]
        else:
            template = str(rng.choice(MESSAGE_TEMPLATES[intent]))
        msg = template.format(
            product=cat.lower(),
            brand=bname,
            oid=row.order_id,
            days=int(rng.integers(3, 14)),
            city=row.city,
            size=str(rng.choice(["XS", "S", "M", "L", "XL", "8", "9"])),
            amt=int(row.order_value_inr),
            disc=int(max(100, round(row.order_value_inr * 0.2))),
        )
        # Attach realistic sentiment wording ~78% of the time (leaves realistic subtle noise)
        if rng.random() < 0.78:
            s_phrase = str(rng.choice(SENTIMENT_PHRASES[sentiment]))
            if s_phrase:
                msg = f"{msg} {s_phrase}"
        msg = _add_light_noise(msg, rng)

        ticket_rows.append(
            {
                "ticket_id": f"TKT-{t_counter:06d}",
                "order_id": row.order_id,
                "ticket_date": tdate.strftime("%Y-%m-%d"),
                "customer_id": row.customer_id,
                "customer_segment": cust_seg_map[row.customer_id],
                "brand_id": row.brand_id,
                "brand_name": bname,
                "sku_id": row.sku_id,
                "warehouse_id": row.warehouse_id,
                "city_tier": row.city_tier,
                "city": row.city,
                "payment_mode": row.payment_mode,
                "channel": channel,
                "agent_id": agent_id,
                "message_text": msg,
                "intent_category": intent,
                "sentiment_label": sentiment,
                "urgency_level": urgency,
                "is_dispute": is_dispute,
                "dispute_amount_inr": dispute_amt,
                "refund_issued_inr": refund_amt,
                "first_response_hrs": first_resp_hrs,
                "resolution_hrs": resolution_hrs,
                "sla_target_hrs": sla_target,
                "sla_breached": sla_breached,
                "repeat_contact_7d": repeat_contact_7d,
                "reopened_flag": reopened_flag,
                "csat_score": csat_score,
                "status": status,
            }
        )
        t_counter += 1

    fact_tickets = pd.DataFrame(ticket_rows).sort_values(["ticket_date", "ticket_id"]).reset_index(drop=True)
    fact_tickets.to_csv(RAW_DIR / "fact_tickets.csv", index=False)

    # 10. Action tracker seed CSV (links operational incidents to fixes & DiD tracking)
    action_tracker = pd.DataFrame(
        [
            {
                "action_id": "ACT-001",
                "incident_id": "INC-001",
                "issue_area": "WH-BOM Wrong/Missing Item Surge",
                "root_cause": "Faulty barcode scanner on packing lane B",
                "agreed_fix": "Replace scanner + enforce double-scan weight check before dispatch",
                "owner": "Supply Chain Ops — West",
                "status": "Implemented — Monitoring",
                "pre_start_date": "2026-08-10",
                "fix_live_date": "2026-11-06",
                "target_date": "2026-08-30",
                "target_metric": "Wrong/Missing Item ticket share at WH-BOM",
                "control_group": "Non-BOM Warehouses",
            },
            {
                "action_id": "ACT-002",
                "incident_id": "INC-002",
                "issue_area": "VelvetKnot Size & Stitching Defects",
                "root_cause": "Fabric mill switch without size-chart update or seam QC",
                "agreed_fix": "Publish revised garment measurement chart + 10% batch seam audit",
                "owner": "Category & Brand QA",
                "status": "Implemented — Monitoring",
                "pre_start_date": "2026-09-05",
                "fix_live_date": "2026-11-06",
                "target_date": "2026-09-28",
                "target_metric": "Size/Quality ticket share for VelvetKnot",
                "control_group": "Other Apparel Brands",
            },
            {
                "action_id": "ACT-003",
                "incident_id": "INC-003",
                "issue_area": "Prepaid Refund Delay & Double Debit",
                "root_cause": "UPI settlement webhook retry bug",
                "agreed_fix": "Deploy idempotent webhook + instant UPI refund credit on QC scan",
                "owner": "Payments & FinOps",
                "status": "Implemented — Monitoring",
                "pre_start_date": "2026-10-02",
                "fix_live_date": "2026-11-06",
                "target_date": "2026-10-15",
                "target_metric": "Prepaid Refund Delay SLA Breach %",
                "control_group": "Non-Refund Support Tickets",
            },
            {
                "action_id": "ACT-004",
                "incident_id": "INC-004",
                "issue_area": "Festive Tier-2/3 Late Delivery & Pickup",
                "root_cause": "3PL hub congestion during Diwali peak",
                "agreed_fix": "Onboard backup regional courier + auto-extend return window 7 days",
                "owner": "Logistics & 3PL Partnerships",
                "status": "In Progress",
                "pre_start_date": "2026-10-22",
                "fix_live_date": "2026-11-06",
                "target_date": "2026-11-30",
                "target_metric": "Tier-2/3 Late Delivery & Pickup Failed %",
                "control_group": "Metro City Orders",
            },
            {
                "action_id": "ACT-005",
                "incident_id": "PROACTIVE",
                "issue_area": "Repeat Contacts on High-Urgency Disputes",
                "root_cause": "Agents lacked standardized SOP reply & ARN sharing",
                "agreed_fix": "Roll out Grounded RAG Copilot for L1/L2 + proactive WhatsApp ARN ping",
                "owner": "CX Product & AI Ops",
                "status": "Pilot Running",
                "pre_start_date": "2026-10-01",
                "fix_live_date": "2026-11-06",
                "target_date": "2026-12-15",
                "target_metric": "7-Day Repeat Contact %",
                "control_group": "Low-Urgency Queries",
            },
        ]
    )
    action_tracker.to_csv(RAW_DIR / "action_tracker.csv", index=False)

    summary = {
        "dim_brands": len(dim_brands),
        "dim_warehouses": len(dim_warehouses),
        "dim_skus": len(dim_skus),
        "dim_customers": len(dim_customers),
        "dim_agents": len(dim_agents),
        "policy_kb": len(POLICY_KB),
        "fact_orders": len(fact_orders),
        "fact_tickets": len(fact_tickets),
        "ground_truth_spikes": len(GROUND_TRUTH_SPIKES),
        "action_tracker": len(action_tracker),
    }
    print("Generated synthetic dataset:", json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    generate_all()
