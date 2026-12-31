import frappe
from frappe import _
from frappe.utils import flt, today

from loan_management.leave_encashment_sync import RETURNED_FIELD, get_returned


def get_encashment_remaining(employee):
	"""Leave Encashment Amount - Advance Taken + Added Back (can be negative)."""
	v = frappe.db.get_value(
		"Employee", employee, ["custom_encashment_amount", "custom_advance_amount"], as_dict=True
	)
	if not v:
		return 0
	return flt(flt(v.custom_encashment_amount) - flt(v.custom_advance_amount) + get_returned(employee), 2)


def log_negative_encashment(employee, amount, remaining_before, loan_application=None, loan=None, note=""):
	"""Call right after an encashment deduction. Creates a "Negative Leave Encashment" record
	when the deduction took the employee's Leave Encashment balance below zero."""
	amount = flt(amount)
	if not employee or amount <= 0:
		return None

	remaining_after = flt(flt(remaining_before) - amount, 2)
	if remaining_after >= 0:
		return None

	doc = frappe.get_doc(
		{
			"doctype": "Negative Leave Encashment",
			"employee": employee,
			"posting_date": today(),
			"loan_application": loan_application,
			"loan": loan,
			"loan_amount": amount,
			"remaining_before": flt(remaining_before, 2),
			"negative_amount": flt(min(amount, -remaining_after), 2),
			"remarks": note,
		}
	)
	doc.insert(ignore_permissions=True)
	frappe.msgprint(
		_("Leave Encashment balance is now negative ({0}). Record {1} created.").format(
			frappe.bold(remaining_after), frappe.bold(doc.name)
		),
		alert=True,
		indicator="orange",
	)
	return doc.name


def cancel_negative_logs(loan_application=None, loan=None):
	"""A loan was cancelled / deleted: its negative-encashment records are cancelled with it."""
	filters = {"status": ["!=", "Cancelled"]}
	if loan_application:
		filters["loan_application"] = loan_application
	elif loan:
		filters["loan"] = loan
	else:
		return

	for name in frappe.get_all("Negative Leave Encashment", filters=filters, pluck="name"):
		doc = frappe.get_doc("Negative Leave Encashment", name)
		doc.status = "Cancelled"
		if flt(doc.returned_amount):
			doc.add_comment(
				"Info",
				_("Loan cancelled or returned. {0} had already been added back to the employee's Encashment Remaining - please review.").format(
					frappe.bold(doc.returned_amount)
				),
			)
		doc.save(ignore_permissions=True)


def add_to_employee_encashment(employee, amount, reference):
	"""Plus `amount` into the employee's Encashment REMAINING only.
	The total Leave Encashment Amount is left alone: the amount is kept in "Encashment Added Back"."""
	if not frappe.db.has_column("Employee", RETURNED_FIELD):
		frappe.throw(_("Field 'Encashment Added Back' is missing on Employee. Please run bench migrate."))

	v = frappe.db.get_value(
		"Employee", employee,
		["custom_encashment_amount", "custom_advance_amount", RETURNED_FIELD, "custom_remaining_amount"],
		as_dict=True,
	)
	if not v:
		frappe.throw(_("Employee {0} not found").format(employee))

	returned = flt(flt(v.get(RETURNED_FIELD)) + flt(amount), 2)
	remaining = flt(flt(v.custom_encashment_amount) - flt(v.custom_advance_amount) + returned, 2)
	frappe.db.set_value("Employee", employee, {RETURNED_FIELD: returned, "custom_remaining_amount": remaining})
	frappe.get_doc("Employee", employee).add_comment(
		"Info",
		_("Encashment Remaining {0} -> {1} (+{2} added back via {3}). Leave Encashment Amount unchanged.").format(
			flt(v.custom_remaining_amount), frappe.bold(remaining), frappe.bold(flt(amount, 2)), reference
		),
	)
