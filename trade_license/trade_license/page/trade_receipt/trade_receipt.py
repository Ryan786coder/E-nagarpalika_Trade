import frappe
import json
from frappe.utils.pdf import get_pdf
from frappe import _
from trade_license.utils.common import trade_log_error, get_logo
from frappe.utils import money_in_words
from frappe.utils import getdate
from frappe.utils import format_date
from frappe.utils import get_fullname
from trade_license.utils.common import trade_log_error

@frappe.whitelist()
def get_receipt_details(filters):
	try:
		filters = json.loads(filters)
		page = filters.get("page", 1)
		page_size = filters.get("page_size", 10)
		limit_start = (page - 1) * page_size

		limit_page_length = filters.get("numbersofrows") or page_size
		
		filter_conditions = [["docstatus", "=", 0]]
		from_amount = filters.get("from_amount")
		to_amount = filters.get("to_amount")
		from_date = filters.get("select_license_range_from")
		to_date = filters.get("select_license_range_to")
		ulb_name = filters.get("ulb_city_code")

		if ulb_name:
			filter_conditions.append(["ulb", "=", ulb_name])

		if from_amount and to_amount:
			if float(from_amount) > float(to_amount):
				frappe.throw(_("From Amount cannot be greater than To Amount."))
			filter_conditions.append(["total_payable", ">=", float(from_amount)])
			filter_conditions.append(["total_payable", "<=", float(to_amount)])
		elif from_amount:
			filter_conditions.append(["total_payable", ">=", float(from_amount)])
		elif to_amount:
			filter_conditions.append(["total_payable", "<=", float(to_amount)])

		if from_date and to_date:
			if from_date > to_date:
				frappe.throw(_("From Date cannot be greater than To Date."))
			filter_conditions.append(["creation", ">=", from_date])
			filter_conditions.append(["creation", "<=", to_date])
		elif from_date:
			filter_conditions.append(["creation", ">=", from_date])
		elif to_date:
			filter_conditions.append(["creation", "<=", to_date])

		total_results = frappe.db.count('Trade Cash Desk', filters=filter_conditions)

		receipt_list = frappe.get_list(
			"Trade Cash Desk",
			filters=filter_conditions,
			fields=[
				'name', 'ulb','consumer_address', 'email_id', 'service_charge', 'consumer_number', 'consumer_name',
				'firm_name', 'creation', 'application_no', 'mobile_number', 'firm_address', 'grand_total', 'owner',
				'total_payable', 'item_fees', 'penalty', 'form_fees', 'payment_mode'
			],
			limit_start=limit_start,
			limit_page_length=limit_page_length,
			order_by="creation desc"
		)

		if not receipt_list:
			return {"results": [], "total_results": 0}

		results = []

		for receipt in receipt_list:
			receipt['owner'] = get_fullname(receipt['owner'])

			tl_master_data = frappe.db.get_value(
				"Trade License Master",
				receipt.consumer_number,
				["ulb", "old_registration_no", "creation","application_date"],
				as_dict=True
			)
   
			
			if not tl_master_data:
				continue
			

			ulb_code = tl_master_data.ulb
			ulb_name = frappe.db.get_value("ULB", {"name": ulb_code}, "ulb_name") or ulb_code
			registration_date = format_date(tl_master_data.application_date, "dd-mm-yyyy")
			receipt_no = format_date(receipt.creation, "dd-mm-yyyy")
			amount_in_words = money_in_words(receipt.total_payable)

			receipt.update({
				'old_registration_no': tl_master_data.old_registration_no,
				'amount_in_words': amount_in_words,
				'ulb_name': ulb_code+" - "+ulb_name,
				'registration_date': registration_date,
				'creation': receipt_no,
			})

			results.append(receipt)
		return {
			"results": results,
			"total_results": total_results 
		}

	except Exception as e:
		trade_log_error("Trade License Fetch Error", frappe.get_traceback())

