"""Smoke tests for HD AI Prompt Template."""
import unittest

import frappe


class TestHDAIPromptTemplate(unittest.TestCase):
    def test_smoke_render(self):
        doc = frappe.new_doc("HD AI Prompt Template")
        doc.template_name = "_test_render_smoke"
        doc.category = "Custom"
        doc.system_prompt = "You are helpful."
        doc.user_prompt_template = "Hello {name}, ticket: {subject}"
        doc.variables = '["name","subject"]'
        out = doc.render({"name": "Ada", "subject": "Test"})
        self.assertEqual(out["user"], "Hello Ada, ticket: Test")
        self.assertEqual(out["system"], "You are helpful.")
