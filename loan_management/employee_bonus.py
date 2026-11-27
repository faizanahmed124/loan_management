# Copyright (c) 2026, Your Company and contributors
# Employee bonus accrual — one Basic Pay per bonus year (1 July → 30 June), earned month by month.

import frappe
from dateutil.relativedelta import relativedelta
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import add_days, flt, getdate, today

BONUS_FIELD = "custom_employee_bonus"
MONTHS_FIELD = "custom_bonus_months"
BONUS_YEAR_START_MONTH = 7  # July
MIN_SERVICE_MONTHS = 3
ELIGIBLE_EMPLOYMENT_TYPE = "Permanent"  # Daily Wages etc. get no bonus


def setup_employee_bonus_fields():
	"""after_migrate — make sure the bonus fields exist, with Bonus Months right above Employee Bonus."""
	if not frappe.db.exists("Custom Field", {"dt": "Employee", "fieldname": BONUS_FIELD}):
		create_custom_fields({
			"Employee": [{
				"fieldname": BONUS_FIELD,
				"label": "Employee bonus",
				"fieldtype": "Currency",
				"read_only": 1,
				"insert_after": "custom_consumed_gratuity_amount",
			}]
		})

	bonus_cf = frappe.db.get_value(
		"Custom Field", {"dt": "Employee", "fieldname": BONUS_FIELD}, ["name", "insert_after"], as_dict=True
	)
	if not frappe.db.exists("Custom Field", {"dt": "Employee", "fieldname": MONTHS_FIELD}):
		create_custom_fields({
			"Employee": [{
				"fieldname": MONTHS_FIELD,
				"label": "Bonus Months",
				"fieldtype": "Int",
				"read_only": 1,
				"insert_after": bonus_cf.insert_after,
				"description": "Completed months in the current bonus year (July – June)",
			}]
		})
	# Keep Employee Bonus directly below Bonus Months
	if bonus_cf.insert_after != MONTHS_FIELD:
		frappe.db.set_value("Custom Field", bonus_cf.name, "insert_after", MONTHS_FIELD)
		frappe.clear_cache(doctype="Employee")


def get_bonus(basic_pay, date_of_joining, employment_type=None, as_on=None):
	"""
	Returns (months, amount).
	- Only Permanent employees get a bonus.
	- Bonus year runs 1 July → 30 June.
	- Employee needs at least 3 completed months of service to be eligible.
	- Amount = Basic Pay × completed months this bonus year ÷ 12
	  (counted from 1 July, or from joining if they joined during the year).
	"""
	if employment_type != ELIGIBLE_EMPLOYMENT_TYPE or not date_of_joining or not flt(basic_pay):
		return 0, 0

	as_on = getdate(as_on or today())
	joining = getdate(date_of_joining)
	if _completed_months(joining, as_on) < MIN_SERVICE_MONTHS:
		return 0, 0

	year = as_on.year if as_on.month >= BONUS_YEAR_START_MONTH else as_on.year - 1
	start = max(getdate(f"{year}-{BONUS_YEAR_START_MONTH:02d}-01"), joining)
	# A month counts once its last day is reached, so 30 June gives the full 12 months
	months = min(_completed_months(start, add_days(as_on, 1)), 12)
	return months, flt(flt(basic_pay) * months / 12, 2)


def _completed_months(start, end):
	if end < start:
		return 0
	delta = relativedelta(end, start)
	return delta.years * 12 + delta.months


def set_employee_bonus(doc, method=None):
	"""Employee validate — refresh bonus months and amount."""
	if not doc.meta.has_field(BONUS_FIELD):
		return
	months, amount = get_bonus(doc.get("custom_basic_pay"), doc.date_of_joining, doc.employment_type)
	doc.set(BONUS_FIELD, amount)
	if doc.meta.has_field(MONTHS_FIELD):
		doc.set(MONTHS_FIELD, months)


def update_all_employee_bonus():
	"""Daily — months tick over without anyone saving the Employee, so refresh everyone."""
	meta = frappe.get_meta("Employee")
	if not (meta.has_field(BONUS_FIELD) and meta.has_field(MONTHS_FIELD)):
		return
	employees = frappe.get_all(
		"Employee",
		filters={"status": "Active"},
		fields=["name", "custom_basic_pay", "date_of_joining", "employment_type", BONUS_FIELD, MONTHS_FIELD],
	)
	for emp in employees:
		months, amount = get_bonus(emp.custom_basic_pay, emp.date_of_joining, emp.employment_type)
		if months != emp.get(MONTHS_FIELD) or flt(amount, 2) != flt(emp.get(BONUS_FIELD), 2):
			frappe.db.set_value(
				"Employee", emp.name, {BONUS_FIELD: amount, MONTHS_FIELD: months}, update_modified=False
			)
	frappe.db.commit()


@frappe.whitelist()
def calculate_bonus(basic_pay, date_of_joining, employment_type=None):
	months, amount = get_bonus(basic_pay, date_of_joining, employment_type)
	return {"months": months, "amount": amount}
