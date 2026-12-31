frappe.query_reports["Loan Deductions Monthly"] = {
	filters: [
		{
			fieldname: "month",
			label: __("Month"),
			fieldtype: "Select",
			options: "1\n2\n3\n4\n5\n6\n7\n8\n9\n10\n11\n12",
			default: String(new Date().getMonth() + 1),
			reqd: 1,
		},
		{
			fieldname: "year",
			label: __("Year"),
			fieldtype: "Int",
			default: new Date().getFullYear(),
			reqd: 1,
		},
		{
			fieldname: "loan_source",
			label: __("Deduction Source"),
			fieldtype: "Select",
			options: "\nSalary\nBonus\nGratuity\nEncashment",
		},
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
		},
		{
			fieldname: "employee",
			label: __("Employee"),
			fieldtype: "Link",
			options: "Employee",
		},
	],

	onload: function (report) {
		// One-click Print button next to Actions (uses "Loan Deductions Monthly Format")
		if (report.__print_btn_added) return;
		report.__print_btn_added = true;

		report.page.add_button(
			__("Print"),
			() => {
				report.print_report({
					print_format: "Loan Deductions Monthly Format",
					orientation: "Landscape",
					with_letter_head: 0,
					include_filters: 0,
				});
			},
			{ icon: "printer" }
		);
	},

	formatter: function (value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && data.is_total) {
			value = `<b>${value}</b>`;
		}
		return value;
	},
};