@frappe.whitelist()
def duplicate_receipt_pdf(**kwargs):
	"""Generate and download a PDF for the selected trade license based on registration number."""
	try:
		language = kwargs.get("language")
		frappe.local.lang = language.lower() if language and language.lower() in ["en", "hi"] else "en"
		
		katta_receipt_date = format_date(kwargs.get("katta_receipt_date"),"dd-mm-yyyy")
		data = frappe.parse_json(kwargs.get("data"))
		fees_table = frappe.get_doc( 'Trade Cash Desk',{"name": data.name}) 
		consumer_number = data.consumer_number
		item_table = frappe.get_doc( 'Trade License Master',{"name": data.consumer_number})
		is_new_receipt = frappe.get_value("Trade Collection",{"registration_no": data.consumer_number},"is_first_collection")
		if is_new_receipt == 1:
			data["is_new_collection"] = "New Application Receipt"
		else:
			data["is_new_collection"] = "Renewal Receipt"
		cashdesk_date = data.creation
		cashdesk_date_list = data.creation.split(' ')
		data["cheque_issue_date"] = frappe.utils.getdate(data.get("cheque_issue_date")).strftime("%d-%m-%Y") if data.get("cheque_issue_date") else None
		if len(cashdesk_date_list)>1:
			cashdesk_date = format_date(cashdesk_date_list[0], "dd-mm-yyyy")
		registration_date = format_date(item_table.application_date , "dd-mm-yyyy")
		ulb_code =item_table.ulb
		ulb_name = frappe.db.get_value("ULB", {"name": ulb_code}, "ulb_name") or ulb_code
		amount_in_words = money_in_words(data.total_payable)
		data['name'] = frappe.db.get_value("Trade Collection",{"cashdesk_id":data.name},"name")
		data['owner'] = get_fullname(data['owner'])
		data['ulb_name'] = ulb_code+" - "+ulb_name  
		data['ulb_code'] = ulb_code      
		if katta_receipt_date:
			data['creation'] = katta_receipt_date
		else:
			data['creation'] = cashdesk_date
		data['amount_in_words'] = amount_in_words
		data['registration_date'] = str(registration_date)
		frappe.local.lang = language.lower() if language and language.lower() in ["en", "hi"] else "en"
		templatefile = "trade_cate_receipt.html"
		if not data:
			frappe.throw(_("No data received from frontend."))
		if not consumer_number:
			frappe.throw(_("No registration number provided to generate the PDF."))
		generate_receipt(data,item_table,fees_table,kwargs.get("type"))
	

	except Exception as e:
		trade_log_error("Receipt PDF Generation Error", frappe.get_traceback())
		frappe.throw(_("An error occurred while generating the PDF. Please try again."))
  
  
@frappe.whitelist()
def duplicate_receipt_pdf_no_cashdesk(**kwargs):
	"""Generate and download a PDF for the selected trade license based on registration number."""
	try:
		language = kwargs.get("language")
		frappe.local.lang = language.lower() if language and language.lower() in ["en", "hi"] else "en"
		
		katta_receipt_date = format_date(kwargs.get("katta_receipt_date"),"dd-mm-yyyy")
		data = frappe.parse_json(kwargs.get("data"))
		consumer_number = data.consumer_number
		item_table = frappe.get_doc( 'Trade License Master',{"name": data.consumer_number})
		is_new_receipt = frappe.get_value("Trade Collection",{"registration_no": data.consumer_number},"is_first_collection")
		if is_new_receipt == 1:
			data["is_new_collection"] = "New Application Receipt"
		else:
			data["is_new_collection"] = "Renewal Receipt"
		cashdesk_date = data.creation
		cashdesk_date_list = data.creation.split(' ')
		if len(cashdesk_date_list)>1:
			cashdesk_date = format_date(cashdesk_date_list[0], "dd-mm-yyyy")
		registration_date = format_date(item_table.application_date , "dd-mm-yyyy")
		ulb_code =item_table.ulb
		ulb_name = frappe.db.get_value("ULB", {"name": ulb_code}, "ulb_name") or ulb_code
		amount_in_words = money_in_words(data.total_payable)
		#data['name'] = frappe.db.get_value("Trade Collection",{"cashdesk_id":data.name},"name")
		data['owner'] = get_fullname(data['owner'])
		data['ulb_name'] = ulb_code+" - "+ulb_name  
		data['ulb_code'] = ulb_code   
		data['payment_mode'] = data.payment_mode
		data['item_fees'] = data.item_fees
		data['service_charge'] = data.service_charge
		data['penalty'] = data.penalty
		data['infrastructure_fees'] = data.infrastructure_fees
		data['form_fees'] = data.form_fees
		if katta_receipt_date:
			data['creation'] = katta_receipt_date
		else:
			data['creation'] = cashdesk_date
		data['amount_in_words'] = amount_in_words
		data['registration_date'] = str(registration_date)
		frappe.local.lang = language.lower() if language and language.lower() in ["en", "hi"] else "en"
		templatefile = "trade_cate_receipt.html"
		if not data:
			frappe.throw(_("No data received from frontend."))
		if not consumer_number:
			frappe.throw(_("No registration number provided to generate the PDF."))
		item_table = frappe.get_doc( 'Trade License Master',{"name": data.consumer_number})
		generate_receipt_no_cashdesk(data,item_table,kwargs.get("type"))
	

	except Exception as e:
		trade_log_error("Receipt PDF Generation Error", frappe.get_traceback())
		frappe.throw(_("An error occurred while generating the PDF. Please try again."))
  
  
