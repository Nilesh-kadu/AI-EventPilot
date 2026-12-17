
from services.vendor_price_enrichment import extract_catering_price


def test_rupees_per_plate():
    result = extract_catering_price("Catering starts at ₹800 per plate")
    assert result["price_per_plate"] == 800


def test_rs_per_person():
    result = extract_catering_price("Rs. 1,200 per person")
    assert result["price_per_plate"] == 1200


def test_inr_package_price():
    result = extract_catering_price("Package price: INR 50,000")
    assert result["total_price"] == 50000


def test_package_price_format():
    result = extract_catering_price("Event package price is ₹75,000")
    assert result["total_price"] == 75000


def test_price_unavailable():
    result = extract_catering_price("Contact us for catering details")
    assert result["price_per_plate"] is None
    assert result["total_price"] is None
