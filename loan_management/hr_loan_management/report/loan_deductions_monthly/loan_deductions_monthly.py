import frappe
from frappe import _
from frappe.utils import flt, get_first_day, get_last_day, getdate


def execute(filters=None):
    filters = frappe._dict(filters or {})
    month = int(filters.get("month") or getdate().month)
    year = int(filters.get("year") or getdate().year)
    filters.from_date = get_first_day(f"{year}-{month:02d}-01")
    filters.to_date = get_last_day(filters.from_date)

    data = get_data(filters)
    return get_columns(), data, None, None, get_summary(data)


def get_columns():
    return [
        {"label": _("Employee"), "fieldname": "employee", "fieldtype": "Link", "options": "Employee", "width": 100},
        {"label": _("Employee Name"), "fieldname": "employee_name", "fieldtype": "Data", "width": 180},
        {"label": _("Department"), "fieldname": "department", "fieldtype": "Link", "options": "Department", "width": 150},
        {"label": _("Loan"), "fieldname": "loan", "fieldtype": "Link", "options": "HR Loan", "width": 130},
        {"label": _("Loan Type"), "fieldname": "loan_type", "fieldtype": "Link", "options": "HR Loan Type", "width": 120},
        {"label": _("Deduction Source"), "fieldname": "loan_source", "fieldtype": "Data", "width": 120},
        {"label": _("Also Bonus/Encashment"), "fieldname": "also_bonus_enc", "fieldtype": "Data", "width": 130},
        {"label": _("Due Date"), "fieldname": "payment_date", "fieldtype": "Date", "width": 100},
        {"label": _("Principal"), "fieldname": "principal_amount", "fieldtype": "Currency", "width": 100},
        {"label": _("Interest"), "fieldname": "interest_amount", "fieldtype": "Currency", "width": 90},
        {"label": _("Installment"), "fieldname": "total_payment", "fieldtype": "Currency", "width": 110},
        {"label": _("Status"), "fieldname": "paid_status", "fieldtype": "Data", "width": 80},
        {"label": _("Salary Slip"), "fieldname": "salary_slip", "fieldtype": "Link", "options": "Salary Slip", "width": 130},
        {"label": _("Loan Amount"), "fieldname": "loan_amount", "fieldtype": "Currency", "width": 110},
        {"label": _("Total Paid"), "fieldname": "total_amount_paid", "fieldtype": "Currency", "width": 110},
        {"label": _("Balance"), "fieldname": "balance_amount", "fieldtype": "Currency", "width": 110},
    ]


def get_data(filters):
    conditions = [
        "l.docstatus < 2",
        "l.status IN ('Disbursed', 'Closed')",
        "rs.payment_date BETWEEN %(from_date)s AND %(to_date)s",
    ]
    if filters.get("company"):
        conditions.append("l.company = %(company)s")
    if filters.get("employee"):
        conditions.append("l.employee = %(employee)s")
    if filters.get("loan_source"):
        conditions.append("l.loan_source = %(loan_source)s")

    rows = frappe.db.sql(
        f"""
        SELECT
            l.employee, l.employee_name, e.department,
            l.name AS loan, l.loan_type, l.loan_source,
            IF(a.also_deduct_from_bonus_encashment = 1, 'Yes', '') AS also_bonus_enc,
            rs.payment_date, rs.principal_amount, rs.interest_amount, rs.total_payment,
            IF(rs.is_paid = 1, 'Paid', 'Pending') AS paid_status,
            rs.salary_slip,
            l.loan_amount, l.total_amount_paid, l.balance_amount
        FROM `tabHR Loan` l
        JOIN `tabHR Loan Repayment Schedule` rs
            ON rs.parent = l.name AND rs.parenttype = 'HR Loan'
        LEFT JOIN `tabEmployee` e ON e.name = l.employee
        LEFT JOIN `tabHR Loan Application` a ON a.name = l.loan_application
        WHERE {" AND ".join(conditions)}
        ORDER BY l.loan_source, l.employee, rs.payment_date
        """,
        filters,
        as_dict=True,
    )

    data = []
    current_source = None
    sub = None

    for r in rows:
        src = r.loan_source or "Other"
        if src != current_source:
            if sub is not None:
                data.append(sub)
            current_source = src
            sub = {
                "employee_name": _("Total — {0}").format(src),
                "is_total": 1,
                "principal_amount": 0,
                "interest_amount": 0,
                "total_payment": 0,
            }
        data.append(r)
        sub["principal_amount"] += flt(r.principal_amount)
        sub["interest_amount"] += flt(r.interest_amount)
        sub["total_payment"] += flt(r.total_payment)
    if sub is not None:
        data.append(sub)

    if rows:
        data.append({
            "employee_name": _("GRAND TOTAL"),
            "is_total": 1,
            "principal_amount": sum(flt(r.principal_amount) for r in rows),
            "interest_amount": sum(flt(r.interest_amount) for r in rows),
            "total_payment": sum(flt(r.total_payment) for r in rows),
        })
    return data


def get_summary(data):
    rows = [d for d in data if not d.get("is_total")]
    if not rows:
        return []
    summary = [
        {"label": _("Employees"), "value": len({d["employee"] for d in rows}), "datatype": "Int"},
        {"label": _("Total Deduction"), "value": sum(flt(d["total_payment"]) for d in rows), "datatype": "Currency"},
    ]
    for src in ("Salary", "Bonus", "Gratuity", "Encashment"):
        amt = sum(flt(d["total_payment"]) for d in rows if d.get("loan_source") == src)
        if amt:
            summary.append({"label": _("From {0}").format(src), "value": amt, "datatype": "Currency"})
    return summary
