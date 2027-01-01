"""Leave Encashment payout that would go negative -> make it 0.

Paid Leave = Leave Encashment Amount - Advance Taken - Income Tax. When it is below zero, the amount that is
short is taken out of "Advance Taken" (so the payout becomes 0) and recovered from the employee's next salary
instead:

* an employee with a Gratuity loan: the amount is added to the loan's next installment. The part that the loan
  itself took from Leave Encashment is also taken off the loan's "Encashment Installment Taken".
* an employee without any Gratuity loan installment to add to: a new single-installment loan is created for
  the amount, due with the next salary.

Every installment raised this way is locked: only Administrator can change it.
"""

import frappe
from frappe import _
from frappe.utils import add_months, flt, formatdate, get_first_day, getdate, today

REPORT = (
	"work_order_management.work_order_management.report."
	"employee_leave_encashment_report.employee_leave_encashment_report"
)
ADJUSTMENT_NOTE = "from Leave Encashment"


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


def _new_loan_date():
	"""Same month as the installments that are added to: this month if today is the 1st, else next month."""
	first = get_first_day(today())
	return first if getdate(today()) == getdate(first) else add_months(first, 1)


def _plan_for_row(row):
	from loan_management.hr_loan_management.doctype.hr_loan.hr_loan import encashment_installment_taken

	shortfall = flt(-flt(row.paid_leave), 2)
	advance = flt(frappe.db.get_value("Employee", row.employee, "custom_advance_amount"))
	# the advance can only come down to 0: anything beyond that (e.g. tax bigger than the encashment) stays
	to_place = flt(min(shortfall, advance), 2)
	cannot = flt(shortfall - to_place, 2)

	candidates = []
	for name in frappe.get_all(
		"HR Loan",
		filters={"employee": row.employee, "status": "Disbursed", "loan_source": "Gratuity"},
		pluck="name",
		order_by="creation",
	):
		doc = frappe.get_doc("HR Loan", name)
		upcoming = sorted(
			(r for r in doc.repayment_schedule if not r.is_paid and getdate(r.payment_date) >= getdate(today())),
			key=lambda r: getdate(r.payment_date),
		)
		if upcoming:
			candidates.append((name, flt(encashment_installment_taken(doc)), upcoming[0]))

	left = to_place
	items = []
	for name, taken, nxt in candidates:
		move = flt(min(left, taken), 2)   # the part that the loan took from Leave Encashment
		items.append(
			frappe._dict(
				loan=name, taken=taken, move=move, extra=0,
				row_name=nxt.name, row_date=str(nxt.payment_date), current_installment=flt(nxt.total_payment),
			)
		)
		left = flt(left - move, 2)

	new_loan = 0
	if left > 0:
		if items:
			items[0].extra = left   # the rest goes into the same loan's next installment
		else:
			new_loan = left
		left = 0
	for i in items:
		i.add = flt(i.move + i.extra, 2)
		i.new_installment = flt(i.current_installment + i.add, 2)
	items = [i for i in items if i.add > 0]

	return frappe._dict(
		employee=row.employee,
		employee_name=row.employee_name,
		amount=flt(row.amount),
		advance=flt(row.advance),
		income_tax=flt(row.income_tax),
		paid_leave=flt(row.paid_leave),
		items=items,
		new_loan=new_loan,
		new_loan_date=str(_new_loan_date()) if new_loan else None,
		still_negative=cannot,
	)


@frappe.whitelist()
def preview(filters=None):
	"""Employees whose Paid Leave is negative and what would be done for each."""
	_check_permission()
	if isinstance(filters, str):
		filters = frappe.parse_json(filters)
	return [_plan_for_row(r) for r in _negative_rows(filters)]


@frappe.whitelist()
def apply(filters=None, employees=None):
	"""Make every listed negative payout 0 (see the module docstring). Returns one entry per employee."""
	_check_permission()
	if isinstance(filters, str):
		filters = frappe.parse_json(filters)
	if isinstance(employees, str):
		employees = frappe.parse_json(employees)

	done = []
	for plan in [_plan_for_row(r) for r in _negative_rows(filters)]:
		if employees and plan.employee not in employees:
			continue
		if not plan["items"] and not plan.new_loan:
			continue
		try:
			placed = _apply_plan(plan)
			done.append({"employee": plan.employee, "moved": placed})
		except Exception:
			frappe.db.rollback()
			frappe.log_error(frappe.get_traceback(), f"Fix negative paid leave failed for {plan.employee}")
			done.append({"employee": plan.employee, "error": 1})
	return done


