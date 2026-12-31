import frappe


def execute():
	"""Employees that already have a Leave Encashment but an empty Employee amount get it filled in."""
	if not frappe.db.has_column("Employee", "custom_encashment_amount"):
		return
	from loan_management.leave_encashment_sync import sync_missing_encashments
	count = sync_missing_encashments()
	frappe.db.commit()
	print(f"Leave Encashment amount filled in for {count} employee(s)")
