// Reminder for loan managers: Inactive / Left employees who still have a running loan.
// Shown on every desk load, whenever a loan page is opened, and every 15 minutes while open.
// The server returns an empty list for users without HR Loan write permission, so nobody else sees it.
(function () {
	const REPEAT_MS = 15 * 60 * 1000;
	const LOAN_ROUTES = ["hr-loan", "hr-loan-application", "hr-loan-type", "loan-deductions-monthly"];
	let dialog_open = false;

	function esc(v) {
		return frappe.utils.escape_html(v == null ? "" : String(v));
	}

	function show(rows) {
		if (!rows.length || dialog_open) return;
		dialog_open = true;

		const body = rows
			.map(
				(r) => `<tr>
					<td><a href="${r.url}">${esc(r.loan)}</a></td>
					<td>${esc(r.employee)} &mdash; ${esc(r.employee_name)}</td>
					<td><span class="indicator-pill red">${esc(r.employee_status)}</span></td>
					<td>${esc(r.loan_status)}</td>
					<td class="text-right">${format_currency(r.balance_amount || 0)}</td>
				</tr>`
			)
			.join("");

		const d = frappe.msgprint({
			title: __("Loans of Inactive / Left Employees"),
			indicator: "red",
			wide: true,
			message: `
				<p>${__(
					"These employees are no longer Active but still have a running loan. Please settle or delete their loan."
				)}</p>
				<table class="table table-bordered table-sm">
					<thead><tr>
						<th>${__("Loan")}</th><th>${__("Employee")}</th><th>${__("Employee Status")}</th>
						<th>${__("Loan Status")}</th><th class="text-right">${__("Balance")}</th>
					</tr></thead>
					<tbody>${body}</tbody>
				</table>
				<p class="text-muted small">${__("This reminder keeps appearing until these loans are cleared.")}</p>`,
		});
		d.onhide = () => {
			dialog_open = false;
		};
	}

	function check() {
		if (!frappe.session || frappe.session.user === "Guest") return;
		frappe.call({
			method: "loan_management.loan_guard.get_inactive_employees_with_loans",
			type: "GET",
			freeze: false,
			silent: true,
			callback: (r) => show(r.message || []),
		});
	}

	$(document).on("app_ready", function () {
		setTimeout(check, 1500);
		setInterval(check, REPEAT_MS);

		frappe.router.on("change", () => {
			const route = frappe.get_route();
			const names = route.map((p) => frappe.router.slug(String(p)));
			if (LOAN_ROUTES.some((n) => names.includes(n))) {
				setTimeout(check, 800);
			}
		});
	});
})();