def _apply_plan(plan):
	from loan_management.hr_loan_management.doctype.hr_loan.hr_loan import _update_encashment

	placed = 0
	for item in plan["items"]:
		placed += _apply_item(plan.employee, item)
	if flt(plan.new_loan) > 0:
		placed += _create_adjustment_loan(plan.employee, flt(plan.new_loan))

	placed = flt(placed, 2)
	if placed > 0:
		_update_encashment(plan.employee, -placed)   # advance goes down, so the payout comes back to 0 (commits)
	return placed


def _apply_item(employee, item):
	from loan_management.hr_loan_management.doctype.hr_loan.hr_loan import recalculate_schedule_from_row

	doc = frappe.get_doc("HR Loan", item.loan)
	row = next((r for r in doc.repayment_schedule if r.name == item.row_name), None)
	if not row or row.is_paid:
		return 0
	before = flt(row.total_payment)

	frappe.flags.allow_locked_change = True   # this function itself may touch a locked installment
	try:
		recalculate_schedule_from_row(doc.name, row.name, flt(before + item.add, 2))
	finally:
		frappe.flags.allow_locked_change = False

	doc = frappe.get_doc("HR Loan", item.loan)
	target = next((r for r in doc.repayment_schedule if str(r.payment_date) == item.row_date), None)
	added = flt(flt(target.total_payment) - before, 2) if target else 0
	if added <= 0:
		return 0

	note = "+{0} {1} on {2}".format(added, ADJUSTMENT_NOTE, formatdate(today()))
	if target.get("adjustment_note"):
		note = "{0}; {1}".format(target.adjustment_note, note)
	frappe.db.set_value("HR Loan Repayment Schedule", target.name, {"locked": 1, "adjustment_note": note})
	frappe.db.set_value(
		"HR Loan", doc.name,
		{"encashment_installment_taken": flt(item.taken - min(item.move, added), 2), "encashment_installment_set": 1},
	)

	text = _(
		"Leave Encashment payout was negative: {0} added to the installment of {1} (now {2}). That installment is locked."
	).format(added, formatdate(item.row_date), flt(target.total_payment))
	doc.add_comment("Info", text)
	frappe.get_doc("Employee", employee).add_comment("Info", "{0} ({1})".format(text, doc.name))
	return added


def _adjustment_loan_type():
	return frappe.db.get_value("HR Loan Type", {"is_active": 1, "loan_name": "Personal"}) or frappe.db.get_value(
		"HR Loan Type", {"is_active": 1}
	)


def _create_adjustment_loan(employee, amount):
	"""A single-installment loan for `amount`, due with the next salary. No Journal Entry and no Gratuity
	movement: it only takes over what the Leave Encashment payout could not cover."""
	from loan_management.hr_loan_management.doctype.hr_loan.hr_loan import update_employee_loan_summary

	loan_type = _adjustment_loan_type()
	if not loan_type:
		frappe.throw(_("No active HR Loan Type found"))
	due = _new_loan_date()

	loan = frappe.new_doc("HR Loan")
	loan.update(
		{
			"employee": employee,
			"company": frappe.db.get_value("Employee", employee, "company"),
			"loan_type": loan_type,
			"loan_amount": amount,
			"monthly_installment_amount": amount,
			"repayment_periods": 1,
			"loan_source": "Salary",   # recovered from salary; never touches Gratuity
			"status": "Disbursed",
			"disbursement_date": today(),
			"encashment_installment_set": 1,
		}
	)
	loan.append(
		"repayment_schedule",
		{
			"payment_date": due,
			"principal_amount": amount,
			"interest_amount": 0,
			"total_payment": amount,
			"balance_loan_amount": 0,
			"locked": 1,
			"adjustment_note": "{0} {1} on {2} (no Gratuity loan installment to add to)".format(
				amount, ADJUSTMENT_NOTE, formatdate(today())
			),
		},
	)
	loan.insert(ignore_permissions=True)

	text = _(
		"Leave Encashment payout was negative and there is no Gratuity loan installment to add it to: "
		"new loan {0} of {1}, one installment on {2} (locked)."
	).format(loan.name, amount, formatdate(due))
	loan.add_comment("Info", text)
	frappe.get_doc("Employee", employee).add_comment("Info", text)
	update_employee_loan_summary(employee)
	return amount
