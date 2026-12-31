import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime

from loan_management.negative_encashment import add_to_employee_encashment


class NegativeLeaveEncashment(Document):
	def validate(self):
		self.validate_saved_returns()
		self.apply_new_returns()
		self.update_totals()

	def on_trash(self):
		if any(r.applied for r in self.returns):
			frappe.throw(
				_("This record has returns that were already added to the employee's Leave Encashment. "
				  "It is a permanent log and cannot be deleted. Cancel it instead."),
				frappe.PermissionError,
			)

	def validate_saved_returns(self):
		"""Rows that were already applied are a permanent log: no edit, no delete."""
		before = self.get_doc_before_save()
		if before:
			now = {r.name: r for r in self.returns}
			for old in before.returns:
				if not old.applied:
					continue
				row = now.get(old.name)
				if not row:
					frappe.throw(_("Row {0}: an applied return cannot be removed").format(old.idx))
				if flt(row.amount) != flt(old.amount) or str(row.return_date) != str(old.return_date):
					frappe.throw(_("Row {0}: an applied return cannot be changed").format(old.idx))

		for r in self.returns:
			if flt(r.amount) <= 0:
				frappe.throw(_("Row {0}: Amount must be greater than 0").format(r.idx))

	def apply_new_returns(self):
		new_rows = [r for r in self.returns if not r.applied]
		if not new_rows:
			return
		if self.status == "Cancelled":
			frappe.throw(_("This record is Cancelled. Returns cannot be added."))

		total = 0
		for r in new_rows:
			r.applied = 1
			r.added_by = frappe.session.user
			r.added_on = now_datetime()
			total += flt(r.amount)

		# Same transaction as this save: if the save fails, the Employee is not touched either
		add_to_employee_encashment(self.employee, total, self.name or _("a new Negative Leave Encashment record"))

	def update_totals(self):
		self.returned_amount = flt(sum(flt(r.amount) for r in self.returns if r.applied), 2)
		self.balance_negative = flt(max(flt(self.negative_amount) - self.returned_amount, 0), 2)
		if self.status != "Cancelled":
			self.status = "Cleared" if self.balance_negative <= 0 else "Open"
