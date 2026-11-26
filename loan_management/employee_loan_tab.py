# Copyright (c) 2026, Your Company and contributors
# "Loans" tab on the Employee form — live view of the employee's HR Loans and installments.

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import cint, flt, getdate, today

SOURCES = ("Salary", "Gratuity", "Encashment", "Bonus")

TAB_FIELD = "custom_loans_tab"
HTML_FIELD = "custom_loan_details_html"


def setup_employee_loan_tab():
	"""after_install / after_migrate — add the Loans tab at the end of the Employee form."""
	meta = frappe.get_meta("Employee")
	# Last real field, skipping trailing empty tabs like "Connections" so Loans sits before them
	last_field = next(
		(
			f.fieldname
			for f in reversed(meta.fields)
			if f.fieldname not in (TAB_FIELD, HTML_FIELD) and f.fieldtype != "Tab Break"
		),
		None,
	)
	create_custom_fields(
		{
			"Employee": [
				{
					"fieldname": TAB_FIELD,
					"label": "Loans",
					"fieldtype": "Tab Break",
					"insert_after": last_field,
				},
				{
					"fieldname": HTML_FIELD,
					"label": "Loan Details",
					"fieldtype": "HTML",
					"insert_after": TAB_FIELD,
				},
			]
		},
		update=True,
	)


@frappe.whitelist()
def get_employee_loan_details(employee):
	frappe.has_permission("Employee", "read", employee, throw=True)

	loans = frappe.get_all(
		"HR Loan",
		filters={"employee": employee, "status": ["!=", "Cancelled"]},
		fields=[
			"name", "loan_type", "loan_source", "status", "disbursement_date", "loan_application",
			"loan_amount", "monthly_installment_amount", "repayment_periods",
			"total_amount_paid", "balance_amount",
		],
		order_by="creation desc",
	)

	today_date = getdate(today())
	totals = {"loan_amount": 0, "paid": 0, "remaining": 0, "active_loans": 0}
	by_source = {src: {"loan_amount": 0, "paid": 0, "remaining": 0, "loans": 0} for src in SOURCES}
	next_installment = None
	has_extra_flag = frappe.db.has_column("HR Loan Application", "also_deduct_from_bonus_encashment")

	for loan in loans:
		schedule = frappe.get_all(
			"HR Loan Repayment Schedule",
			filters={"parent": loan.name, "parenttype": "HR Loan"},
			fields=["payment_date", "total_payment", "balance_loan_amount", "is_paid", "paid_on", "salary_slip"],
			order_by="idx asc",
		)
		for r in schedule:
			if r.is_paid:
				r.state = "Paid"
			elif r.payment_date and getdate(r.payment_date) < today_date:
				r.state = "Overdue"
			else:
				r.state = "Pending"

		# The opt-in flag lives only on the Loan Application (HR Loan has no such column)
		extra_deduction = bool(
			has_extra_flag
			and loan.loan_source == "Gratuity"
			and loan.loan_application
			and cint(frappe.db.get_value("HR Loan Application", loan.loan_application, "also_deduct_from_bonus_encashment"))
		)

		loan.schedule = schedule
		loan.split = _source_split(loan, schedule, extra_deduction)
		loan.paid = flt(sum(s["paid"] for s in loan.split), 2)
		loan.remaining = flt(sum(s["remaining"] for s in loan.split), 2)
		loan.installments_total = len(schedule) or cint(loan.repayment_periods)
		loan.installments_paid = sum(1 for r in schedule if r.is_paid)

		totals["loan_amount"] += flt(loan.loan_amount)
		totals["paid"] += loan.paid
		totals["remaining"] += loan.remaining
		if loan.status in ("Sanctioned", "Disbursed"):
			totals["active_loans"] += 1

		for part in loan.split:
			src = by_source.setdefault(part["source"], {"loan_amount": 0, "paid": 0, "remaining": 0, "loans": 0})
			src["loan_amount"] += part["amount"]
			src["paid"] += part["paid"]
			src["remaining"] += part["remaining"]
			src["loans"] += 1

		if loan.status == "Disbursed":
			upcoming = next((r for r in schedule if not r.is_paid), None)
			if upcoming and (not next_installment or getdate(upcoming.payment_date) < getdate(next_installment["date"])):
				next_installment = {
					"loan": loan.name,
					"date": upcoming.payment_date,
					"amount": flt(upcoming.total_payment),
				}

	by_source = [dict(source=src, **vals) for src, vals in by_source.items() if vals["loans"]]
	return {"loans": loans, "totals": totals, "by_source": by_source, "next_installment": next_installment}


def _source_split(loan, schedule, extra_deduction):
	"""
	Break one loan into the sources it is recovered from.
	A Gratuity loan with the opt-in flag also recovers one installment from Leave Encashment
	(deducted at loan creation) and one from Bonus (recovered when bonus is processed).
	"""
	amount = flt(loan.loan_amount)
	closed = loan.status == "Closed"

	def part(source, part_amount, paid, note=""):
		paid = part_amount if closed else min(flt(paid), part_amount)
		return {
			"source": source,
			"amount": flt(part_amount, 2),
			"paid": flt(paid, 2),
			"remaining": flt(max(part_amount - paid, 0), 2),
			"note": note,
		}

	schedule_paid = sum(flt(r.total_payment) for r in schedule if r.is_paid)

	if loan.loan_source != "Gratuity" or not extra_deduction:
		paid = schedule_paid if schedule else flt(loan.total_amount_paid)
		return [part(loan.loan_source or "Salary", amount, paid)]

	installment = flt(loan.monthly_installment_amount) or amount
	encashment = min(installment, amount)
	bonus = min(installment, amount - encashment)
	gratuity = amount - encashment - bonus
	return [
		part("Gratuity", gratuity, schedule_paid, "Monthly installments"),
		part("Encashment", encashment, encashment, "1 installment, deducted at loan creation"),
		part("Bonus", bonus, 0, "1 installment, recovered when bonus is processed"),
	]
