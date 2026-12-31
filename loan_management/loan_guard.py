import frappe
from frappe import _


def validate_employee_active(doc, method=None):
	"""No new loan / loan application for an employee who is not Active (Inactive, Left, Suspended)."""
	if not doc.is_new() or not doc.get("employee"):
		return

	status = frappe.db.get_value("Employee", doc.employee, "status")
	if status and status != "Active":
		frappe.throw(
			_("Employee {0} ({1}) is {2}. A loan cannot be created until the employee is Active.").format(
				frappe.bold(doc.employee), doc.get("employee_name") or "", frappe.bold(status)
			),
			title=_("Employee Not Active"),
		)


@frappe.whitelist()
def get_inactive_employees_with_loans():
	"""Loans still running for employees who are Inactive / Left.
	Only returned to users who can manage HR Loans (HR Manager, System Manager, ...)."""
	if not frappe.has_permission("HR Loan", "write"):
		return []

	rows = frappe.db.sql(
		"""
		SELECT l.name AS loan, l.employee, l.employee_name, e.status AS employee_status,
			l.status AS loan_status, l.loan_amount, l.balance_amount
		FROM `tabHR Loan` l
		JOIN `tabEmployee` e ON e.name = l.employee
		WHERE e.status != 'Active'
			AND l.docstatus < 2
			AND (l.status = 'Sanctioned' OR (l.status = 'Disbursed' AND IFNULL(l.balance_amount, 0) > 0))
		ORDER BY e.status, l.employee
		""",
		as_dict=True,
	)
	for r in rows:
		r["url"] = "/app/hr-loan/" + r.loan
	return rows
