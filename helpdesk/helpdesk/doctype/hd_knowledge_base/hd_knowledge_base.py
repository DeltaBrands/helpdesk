"""HD Knowledge Base controller."""
from __future__ import annotations

import frappe
from frappe.model.document import Document


class HDKnowledgeBase(Document):
    def validate(self) -> None:
        if self.chunk_size is not None and self.chunk_size <= 0:
            frappe.throw("chunk_size pozitif olmali")
        if self.chunk_overlap is not None and self.chunk_overlap < 0:
            frappe.throw("chunk_overlap negatif olamaz")
        if (
            self.chunk_size is not None
            and self.chunk_overlap is not None
            and self.chunk_overlap >= self.chunk_size
        ):
            frappe.throw("chunk_overlap, chunk_size degerinden kucuk olmali")
        if not self.embedding_dim or self.embedding_dim <= 0:
            self.embedding_dim = 768
