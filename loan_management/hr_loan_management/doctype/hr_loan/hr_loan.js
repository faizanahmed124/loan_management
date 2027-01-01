// Copyright (c) 2026, Your Company and contributors

frappe.ui.form.on("HR Loan", {
	refresh(frm) {
		frm.trigger("set_indicator");
		frm.trigger("add_buttons");
		frm.trigger("render_source_split");
		frm.trigger("lock_adjusted_rows");
	},

	// Installments raised from Leave Encashment are locked: only Administrator may edit them
	lock_adjusted_rows(frm) {
		if (frappe.session.user === "Administrator" || !frm.fields_dict.repayment_schedule) return;
		const grid = frm.fields_dict.repayment_schedule.grid;
		(frm.doc.repayment_schedule || []).forEach((row) => {
			const grid_row = row.locked && grid.grid_rows_by_docname[row.name];
			if (grid_row) {
				["payment_date", "principal_amount", "interest_amount", "total_payment"].forEach((f) => grid_row.toggle_editable(f, false));
			}
		});
	},

	// Table under Accounting: how much of this loan is recovered from which source
	// (Gratuity loans can also take one installment each from Leave Encashment and Bonus)
	render_source_split(frm) {
		frm.toggle_display("section_source_split", false);
		if (frm.is_new()) return;

		frappe.call({
			method: "loan_management.loan_source_split.get_source_split",
			args: { loan: frm.doc.name },
			callback: (r) => {
				const d = r.message || {};
				if (!d.extra_deduction) return;

				const money = (v) => format_currency(v || 0);
				const label = { Gratuity: __("Gratuity"), Encashment: __("Leave Encashment"), Bonus: __("Bonus") };
				const rows = (d.split || [])
					.map(
						(s) => `<tr>
							<td><b>${frappe.utils.escape_html(label[s.source] || s.source)}</b></td>
							<td class="text-right">${money(s.amount)}</td>
							<td class="text-right">${money(s.paid)}</td>
							<td class="text-right">${money(s.remaining)}</td>
							<td>${frappe.utils.escape_html(s.note || "")}</td>
						</tr>`
					)
					.join("");

				frm.fields_dict.source_split_html.$wrapper.html(`
					<p>${__(
						"One installment ({0}) is also deducted from Leave Encashment and one installment from Bonus.",
						[`<b>${money(d.installment)}</b>`]
					)}</p>
					<table class="table table-bordered table-sm">
						<thead><tr>
							<th>${__("Deducted From")}</th>
							<th class="text-right">${__("Amount")}</th>
							<th class="text-right">${__("Paid")}</th>
							<th class="text-right">${__("Remaining")}</th>
							<th>${__("Note")}</th>
						</tr></thead>
						<tbody>${rows}</tbody>
					</table>`);
				frm.toggle_display("section_source_split", true);
			},
		});
	},

	// Employee gives the outstanding balance back in cash: loan closes, repayment source is reverted
	return_loan(frm) {
		const balance = flt(frm.doc.balance_amount);
		const effect = {
			Salary: __("The remaining installments are marked paid, so nothing more is deducted from salary."),
			Gratuity: __("The returned amount is freed from Consumed Gratuity and nothing more is deducted from salary."),
			Encashment: __("The returned amount is added back to the employee's Leave Encashment Remaining."),
			Bonus: __("The pending Bonus deduction is dropped."),
		}[frm.doc.loan_source] || "";

		const d = new frappe.ui.Dialog({
			title: __("Return Loan"),
			fields: [
				{
					fieldname: "info",
					fieldtype: "HTML",
					options: `<p>${__("Loan {0} ({1}) will be Closed.", [frm.doc.name, frm.doc.loan_source])}<br>${effect}</p>`,
				},
				{ fieldname: "return_date", fieldtype: "Date", label: __("Return Date"), default: frappe.datetime.get_today(), reqd: 1 },
				{ fieldname: "amount", fieldtype: "Currency", label: __("Amount Returned"), default: balance, read_only: 1 },
				{
					fieldname: "received_account",
					fieldtype: "Link",
					options: "Account",
					label: __("Received In (Cash / Bank Account)"),
					default: frm.doc.payment_account,
					get_query: () => ({ filters: { company: frm.doc.company, is_group: 0 } }),
				},
				{ fieldname: "remarks", fieldtype: "Small Text", label: __("Remarks") },
			],
			primary_action_label: __("Return Loan"),
			primary_action(v) {
				frappe.call({
					method: "loan_management.hr_loan_management.doctype.hr_loan.hr_loan.return_loan",
					args: {
						loan: frm.doc.name,
						return_date: v.return_date,
						received_account: v.received_account,
						remarks: v.remarks,
					},
					freeze: true,
					freeze_message: __("Returning loan..."),
					callback: () => {
						d.hide();
						frm.reload_doc();
					},
				});
			},
		});
		d.show();
	},

	set_indicator(frm) {
		const colors = { Sanctioned:"orange", Disbursed:"blue", Closed:"green", Cancelled:"red" };
		frm.page.set_indicator(frm.doc.status, colors[frm.doc.status] || "grey");
	},

	add_buttons(frm) {
		if (frm.is_new()) return;
		const can = frappe.user.has_role("HR Manager") || frappe.user.has_role("System Manager");

		if (frm.doc.status === "Sanctioned" && can) {
			frm.add_custom_button(__("Disburse Loan"), () => {
				frappe.prompt([{ fieldname:"disbursement_date", label:__("Disbursement Date"), fieldtype:"Date", default:frappe.datetime.get_today(), reqd:1 }],
				(v) => {
					frappe.call({
						method: "loan_management.hr_loan_management.doctype.hr_loan.hr_loan.disburse",
						args: { loan: frm.doc.name, disbursement_date: v.disbursement_date },
						freeze: true, freeze_message: __("Disbursing & creating GL entry..."),
						callback: () => frm.reload_doc(),
					});
				}, __("Disburse Loan"), __("Disburse"));
			}).addClass("btn-primary");

			frm.add_custom_button(__("Cancel Loan"), () => {
				frappe.confirm(__("Cancel this loan?"), () => {
					frappe.call({ method:"loan_management.hr_loan_management.doctype.hr_loan.hr_loan.cancel_loan", args:{loan:frm.doc.name}, freeze:true, callback:()=>frm.reload_doc() });
				});
			});
		}

		if (frm.doc.status === "Disbursed") {
			frm.dashboard.add_indicator(__("Balance: {0}",[format_currency(frm.doc.balance_amount)]), frm.doc.balance_amount > 0 ? "orange" : "green");

			if (can && flt(frm.doc.balance_amount) > 0) {
				frm.add_custom_button(__("Return Loan"), () => frm.trigger("return_loan")).addClass("btn-primary");
			}

			if (can) {
				frm.add_custom_button(__("Cancel Loan"), () => {
					frappe.confirm(__("Cancel this disbursed loan? GL entry will also be cancelled."), () => {
						frappe.call({ method:"loan_management.hr_loan_management.doctype.hr_loan.hr_loan.cancel_loan", args:{loan:frm.doc.name}, freeze:true, callback:()=>frm.reload_doc() });
					});
				});
			}
		}

		if (["Disbursed","Closed","Cancelled"].includes(frm.doc.status)) {
			if (frm.doc.disbursement_journal_entry) {
				frm.add_custom_button(__("Disbursement JE"), () => frappe.set_route("Form","Journal Entry",frm.doc.disbursement_journal_entry), __("View Ledger"));
			}
			frm.add_custom_button(__("GL Entries"), () => {
				frappe.set_route("query-report","General Ledger",{ company:frm.doc.company, from_date:frm.doc.disbursement_date||frappe.datetime.get_today(), to_date:frappe.datetime.get_today(), account:frm.doc.loan_account, party_type:"Employee", party:[frm.doc.employee] });
			}, __("View Ledger"));
			frm.add_custom_button(__("All Journal Entries"), () => {
				frappe.set_route("List","Journal Entry",{"accounts.reference_type":"HR Loan","accounts.reference_name":frm.doc.name});
			}, __("View Ledger"));
		}
	},
});

