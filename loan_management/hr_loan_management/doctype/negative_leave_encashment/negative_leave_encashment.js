frappe.ui.form.on("Negative Leave Encashment", {
	refresh(frm) {
		const colors = { Open: "orange", Cleared: "green", Cancelled: "red" };
		frm.page.set_indicator(__(frm.doc.status), colors[frm.doc.status] || "grey");

		// Rows already added to the employee's encashment are a log: lock them
		(frm.doc.returns || []).forEach((row) => {
			if (row.applied) {
				const grid_row = frm.fields_dict.returns.grid.grid_rows_by_docname[row.name];
				if (grid_row) {
					["return_date", "amount", "remarks"].forEach((f) => grid_row.toggle_editable(f, false));
				}
			}
		});

		if (!frm.is_new()) {
			frm.add_custom_button(__("Employee"), () => frappe.set_route("Form", "Employee", frm.doc.employee), __("View"));
			if (frm.doc.loan) {
				frm.add_custom_button(__("Loan"), () => frappe.set_route("Form", "HR Loan", frm.doc.loan), __("View"));
			}
		}
	},
});
