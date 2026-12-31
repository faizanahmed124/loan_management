# Leave Encashment -> Employee: the amount of an employee's Leave Encashment is copied onto the
# Employee's "Leave Encashment Amount" automatically (no console script needed).
#
# Employee.custom_encashment_remaining = Leave Encashment Amount - Advance Taken + Added Back
# "Added Back" (custom_encashment_returned) only comes from Negative Leave Encashment returns:
# it raises the Remaining, never the total Leave Encashment Amount.

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import flt

RETURNED_FIELD = "custom_encashment_returned"


def setup_encashment_fields():
	"""after_migrate - Employee field that holds the amount added back through Negative Leave Encashment."""
	if frappe.db.exists("Custom Field", {"dt": "Employee", "fieldname": RETURNED_FIELD}):
		return
	create_custom_fields({
		"Employee": [{
			"fieldname": RETURNED_FIELD,
			"label": "Encashment Added Back",
			"fieldtype": "Currency",
			"read_only": 1,
			"no_copy": 1,
			"insert_after": "custom_advance_amount",
			"description": "Added through Negative Leave Encashment returns. Raises Encashment Remaining only.",
		}]
	})


def get_returned(employee):
	"""Amount added back to this employee's Encashment Remaining (0 before the field exists)."""
	if not frappe.db.has_column("Employee", RETURNED_FIELD):
		return 0
	return flt(frappe.db.get_value("Employee", employee, RETURNED_FIELD))


def set_employee_encashment(employee, total):
	"""Put `total` into the Employee's Leave Encashment Amount and refresh Encashment Remaining."""
	v = frappe.db.get_value("Employee", employee, ["custom_encashment_amount", "custom_advance_amount"], as_dict=True)
	if not v:
		return False
	total = flt(total, 2)
	if flt(v.custom_encashment_amount) == total:
		return False
	remaining = flt(total - flt(v.custom_advance_amount) + get_returned(employee), 2)
	frappe.db.set_value(
		"Employee", employee, {"custom_encashment_amount": total, "custom_remaining_amount": remaining}
	)
	return flt(v.custom_encashment_amount)


def sync_employee_encashment(doc, method=None):
	"""Leave Encashment on_update / on_cancel / on_trash: employee amount = sum of their Leave Encashments."""
	if not doc.get("employee") or not frappe.db.has_column("Employee", "custom_encashment_amount"):
		return

	exclude = doc.name if method in ("on_cancel", "on_trash") else None
	total = frappe.db.sql(
		"""SELECT IFNULL(SUM(encashment_amount), 0) FROM `tabLeave Encashment`
		WHERE employee = %s AND docstatus < 2 AND name != %s""",
		(doc.employee, exclude or ""),
	)[0][0]

	old = set_employee_encashment(doc.employee, total)
	if old is not False:
		frappe.get_doc("Employee", doc.employee).add_comment(
			"Info",
			"Leave Encashment Amount {0} -> {1} (from Leave Encashment {2})".format(old, flt(total, 2), doc.name),
		)


def sync_missing_encashments():
	"""One-off catch-up (patch): employees that have a Leave Encashment but whose Employee amount is
	still empty. Never overwrites an amount that is already there."""
	setup_encashment_fields()
	rows = frappe.db.sql(
		"""SELECT le.employee, SUM(le.encashment_amount) AS total
		FROM `tabLeave Encashment` le JOIN `tabEmployee` e ON e.name = le.employee
		WHERE le.docstatus < 2 AND IFNULL(e.custom_encashment_amount, 0) = 0
		GROUP BY le.employee HAVING total > 0""",
		as_dict=True,
	)
	for r in rows:
		set_employee_encashment(r.employee, r.total)
	return len(rows)
