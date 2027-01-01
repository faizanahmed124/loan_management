"""Leave Encashment payout that would go negative.

Paid Leave = Leave Encashment Amount - Advance Taken - Income Tax. When it is below zero, the part that
a Gratuity loan took from Leave Encashment (its "1 installment from Bonus & Leave Encashment") is given
back to the employee's encashment, so the payout becomes 0, and the same amount is added to the loan's
next installment. That installment is then locked: only Administrator can change it.
"""

import frappe
from frappe import _
from frappe.utils import flt, formatdate, getdate, today

REPORT = (
	"work_order_management.work_order_management.report."
	"employee_leave_encashment_report.employee_leave_encashment_report"
)


def _check_permission():
	roles = frappe.get_roles()
	if not ("HR Manager" in roles or "System Manager" in roles):
		frappe.throw(_("Only HR Manager can adjust Leave Encashment installments"), frappe.PermissionError)


def _negative_rows(filters):
	"""Rows of the Employee Leave Encashment Report whose Paid Leave is below zero."""
	import importlib

	report = importlib.import_module(REPORT)
	f = frappe._dict(filters or {})
	f.pop("summary", None)
	return [r for r in report.get_rows(f) if flt(r.paid_leave) < 0]


def _plan_for_row(row):
	from loan_management.hr_loan_management.doctype.hr_loan.hr_loan import encashment_installment_taken

	left = flt(-flt(row.paid_leave), 2)
	items = []
	loans = frappe.get_all(
		"HR Loan",
		filters={"employee": row.employee, "status": "Disbursed", "loan_source": "Gratuity"},
		pluck="name",
		order_by="creation",
	)
	for name in loans:
		if left <= 0:
			break
		doc = frappe.get_doc("HR Loan", name)
		taken = flt(encashment_installment_taken(doc))
		if taken <= 0:
			continue
		upcoming = sorted(
			(r for r in doc.repayment_schedule if not r.is_paid and getdate(r.payment_date) >= getdate(today())),
			key=lambda r: getdate(r.payment_date),
		)
		if not upcoming:
			continue
		nxt = upcoming[0]
		move = flt(min(left, taken), 2)
		items.append(
			frappe._dict(
				loan=name,
				taken=taken,
				move=move,
				row_name=nxt.name,
				row_date=str(nxt.payment_date),
				current_installment=flt(nxt.total_payment),
				new_installment=flt(flt(nxt.total_payment) + move, 2),
			)
		)
		left = flt(left - move, 2)

	return frappe._dict(
		employee=row.employee,
		employee_name=row.employee_name,
		amount=flt(row.amount),
		advance=flt(row.advance),
		income_tax=flt(row.income_tax),
		paid_leave=flt(row.paid_leave),
		items=items,
		still_negative=left,
	)


@frappe.whitelist()
def preview(filters=None):
	"""Employees whose Paid Leave is negative and what would be moved for each."""
	_check_permission()
	if isinstance(filters, str):
		filters = frappe.parse_json(filters)
	return [_plan_for_row(r) for r in _negative_rows(filters)]


@frappe.whitelist()
def apply(filters=None, employees=None):
	"""Move the shortfall out of Leave Encashment into the loans' next installment and lock it."""
	_check_permission()
	if isinstance(filters, str):
		filters = frappe.parse_json(filters)
	if isinstance(employees, str):
		employees = frappe.parse_json(employees)

	done = []
	for plan in [_plan_for_row(r) for r in _negative_rows(filters)]:
		if employees and plan.employee not in employees:
			continue
		for item in plan["items"]:
			moved = _apply_item(plan.employee, item)
			if moved:
				done.append({"employee": plan.employee, "loan": item.loan, "moved": moved, "row_date": item.row_date})
	return done


def _apply_item(employee, item):
	from loan_management.hr_loan_management.doctype.hr_loan.hr_loan import (
		_update_encashment,
		recalculate_schedule_from_row,
	)

	doc = frappe.get_doc("HR Loan", item.loan)
	row = next((r for r in doc.repayment_schedule if r.name == item.row_name), None)
	if not row or row.is_paid:
		return 0
	before = flt(row.total_payment)

	frappe.flags.allow_locked_change = True   # this function itself may touch a locked installment
	try:
		recalculate_schedule_from_row(doc.name, row.name, flt(before + item.move, 2))
	finally:
		frappe.flags.allow_locked_change = False

	doc = frappe.get_doc("HR Loan", item.loan)
	target = next((r for r in doc.repayment_schedule if str(r.payment_date) == item.row_date), None)
	moved = flt(flt(target.total_payment) - before, 2) if target else 0
	if moved <= 0:
		return 0

	note = "+{0} from Leave Encashment on {1}".format(moved, formatdate(today()))
	if target.get("adjustment_note"):
		note = "{0}; {1}".format(target.adjustment_note, note)
	frappe.db.set_value("HR Loan Repayment Schedule", target.name, {"locked": 1, "adjustment_note": note})
	frappe.db.set_value(
		"HR Loan", doc.name,
		{"encashment_installment_taken": flt(item.taken - moved, 2), "encashment_installment_set": 1},
	)

	text = _(
		"Leave Encashment payout was negative: {0} moved from the Leave Encashment installment to the "
		"installment of {1} (now {2}). That installment is locked."
	).format(moved, formatdate(item.row_date), flt(target.total_payment))
	doc.add_comment("Info", text)
	frappe.get_doc("Employee", employee).add_comment("Info", "{0} ({1})".format(text, doc.name))

	_update_encashment(employee, -moved)   # advance goes down, so the payout comes back towards 0
	return moved
