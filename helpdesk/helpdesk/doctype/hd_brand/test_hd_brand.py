import frappe
import pytest


def create_test_brand(brand_name: str = "Test Brand", brand_code: str = "TB") -> object:
    """Helper to create a test brand."""
    doc = frappe.get_doc({
        "doctype": "HD Brand",
        "brand_name": brand_name,
        "brand_code": brand_code,
    })
    doc.insert(ignore_permissions=True)
    return doc


class TestHDBrand:
    def teardown_method(self):
        frappe.db.rollback()

    def test_create_brand(self):
        doc = create_test_brand("Unit Test Brand", "UTB")
        assert doc.name == "Unit Test Brand"
        assert doc.brand_code == "UTB"
        assert doc.disabled == 0

    def test_duplicate_brand_name_raises(self):
        create_test_brand("Duplicate Test", "DT1")
        with pytest.raises(frappe.UniqueValidationError):
            create_test_brand("Duplicate Test", "DT2")

    def test_disable_brand(self):
        doc = create_test_brand("Disable Test Brand", "DTB")
        doc.disabled = 1
        doc.save()
        doc.reload()
        assert doc.disabled == 1
