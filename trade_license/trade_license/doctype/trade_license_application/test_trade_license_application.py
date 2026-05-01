# Copyright (c) 2024, pranjal and Contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.exceptions import ValidationError


class TestTradeLicenseApplication(FrappeTestCase):
    def setUp(self):
        """Set up test data for trade license registration."""
        self.test_data = {
			"trade_type": "General Trade",
			"date_of_application": "2024-12-31",
			"applicant_first_name": "John",
			"applicant_last_name": "Doe",
			"father__husband_first_name": "Richard",
			"father__husband_last_name": "Doe",
			"mobile_number": 9876543210,
			"ward": "Ward-1",
			"firm_name": "Test Firm",
			"firm_type": "Private",
			"houseplotbuilding_no": "123",
			"street": "Main Street",
			"pin_code": "123456",
			"state": "Test State",
			"country": "Test Country",
			"items": [
				{"item_name": "Test Item 1", "quantity": 5, "rate": 100},
				{"item_name": "Test Item 2", "quantity": 3, "rate": 200},
			],
			"documents": {
				"staff_attested_rent_agreement": "rent_agreement.pdf",
				"government_id_proof": "id_proof.pdf",
				"self_certificate": "self_certificate.pdf",
			}
		}

    def create_trade_license(self, data=None):
        """Helper function to create a trade license."""
        data = data or self.test_data
        trade_license = frappe.get_doc({
            "doctype": "Trade License",
            "applicant_name": data["applicant_name"],
            "trade_name": data["trade_name"],
            "business_type": data["business_type"],
            "address": data["address"],
            "items": data["items"],
        })
        print("create_trade_license\n\n")
        return trade_license

    def test_trade_license_creation(self):
        """Test successful creation of a trade license."""
        trade_license = self.create_trade_license()
        trade_license.insert()
        self.assertTrue(trade_license.name)
        self.assertEqual(trade_license.status, "Draft")
        self.assertEqual(len(trade_license.items), 2)

    def test_negative_quantity(self):
        """Ensure negative quantity is not allowed."""
        data = self.test_data.copy()
        data["items"][0]["quantity"] = -1
        trade_license = self.create_trade_license(data)
        self.assertRaises(ValidationError, trade_license.insert)

    def test_empty_mandatory_fields(self):
        """Ensure mandatory fields are validated."""
        data = self.test_data.copy()
        data["applicant_name"] = ""
        trade_license = self.create_trade_license(data)
        self.assertRaises(ValidationError, trade_license.insert)

    def test_status_transition(self):
        """Test valid and invalid status transitions."""
        trade_license = self.create_trade_license()
        trade_license.insert()
        trade_license.submit()
        self.assertEqual(trade_license.status, "Submitted")

        # Try to cancel the submitted license
        trade_license.cancel()
        self.assertEqual(trade_license.status, "Cancelled")

        # Test invalid transition back to draft
        self.assertRaises(ValidationError, trade_license.submit)

    def test_total_amount_calculation(self):
        """Test the total amount calculation based on items."""
        trade_license = self.create_trade_license()
        trade_license.insert()
        expected_total = sum(item["quantity"] * item["rate"] for item in self.test_data["items"])
        self.assertEqual(trade_license.total_amount, expected_total)

    def test_duplicate_trade_name(self):
        """Ensure duplicate trade names are not allowed."""
        trade_license1 = self.create_trade_license()
        trade_license1.insert()

        trade_license2 = self.create_trade_license()
        self.assertRaises(ValidationError, trade_license2.insert)
