// "Loans" tab on the Employee form — renders live HR Loan details into custom_loan_details_html

frappe.ui.form.on("Employee", {
	// Bonus (Permanent only) = one Basic Pay per bonus year (July – June), earned per completed month
	custom_basic_pay(frm) { lm_update_bonus(frm); },
	date_of_joining(frm) { lm_update_bonus(frm); },
	employment_type(frm) { lm_update_bonus(frm); },

	refresh(frm) {
		const field = frm.fields_dict.custom_loan_details_html;
		if (!field) return;
		if (frm.is_new()) {
			field.$wrapper.html("");
			return;
		}
		field.$wrapper.html(`<div class="text-muted small">${__("Loading loans...")}</div>`);
		frappe.call({
			method: "loan_management.employee_loan_tab.get_employee_loan_details",
			args: { employee: frm.doc.name },
			callback(r) {
				field.$wrapper.html(render_loan_tab(r.message || {}));
				field.$wrapper.find(".lm-toggle").on("click", function () {
					$(this).closest(".lm-loan").find(".lm-schedule").toggle();
				});
			},
		});
	},
});

function lm_update_bonus(frm) {
	if (!frm.fields_dict.custom_employee_bonus) return;
	frappe.call({
		method: "loan_management.employee_bonus.calculate_bonus",
		args: {
			basic_pay: frm.doc.custom_basic_pay || 0,
			date_of_joining: frm.doc.date_of_joining || "",
			employment_type: frm.doc.employment_type || "",
		},
		callback(r) {
			if (!r.message) return;
			if (frm.fields_dict.custom_bonus_months) frm.set_value("custom_bonus_months", r.message.months);
			frm.set_value("custom_employee_bonus", r.message.amount);
		},
	});
}

const STATUS_COLOR = {
	Sanctioned: "orange", Disbursed: "blue", Closed: "green",
	Paid: "green", Pending: "gray", Overdue: "red",
};

const SOURCE_COLOR = { Salary: "blue", Gratuity: "purple", Encashment: "cyan", Bonus: "yellow" };

function lm_source(source) {
	return `<span class="indicator-pill ${SOURCE_COLOR[source] || "gray"}">${__(source)}</span>`;
}

function render_split_table(rows, first_col, show_note) {
	const body = rows.map((r) => `<tr>
		<td>${lm_source(r.source)}${first_col ? ` <span class="text-muted small">${first_col(r)}</span>` : ""}</td>
		<td class="text-right">${lm_money(r.loan_amount ?? r.amount)}</td>
		<td class="text-right">${lm_money(r.paid)}</td>
		<td class="text-right">${lm_money(r.remaining)}</td>
		${show_note ? `<td class="text-muted small">${__(r.note || "")}</td>` : ""}
	</tr>`).join("");
	return `<table class="table table-bordered table-sm lm-split">
		<thead><tr>
			<th>${__("Source")}</th><th class="text-right">${__("Amount")}</th>
			<th class="text-right">${__("Paid / Deducted")}</th><th class="text-right">${__("Remaining")}</th>
			${show_note ? `<th>${__("Note")}</th>` : ""}
		</tr></thead>
		<tbody>${body}</tbody>
	</table>`;
}

function lm_money(v) {
	return format_currency(v || 0);
}

function lm_date(v) {
	return v ? frappe.datetime.str_to_user(v) : "-";
}

function lm_pill(status) {
	return `<span class="indicator-pill ${STATUS_COLOR[status] || "gray"}">${__(status)}</span>`;
}

function lm_stat(label, value, extra = "") {
	return `<div class="lm-stat">
		<div class="lm-stat-label">${label}</div>
		<div class="lm-stat-value">${value}</div>
		${extra ? `<div class="lm-stat-extra">${extra}</div>` : ""}
	</div>`;
}