def generate_receipt_no_cashdesk(data,item_table,type):
	try:	
		logo_url = get_logo(data.ulb_code)
		template_file = "receipt_template.html"
		valid_ulb = frappe.db.exists("Trade ULB Rate Template",data.ulb_code)
		template_data = {"doc": data , "table_data":item_table.license_item_details, "logo_photo":logo_url, "valid_ulb": valid_ulb, "rate_table":item_table}
		if type == "Duplicate":
			html = frappe.render_template(
				f"trade_license/trade_license/page/trade_duplicate_receipt/trade_duplicate_receipt_no_cashdesk.html",
				{"template_data": template_data},
			)
		else:
			html = frappe.render_template(
				f"trade_license/trade_license/page/trade_receipt/{template_file}",
				{"template_data": template_data},
			)
		pdf = get_pdf(html)
		if not pdf:
			frappe.throw(_("PDF could not be generated. Please check your data or template."))
		filename = f"trade_license_receipt_{data.consumer_number}_{frappe.local.lang}.pdf"
		frappe.local.response.update({
			"filename": filename,
			"filecontent": pdf,
			"type": "download",
			"content_type": "application/pdf",
		})
	
	except Exception as e:
		trade_log_error("Receipt Generation Error", frappe.get_traceback())


def generate_receipt(data,item_table,fees_table,type):
	try:		
		logo_url = get_logo(data.ulb_code)
		template_file = "receipt_template.html"
		valid_ulb = frappe.db.exists("Trade ULB Rate Template",data.ulb_code)
		template_data = {"doc": data , "table_data":item_table.license_item_details,"arrer_details":data.arrear_details,"fees_table" : fees_table.cashdesk_demands , "logo_photo":logo_url, "valid_ulb": valid_ulb, "rate_table":item_table}
		if type == "Duplicate":
			html = frappe.render_template(
				f"trade_license/trade_license/page/trade_duplicate_receipt/trade_duplicate_receipt.html",
				{"template_data": template_data},
			)
		else:
			html = frappe.render_template(
				f"trade_license/trade_license/page/trade_receipt/{template_file}",
				{"template_data": template_data},
			)
		pdf = get_pdf(html)
		if not pdf:
			frappe.throw(_("PDF could not be generated. Please check your data or template."))
		filename = f"trade_license_receipt_{data.consumer_number}_{frappe.local.lang}.pdf"
		frappe.local.response.update({
			"filename": filename,
			"filecontent": pdf,
			"type": "download",
			"content_type": "application/pdf",
		})
	
	except Exception as e:
		trade_log_error("Receipt Generation Error", frappe.get_traceback())
