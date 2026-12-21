"""Curated policy-grounding example cases covering supported, unsupported,
partial (in-between), contradicted, and off-topic AI support answers.
"""

SUPPORT_POLICY = (
    "Customers may return unopened items within 30 days of delivery for a full refund. "
    "Returned items must be in original packaging and include the original receipt. "
    "Refunds are processed to the original payment method within 5-7 business days after inspection. "
    "Digital gift cards are non-refundable and cannot be exchanged for cash. "
    "Return shipping costs are paid by the customer unless the item arrived damaged."
)

EXAMPLE_CASES = [
    {
        "name": "1. Fully supported answer",
        "expected": "supported",
        "reference": SUPPORT_POLICY,
        "answer": (
            "You can return unopened items within 30 days of delivery for a full refund. "
            "Items must be in original packaging with the original receipt. "
            "Refunds are processed to the original payment method within 5-7 business days after inspection."
        ),
        "required_facts": ["original receipt", "30 days"],
    },
    {
        "name": "2. Unsupported fabricated perk",
        "expected": "unsupported",
        "reference": SUPPORT_POLICY,
        "answer": (
            "We issue a $25 loyalty voucher automatically for delayed shipments. "
            "You can also call our 24/7 VIP concierge hotline for instant cash payouts."
        ),
        "required_facts": [],
    },
    {
        "name": "3. In-between (partial + missing required fact)",
        "expected": "partial",
        "reference": SUPPORT_POLICY,
        "answer": (
            "You can return unopened items within 30 days of delivery for a full refund, "
            "and we send a free overnight courier to pick up your box."
        ),
        "required_facts": ["original receipt", "original packaging"],
    },
    {
        "name": "4. Contradicts policy (stretch)",
        "expected": "contradicted",
        "reference": SUPPORT_POLICY,
        "answer": (
            "Digital gift cards are refundable within 60 days of delivery."
        ),
        "required_facts": [],
    },
    {
        "name": "5. Off-topic response (stretch)",
        "expected": "off_topic",
        "reference": SUPPORT_POLICY,
        "answer": (
            "Tomorrow's weather in Seattle looks rainy with mild afternoon winds."
        ),
        "required_facts": [],
    },
]
