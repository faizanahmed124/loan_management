import frappe
from frappe import _
from frappe.utils import cint, flt


@frappe.whitelist()
def get_source_split(loan):
	"""Which sources a loan is recovered from. Used by the "Recovery Sources" table on HR Loan.

	A Gratuity loan whose application has "Also Deduct 1 Installment from Bonus & Leave Encashment"
	ticked is recovered from Gratuity (monthly), plus one installment from Leave Encashment
	(deducted at loan creation) and one from Bonus (recovered when bonus is processed).
	"""
	from loan_management.employee_loan_tab import _source_split

	doc = frappe.get_doc("HR Loan", loan)
	doc.check_permission("read")

	extra_deduction = bool(
		doc.loan_source == "Gratuity"
		and doc.loan_application
		and frappe.db.has_column("HR Loan Application", "also_deduct_from_bonus_encashment")
		and cint(
			frappe.db.get_value("HR Loan Application", doc.loan_application, "also_deduct_from_bonus_encashment")
		)
	)

	schedule = frappe.get_all(
		"HR Loan Repayment Schedule",
		filters={"parent": doc.name, "parenttype": "HR Loan"},
		fields=["total_payment", "is_paid"],
	)

	split = _source_split(doc, schedule, extra_deduction)
	return {
		"extra_deduction": extra_deduction,
		"installment": flt(doc.monthly_installment_amount),
		"split": split,
	}
