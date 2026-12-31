app_name = "loan_management"
app_title = "Loan Management"
app_publisher = "Faizan"
app_description = "Loan managment app "
app_email = "Faizanahmed1295@gmail.com"
app_license = "mit"

# Apps
# ------------------
# -----------------------------------------------------------------------------
# 1. Required apps - tells bench this app depends on HRMS being installed first
# required_apps = ["hrms"]

required_apps = ["hrms"]

after_install = "loan_management.install.after_install"
after_migrate = [
	"loan_management.employee_loan_tab.setup_employee_loan_tab",
	"loan_management.employee_bonus.setup_employee_bonus_fields",
	"loan_management.leave_encashment_sync.setup_encashment_fields",
]

doctype_js = {"Employee": "public/js/employee.js"}

app_include_js = "/assets/loan_management/js/loan_inactive_alert.js"

doc_events = {
	"HR Loan Application": {
		"validate": "loan_management.loan_guard.validate_employee_active",
	},
	"HR Loan": {
		"validate": "loan_management.loan_guard.validate_employee_active",
	},
	"Leave Encashment": {
		"on_update": "loan_management.leave_encashment_sync.sync_employee_encashment",
		"on_cancel": "loan_management.leave_encashment_sync.sync_employee_encashment",
		"on_trash": "loan_management.leave_encashment_sync.sync_employee_encashment",
	},
	"Employee": {
		"validate": [
			"loan_management.utils.set_encashment_remaining",
			"loan_management.employee_bonus.set_employee_bonus",
		],
	},
	"Salary Slip": {
		"validate": "loan_management.utils.add_loan_deductions",
		"on_submit": "loan_management.utils.mark_loan_repayments_paid",
		"on_cancel": "loan_management.utils.unmark_loan_repayments_paid",
	}
}
scheduler_events = {
    "daily": [
        "loan_management.hr_bonus_management.tasks.recalculate_bonus_daily",
        "loan_management.employee_bonus.update_all_employee_bonus",
    ]
}
# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "loan_management",
# 		"logo": "/assets/loan_management/logo.png",
# 		"title": "Loan Management",
# 		"route": "/loan_management",
# 		"has_permission": "loan_management.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/loan_management/css/loan_management.css"
# app_include_js = "/assets/loan_management/js/loan_management.js"

# include js, css files in header of web template
# web_include_css = "/assets/loan_management/css/loan_management.css"
# web_include_js = "/assets/loan_management/js/loan_management.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "loan_management/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "loan_management/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "loan_management.utils.jinja_methods",
# 	"filters": "loan_management.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "loan_management.install.before_install"
# after_install = "loan_management.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "loan_management.uninstall.before_uninstall"
# after_uninstall = "loan_management.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "loan_management.utils.before_app_install"
# after_app_install = "loan_management.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "loan_management.utils.before_app_uninstall"
# after_app_uninstall = "loan_management.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "loan_management.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"loan_management.tasks.all"
# 	],
# 	"daily": [
# 		"loan_management.tasks.daily"
# 	],
# 	"hourly": [
# 		"loan_management.tasks.hourly"
# 	],
# 	"weekly": [
# 		"loan_management.tasks.weekly"
# 	],
# 	"monthly": [
# 		"loan_management.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "loan_management.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "loan_management.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "loan_management.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["loan_management.utils.before_request"]
# after_request = ["loan_management.utils.after_request"]

# Job Events
# ----------
# before_job = ["loan_management.utils.before_job"]
# after_job = ["loan_management.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"loan_management.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

