app_name = "trade_license"
app_title = "Trade License"
app_publisher = "Sadikur Rahman"
app_description = "Trade Module for MP Government"
app_email = "sadikur.rahman@sritindia.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "trade_license",
# 		"logo": "/assets/trade_license/logo.png",
# 		"title": "Trade License",
# 		"route": "/trade_license",
# 		"has_permission": "trade_license.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/trade_license/css/trade_license.css"
# app_include_js = "/assets/trade_license/js/trade_license.js"
app_include_js = ["trade_license.bundle.js"]
# include js, css files in header of web template
# web_include_css = "/assets/trade_license/css/trade_license.css"
# web_include_js = "/assets/trade_license/js/trade_license.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "trade_license/public/scss/website"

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
boot_session = "trade_license.public.py.user_data.update_boot"
# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "trade_license/public/icons.svg"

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
# 	"methods": "trade_license.utils.jinja_methods",
# 	"filters": "trade_license.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "trade_license.install.before_install"
# after_install = "trade_license.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "trade_license.uninstall.before_uninstall"
# after_uninstall = "trade_license.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "trade_license.utils.before_app_install"
# after_app_install = "trade_license.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "trade_license.utils.before_app_uninstall"
# after_app_uninstall = "trade_license.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "trade_license.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

permission_query_conditions = {
	"Trade License Application": "trade_license.controllers.permission_queries.get_permission_query_conditions",
}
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
# 		"trade_license.tasks.all"
# 	],
# 	"daily": [
# 		"trade_license.tasks.daily"
# 	],
	# "hourly": [
	# 	"trade_license.scheduled_jobs.renewal_process.fetch_trade_ids_without_certificate"
	# ],
# 	"weekly": [
# 		"trade_license.tasks.weekly"
# 	],
# 	"monthly": [
# 		"trade_license.tasks.monthly"
# 	],
    #  "cron":{
    #     "* * * * *" : [
    #         "trade_license.scheduled_jobs.renewal_process.fetch_trade_ids_without_certificate"
    #     ]
    # }
# }

# Testing
# -------

# before_tests = "trade_license.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "trade_license.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "trade_license.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["trade_license.utils.before_request"]
# after_request = ["trade_license.utils.after_request"]

# Job Events
# ----------
# before_job = ["trade_license.utils.before_job"]
# after_job = ["trade_license.utils.after_job"]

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
# 	"trade_license.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }
fixtures = [
    { "dt": "Role", "filters": {"name": ["in",["Trade Clerk","Trade HOD","Trade Inspector","Trade ARO","Trade User","Trade Admin"]]}},
    { "dt": "Workflow", "filters": { "name": [ "in", [ "Trade Registration" ],]}, },
    { "dt": "Workflow State","filters": {"name": ["in",["Approved by Clerk", "Pending", "Inspection Done", "Approved by Inspector", "Approved by ARO", "Rejected by Clerk", "Approved by HOD", "Rejected by HOD", "Resubmitted","On Hold"],]} },
    { "dt": "Workflow Action Master", "filters": {"name": ["in",["Approve","Inspection Done","Reject","Resubmit"]]} },
    # { "dt": "Uploadable Documents", "filters": {"name": ["in",["Aadhar Card","ID Proof","Proprietor / Owner Photograph","Rent Agreement","Self Certificate / Affidavit","Property Tax Receipt","Pan Card","Others"]]} },
    # { "dt": "Attachment Configuration", "filters": {"name": ["in",["Trade License"]]} },
]