// ── Child table: auto-recalculate when amount or date changes ────────────────

let _recalc_timer = null;

frappe.ui.form.on("HR Loan Repayment Schedule", {
	total_payment(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (row.is_paid || row.locked) return;

		// Debounce 800ms so user can finish typing
		clearTimeout(_recalc_timer);
		_recalc_timer = setTimeout(() => {
			const new_amount = flt(row.total_payment);
			if (new_amount < 0) return;

			frappe.show_alert({ message: __("Recalculating schedule..."), indicator: "blue" });

			frappe.call({
				method: "loan_management.hr_loan_management.doctype.hr_loan.hr_loan.recalculate_schedule_from_row",
				args: {
					loan:       frm.doc.name,
					row_name:   cdn,
					new_amount: new_amount,
				},
				freeze: false,
				callback: (r) => {
					if (r.message) {
						frm.reload_doc();
						frappe.show_alert({ message: __("Schedule updated automatically"), indicator: "green" });
					}
				},
				error: (r) => {
					frappe.show_alert({ message: __("Recalculation failed — save manually and retry"), indicator: "red" });
				}
			});
		}, 800);
	},

	payment_date(frm, cdt, cdn) {
		push_dates_from_row(frm, cdn);
	},
});

function push_dates_from_row(frm, changed_cdn) {
	const rows = frm.doc.repayment_schedule || [];
	const idx  = rows.findIndex(r => r.name === changed_cdn);
	if (idx === -1) return;
	let prev_date = rows[idx].payment_date;
	for (let i = idx + 1; i < rows.length; i++) {
		if (rows[i].is_paid || !prev_date) continue;
		const next_date = frappe.datetime.add_months(prev_date, 1);
		frappe.model.set_value(rows[i].doctype, rows[i].name, "payment_date", next_date);
		prev_date = next_date;
	}
	frm.refresh_field("repayment_schedule");
}

function flt(val) { return parseFloat(val) || 0; }