function render_loan_tab(data) {
	const loans = data.loans || [];
	const t = data.totals || {};
	const style = `<style>
		.lm-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; margin-bottom: 16px; }
		.lm-stat { border: 1px solid var(--border-color); border-radius: var(--border-radius-md); padding: 10px 14px; background: var(--card-bg); }
		.lm-stat-label { font-size: var(--text-xs); color: var(--text-muted); }
		.lm-stat-value { font-size: var(--text-lg); font-weight: 600; color: var(--text-color); margin-top: 2px; }
		.lm-stat-extra { font-size: var(--text-xs); color: var(--text-muted); margin-top: 2px; }
		.lm-loan { border: 1px solid var(--border-color); border-radius: var(--border-radius-md); margin-bottom: 14px; overflow: hidden; }
		.lm-loan-head { display: flex; flex-wrap: wrap; gap: 8px 16px; align-items: center; padding: 10px 14px; background: var(--subtle-fg); }
		.lm-loan-head a { font-weight: 600; }
		.lm-loan-body { padding: 12px 14px; }
		.lm-loan-body .lm-stats { margin-bottom: 10px; }
		.lm-progress { height: 6px; border-radius: 3px; background: var(--border-color); overflow: hidden; margin-bottom: 10px; }
		.lm-progress > div { height: 100%; background: var(--green-500, #28a745); }
		.lm-schedule { overflow-x: auto; }
		.lm-schedule table { margin: 0; }
		.lm-schedule td, .lm-schedule th, .lm-split td, .lm-split th { white-space: nowrap; }
		.lm-split { margin-bottom: 10px; }
		.lm-section-title { font-weight: 600; margin: 4px 0 8px; color: var(--text-color); }
	</style>`;

	if (!loans.length) {
		return style + `<div class="text-muted">${__("No loans for this employee.")}</div>`;
	}

	const next = data.next_installment;
	let html = style + `<div class="lm-stats">
		${lm_stat(__("Total Loan Amount"), lm_money(t.loan_amount), __("{0} loan(s)", [loans.length]))}
		${lm_stat(__("Total Paid"), lm_money(t.paid))}
		${lm_stat(__("Total Remaining"), lm_money(t.remaining))}
		${lm_stat(__("Active Loans"), t.active_loans || 0)}
		${lm_stat(__("Next Installment"), next ? lm_money(next.amount) : "-", next ? `${lm_date(next.date)} · ${next.loan}` : "")}
	</div>
	<div class="lm-section-title">${__("By Source")}</div>
	<div style="overflow-x:auto; margin-bottom:16px">
		${render_split_table(data.by_source || [], (r) => __("{0} loan(s)", [r.loans]), false)}
	</div>`;

	loans.forEach((loan) => {
		const pct = loan.loan_amount ? Math.min(100, Math.round((loan.paid / loan.loan_amount) * 100)) : 0;
		const lump_sum = !loan.schedule.length;
		html += `<div class="lm-loan">
			<div class="lm-loan-head">
				<a href="/app/hr-loan/${encodeURIComponent(loan.name)}">${frappe.utils.escape_html(loan.name)}</a>
				${lm_pill(loan.status)}
				<span class="text-muted small">${frappe.utils.escape_html(loan.loan_type || "")} · ${__("Source")}: ${__(loan.loan_source || "-")}</span>
				<span class="text-muted small">${__("Disbursed")}: ${lm_date(loan.disbursement_date)}</span>
			</div>
			<div class="lm-loan-body">
				<div class="lm-stats">
					${lm_stat(__("Loan Amount"), lm_money(loan.loan_amount))}
					${lm_stat(__("Paid"), lm_money(loan.paid), `${pct}%`)}
					${lm_stat(__("Remaining"), lm_money(loan.remaining))}
					${lm_stat(__("Installment"), lump_sum ? __("Lump sum") : lm_money(loan.monthly_installment_amount))}
					${lm_stat(__("Installments"), lump_sum ? "-" : `${loan.installments_paid} / ${loan.installments_total}`,
						lump_sum ? "" : __("{0} left", [loan.installments_total - loan.installments_paid]))}
				</div>
				<div class="lm-progress"><div style="width:${pct}%"></div></div>
				${loan.split.length > 1
					? `<div style="overflow-x:auto">${render_split_table(loan.split, null, true)}</div>`
					: ""}
				${lump_sum
					? `<div class="text-muted small">${__("Settled in one lump sum from {0} — no monthly installments.", [__(loan.loan_source)])}</div>`
					: `<button class="btn btn-xs btn-default lm-toggle">${__("Show / Hide Installments")}</button>
					<div class="lm-schedule" style="display:none; margin-top:10px">${render_schedule(loan.schedule)}</div>`}
			</div>
		</div>`;
	});
	return html;
}

function render_schedule(rows) {
	const body = rows.map((r, i) => `<tr>
		<td>${i + 1}</td>
		<td>${lm_date(r.payment_date)}</td>
		<td class="text-right">${lm_money(r.total_payment)}</td>
		<td class="text-right">${lm_money(r.balance_loan_amount)}</td>
		<td>${lm_pill(r.state)}</td>
		<td>${lm_date(r.paid_on)}</td>
		<td>${r.salary_slip
			? `<a href="/app/salary-slip/${encodeURIComponent(r.salary_slip)}">${frappe.utils.escape_html(r.salary_slip)}</a>`
			: "-"}</td>
	</tr>`).join("");
	return `<table class="table table-bordered table-sm">
		<thead><tr>
			<th>#</th><th>${__("Due Date")}</th><th class="text-right">${__("Amount")}</th>
			<th class="text-right">${__("Balance After")}</th><th>${__("Status")}</th>
			<th>${__("Paid On")}</th><th>${__("Salary Slip")}</th>
		</tr></thead>
		<tbody>${body}</tbody>
	</table>`;
}
