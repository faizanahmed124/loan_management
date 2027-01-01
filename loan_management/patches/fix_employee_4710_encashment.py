import frappe
from frappe.utils import flt

EMPLOYEE = "4710"
# Only ONE installment (5,000) of the employee's Gratuity loan should be taken from Leave Encashment.
# Earlier cancelled / re-created loans left extra amounts in "Encashment Advance Taken".
CORRECT_ADVANCE = 5000


def execute():
	"""Employee 4710: Leave Encashment Amount = their Leave Encashment, Advance Taken = 5,000,
	Encashment Remaining recalculated."""
	if not frappe.db.exists("Employee", EMPLOYEE):
		return

	has_returned = frappe.db.has_column("Employee", "custom_encashment_returned")
	fields = ["custom_encashment_amount", "custom_advance_amount", "custom_remaining_amount"]
	v = frappe.db.get_value("Employee", EMPLOYEE, fields, as_dict=True)
	returned = flt(frappe.db.get_value("Employee", EMPLOYEE, "custom_encashment_returned")) if has_returned else 0

	le_total = frappe.db.sql(
		"SELECT SUM(encashment_amount) FROM `tabLeave Encashment` WHERE employee = %s AND docstatus < 2", EMPLOYEE
	)[0][0]
	encashment = flt(le_total, 2) if le_total else flt(v.custom_encashment_amount)
	remaining = flt(encashment - CORRECT_ADVANCE + returned, 2)

	if (
		flt(v.custom_encashment_amount) == encashment
		and flt(v.custom_advance_amount) == CORRECT_ADVANCE
		and flt(v.custom_remaining_amount) == remaining
	):
		return  # already correct

	frappe.db.set_value(
		"Employee", EMPLOYEE,
		{"custom_encashment_amount": encashment, "custom_advance_amount": CORRECT_ADVANCE, "custom_remaining_amount": remaining},
	)
	frappe.get_doc("Employee", EMPLOYEE).add_comment(
		"Info",
		"Leave Encashment corrected: amount {0} -> {1}, advance {2} -> {3}, remaining {4} -> {5}".format(
			v.custom_encashment_amount, encashment, v.custom_advance_amount, CORRECT_ADVANCE, v.custom_remaining_amount, remaining
		),
	)
	frappe.db.commit()
	print(f"Employee {EMPLOYEE}: amount {encashment}, advance {CORRECT_ADVANCE}, remaining {remaining}")
