import frappe
from frappe.utils.pdf import get_pdf
from frappe import _
from frappe.utils import getdate, today,nowdate 
import qrcode
import base64
from io import BytesIO
from erpnext.accounts.utils import get_fiscal_year
import re
import json
from frappe.utils.file_manager import save_file
from enp_integration.sms import send_sms


def trade_log_error(method=None, error=None, ulb = None,trade_id=None, error_title= "Method",request_data=None):
	"""Log error to Trade Error Log"""
	trade_log_error = frappe.get_doc(
        doctype="Trade Error Log",
        error=error,
        method=method,
        ulb=ulb,
        trade_license=trade_id,
        error_title=error_title,
        request_data=request_data
	)

	trade_log_error.flags.ignore_permissions = True
	trade_log_error.insert()
	frappe.db.commit()

def fetch_address(application_data,ward,zone):
	if application_data:
		# for application_data in application:
		ward = frappe.db.get_value('Ward',application_data['ward'],'ward_name')
		zone = frappe.db.get_value('Zone',application_data['zone'],'zone_name')
		address_parts = [
			application_data.get('houseplotbuilding_no') if application_data.get('houseplotbuilding_no') else None ,
			application_data.get('street') if application_data.get('street') else None, 
			ward if ward else None,
			zone if zone else None,
			application_data.get('city') if application_data.get('city') else None,
			application_data.get('pin_code') if application_data.get('pin_code') else None
		]
		firm_address = ", ".join(filter(None, address_parts))
		return firm_address
	
def get_form_fees(ulb):
    """Fetches form fees based on ULB and valid date range."""
    filters = [
        ["ulb", "=", ulb],
        ["valid_from", "<=", today()],
        ["valid_to", ">=", today()]
    ]
    form_fees = frappe.get_all(
        "Trade Form Fee Config",
        filters=filters,
        fields=["form_fee"]
    )
    return form_fees[0].get("form_fee", 0.0) if form_fees else 0.0

def get_rate_details(item_code,description, trade_type, ulb):
    """Fetch rate details based on item code, trade type, and ULB."""
    try:
        filters = [
            ["ulb", "=", ulb],
            ["trade_type", "=", trade_type],
            ["item_code", "=", item_code],
            ["item_name", "=", description]
        ]
        apply_separate_charges = frappe.db.get_value(
            "Trade Item Price", {"ulb":ulb,"trade_type":trade_type,"item_code":item_code,"item_name":description}, "apply_separate_charges_for_first_and_renewal"
        )
        rate_details = ["service_charge"]
        if apply_separate_charges:
            rate_details.append("renewal_rate as rate")
        else:
            rate_details.append("rate")
        trade_item_details = frappe.get_all(
            "Trade Item Price",
            filters = filters,
            fields =rate_details
        )
        if not trade_item_details:
            trade_log_error("trade_item_details data not found", frappe.get_traceback(),ulb=ulb,request_data=str(filters))
            return False
        return trade_item_details[0]
    except Exception as e:
        trade_log_error("get_rate_details in demand generation tools", frappe.get_traceback(),ulb=ulb)


def item_calculation_detail(trade_items, trade_type, ulb):
    """Calculates item-based fees, service charges, and total amounts.
    Function used to calculate item_fees, service_Charges for trade items
     """
    try:
        service_charge_total = 0
        item_fees_total = 0
        form_fees = get_form_fees(ulb)

        updated_trade_items = []

        for item in trade_items:
            item_dict = item if isinstance(item, dict) else item.__dict__
            rate_details = get_rate_details(item_dict.get("item_code"), item_dict.get("description"), trade_type, ulb)
            if not rate_details:
                return False

            item_dict["quantity"] = item_dict.get("quantity", 1)
            item_dict["rate"] = rate_details.get("rate", 0)
            item_dict["service_charge"] = rate_details.get("service_charge", 0)

            item_dict["service_amount"] = item_dict["quantity"] * item_dict["service_charge"]
            item_dict["total_amount"] = item_dict["quantity"] * item_dict["rate"]

            service_charge_total += item_dict["service_amount"]
            item_fees_total += item_dict["total_amount"]

            updated_trade_items.append(item_dict)

        total_amount = item_fees_total + service_charge_total + form_fees

        return {
            "trade_items": updated_trade_items,
            "summary": {
                "service_charge": service_charge_total,
                "item_fees": item_fees_total,
                "form_fees": form_fees,
                "total_amount": total_amount
            }
        }

    except Exception as e:
        trade_log_error("item_calculation_detail in demand generation tools", frappe.get_traceback())
        return {"error": str(e)}

def generate_qr_code(reg_no, base_url):
    citizen_url = f"{base_url}/tradeqr?tradelicense={reg_no}" 
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(citizen_url)
    qr.make(fit=True)
    img = qr.make_image(fill='black', back_color='white')
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    img_str = base64.b64encode(buffer.getvalue()).decode("utf-8")
    return f"data:image/png;base64,{img_str}"

@frappe.whitelist()
def fetch_ulb_details():
    ulb_map = {}
    ulb_details = frappe.get_all(
        "ULB",
        fields = ["name", "ulb_name", "ulb_type", "division", "district", "concatenation_name"]
    )
    for detail in ulb_details:
        if not detail.name in ulb_map:
            ulb_map[detail.name] = detail
    
    return ulb_map

@frappe.whitelist()
def get_ulb_type(ulb):
    ulb_map = fetch_ulb_details()
    ulb_type = ulb_map[ulb]["ulb_type"]
    return ulb_type

def get_subtitle(ulb):
    ulb_type = get_ulb_type(ulb)
    subtitle_map = {
        "Nigam":"Issued under Section 366 and 427 of the Municipal Corporation Act, 1956",
        "Palika":"Issued under Section 260 of the Municipal Corporation Act, 1961",
        "Parishad" : "Issued under Section 260 of the Municipal Corporation Act, 1961"
    }
    return subtitle_map.get(ulb_type, "Issued under Section 366 and 427 of the Municipal Corporation Act, 1956") 


def generate_certificate_pdf(TL_master_data=None, receipt_no=None, language="en"):
    try:
        try:
            frappe.local.lang = language.lower() if language.lower() in ["en", "hi"] else "en"

            if not TL_master_data:
                frappe.throw(_("No trade license master data found for the provided registration number."))

            Dispatch_Number = ''
        
            certificate = frappe.get_all(
                "Trade Certificate",
                {"parent": TL_master_data.name, "certificate_status": "Active", "receipt_no": receipt_no},
                ["dispatch_no", "certificate_year", "issue_date", "end_date", "name", "is_nonveg"]
            )

            if not certificate:
                frappe.throw(_(f"Expired license number for {TL_master_data.name}"))

            Dispatch_Number = certificate[0].dispatch_no

            fiscal_year_value = frappe.db.get_value(
                "Fiscal Year",
                {"name": certificate[0].certificate_year},
                ["year_start_date", "year_end_date"],
                as_dict=True
            )

            if not fiscal_year_value:
                frappe.throw(_("No trade license data found."))
        except Exception as e:
            trade_log_error("Error fetching certificate or fiscal year data for certificate generation", frappe.get_traceback(),trade_id=TL_master_data.name)
            frappe.throw(_("An error occurred while fetching data for the certificate. Please check the data integrity."))

        # Prepare main data
        try:
            ulb_name = TL_master_data.ulb_name
            year_start_date = frappe.utils.formatdate(fiscal_year_value.year_start_date)
            year_end_date = frappe.utils.formatdate(fiscal_year_value.year_end_date)
            address = get_address_from_registration_no(TL_master_data.name)
            citizen_url = get_citizen_url()
            logo_url = get_logo(TL_master_data.ulb)
            qr_code_image = generate_qr_code(TL_master_data.name, citizen_url)
            total_amount_sum = sum(item.total_amount for item in TL_master_data.license_item_details)
            owner_image_path = TL_master_data.owner_profile_picture
            base_url = frappe.utils.get_url()
            owner_photo = f"{base_url}{owner_image_path}" if owner_image_path else ""
            logo_photo = f"{base_url}{logo_url}" if logo_url else ""
            borderimage = f"{base_url}/assets/trade_license/ss.svg"
            joint_partner = TL_master_data.joint_partner.capitalize() if TL_master_data.joint_partner else ""

            trade_type = frappe.db.get_value("Trade Type", {"trade_type_id": TL_master_data.trade_type}, "type") or TL_master_data.trade_type
            firm_type = frappe.db.get_value("Type of firms", {"firm_type_id": TL_master_data.firm_type}, "type_of_firm") or TL_master_data.firm_type

            main_data = {
                "ulb_name": ulb_name,
                "fiscal_year": certificate[0].certificate_year,
                "license_number": Dispatch_Number,
                "license_fee": total_amount_sum,
                "registration_number": TL_master_data.name,
                "date": TL_master_data.application_date.strftime('%d-%m-%Y') if TL_master_data.application_date else "",
                "ward": TL_master_data.ward_name or "",
                "zone": TL_master_data.zone_name or "",
                "applicant_name": TL_master_data.owner_name.title(),
                "father_name": TL_master_data.father_name.title() if TL_master_data.father_name else "",
                "joint_partner": joint_partner,
                "address": address,
                "mobile_number": TL_master_data.mobile,
                "firm_name": TL_master_data.firm_name.title() if TL_master_data.firm_name else "",
                "license_validity_from": year_start_date,
                "license_validity_to": year_end_date,
                "qr_code": qr_code_image,
                "owner_photo": owner_photo,
                "relation": TL_master_data.owner_relationship,
                "trade_type": trade_type,
                "firm_type": firm_type,
                "partner_details": TL_master_data.partner_details,
                "logo_photo": logo_photo,
                "borderimage": borderimage,
                "sub_title": get_subtitle(TL_master_data.ulb)
            }
        except Exception as e:
            trade_log_error("Error preparing main data for certificate generation", frappe.get_traceback(),trade_id=TL_master_data.name)
            frappe.throw(_("An error occurred while preparing data for the certificate. Please check the data integrity."))
        # Initialize template_data to avoid UnboundLocalError
        template_data = None

        valid_ulb = frappe.db.exists("Trade ULB Rate Template", TL_master_data.ulb)

        if not valid_ulb:
            try:
                license_items = []
                total_amount_sum = 0
                for i in TL_master_data.license_item_details:
                    service_charge = frappe.db.get_value(
                        "Trade Item Price",
                        {"item_code": i.item_code, "ulb": TL_master_data.ulb, "trade_type": TL_master_data.trade_type},
                        "service_charge"
                    ) or 0
                    separate_charge = frappe.db.get_value(
                        "Trade Item Price",
                        {"item_code": i.item_code, "ulb": TL_master_data.ulb, "apply_separate_charges_for_first_and_renewal": 1},
                        "apply_separate_charges_for_first_and_renewal"
                    )

                    rate = i.rate
                    total_amount = (i.rate or 0) * (i.quantity or 0)

                    if separate_charge:
                        is_first_collection = frappe.db.get_value(
                            "Trade Collection",
                            {"registration_no": TL_master_data.name, "name": receipt_no, "deleted": 0},
                            "is_first_collection"
                        )
                        rate_dict = frappe.db.get_value(
                            "Trade Item Price",
                            {"item_code": i.item_code, "trade_type": TL_master_data.trade_type, "ulb": TL_master_data.ulb},
                            ["rate", "renewal_rate"],
                            as_dict=1
                        )
                        rate = rate_dict.get("rate") if is_first_collection else rate_dict.get("renewal_rate")
                        total_amount = rate

                    item_details = {
                        "item_code": i.item_code,
                        "description": i.description,
                        "description_in_hindi": i.description_in_hindi,
                        "rate": rate,
                        "quantity": i.quantity,
                        "service_charge": service_charge or 0.0,
                        "total_amount": total_amount
                    }
                    license_items.append(item_details)
                    total_amount_sum += (total_amount or 0) + (service_charge * (i.quantity or 0))

                main_data['license_fee'] = total_amount_sum
                template_data = {"main_data": main_data, "table_data": license_items, "lang": frappe.local.lang}
            except Exception as e:
                trade_log_error("Error preparing item-wise data for certificate generation", frappe.get_traceback(),trade_id=TL_master_data.name)
                frappe.throw(_("An error occurred while preparing item-wise data for the certificate. Please check the data integrity."))
        elif valid_ulb:
            try:

                trade_rate_details_dic = {
                    "firm_size_in_sq_feet": TL_master_data.firm_size_in_sq_feet,
                    "trade_firm_type": TL_master_data.trade_firm_type,
                    "form_fees": TL_master_data.form_fees or 0.0,
                    "firm_type_wise_rate": TL_master_data.firm_type_wise_rate,
                    "total_amount": TL_master_data.total_amount or 0.0
                }
                template_data = {"main_data": main_data, "table_data": [trade_rate_details_dic], "lang": frappe.local.lang}
                main_data['license_fee'] = TL_master_data.total_amount or 0.0
            except Exception as e:
                trade_log_error("Error preparing rate-wise data for certificate generation", frappe.get_traceback(),trade_id=TL_master_data.name)
                frappe.throw(_("An error occurred while preparing rate-wise data for the certificate. Please check the data integrity."))

        # Safety check
        if not template_data:
            frappe.throw(_("Template data could not be generated for this certificate."))
        try:
            # Choose template
            if certificate[0].is_nonveg == 1:
                template_file = "nonveg_certificate_template.html"
            elif valid_ulb:
                template_file = "rate_wise_certificate_template.html"
            else:
                template_file = "certificate_template.html"

            html = frappe.render_template(
                f"trade_license/trade_license/page/trade_certificate/{template_file}",
                {"template_data": template_data}
            )

            pdf = get_pdf(html)
            if not pdf:
                frappe.throw(_("PDF could not be generated. Please check your data or template."))
        except Exception as e:
            trade_log_error("Error during PDF generation", frappe.get_traceback(),trade_id=TL_master_data.name)
            frappe.throw(_("An error occurred while generating the PDF. Please check your data or template."))
        try:

            filename = f"trade_certificate_{TL_master_data.name}_{frappe.local.lang}.pdf"
            file_doc = save_file(
                filename,
                pdf,
                "Trade License Master",
                TL_master_data.name,
                df="certificate_with_signature",
                is_private=1
            )

            frappe.db.set_value(
                "Trade Certificate",
                {"name": certificate[0].name},
                "certificate_with_signature",
                file_doc.file_url
            )
            frappe.db.commit()
        except Exception as e:
            trade_log_error("Error saving Certificate PDF file", frappe.get_traceback(),trade_id=TL_master_data.name)
            frappe.throw(_("An error occurred while saving the PDF. Please try again."))

        return {"file_doc": file_doc, "certificate": certificate[0]}

    except Exception as e:
        trade_log_error("Certificate PDF Generation Error Common function", frappe.get_traceback())
        frappe.throw(_("An error occurred while generating the PDF. Please try again."))


def get_logo(ulb_name):
    if not ulb_name:
        return None 
   

    logo_url = frappe.db.get_value("ULB wise Trade License Configuration", {"ulb": ulb_name}, "logo")
    if logo_url:
        return logo_url
    logo_url = frappe.db.get_value("Website Settings", "Website Settings", "app_logo")
    if not logo_url:
        frappe.throw(_("App Logo Not Defined in Website Settings"))

    return logo_url


def get_citizen_url():
    citizen_url = frappe.db.get_value("Website Settings", "Website Settings","custom_enp_citizen_url")
    if not citizen_url:
        frappe.throw(_("ENP Citizen URL Not Defined in Website Settings"))
    return citizen_url


def download_collection_receipt(data,language):
    try:
        registration_no = data.get("registration_no")
        language = language
        data = data
        if not registration_no:
            frappe.throw(_("No registration number provided to generate the PDF."))
        if not data:
            frappe.throw(_("No data received from frontend."))	

        data = frappe.parse_json(data)
        logo_url = get_logo(data.ulb)
        item_table = frappe.get_doc( 'Trade License Master',{"name": registration_no})
        frappe.local.lang = language.lower() if language and language.lower() in ["en", "hi"] else "en"
        template_file = "trade_duplicate_receipt.html"
        for row in item_table.license_item_details:
            if row.rate != 0 and row.quantity != 0 and row.total_amount == 0:
                row.total_amount = row.rate * row.quantity
        item_table.save(ignore_permissions=True) 
        template_data = {"doc": data , "table_data":item_table.license_item_details , "logo_photo": logo_url}
        
        html = frappe.render_template(
            f"trade_license/trade_license/page/trade_duplicate_receipt/{template_file}",
            {"template_data": template_data},
        )
        pdf = get_pdf(html)
        if not pdf:
            frappe.throw(_("PDF could not be generated. Please check your data or template."))

        filename = f"trade_license_receipt_{registration_no}_{frappe.local.lang}.pdf"
        frappe.local.response.update({
            "filename": filename,
            "filecontent": pdf,
            "type": "download",
            "content_type": "application/pdf",
        })

    except Exception as e:
        trade_log_error("Receipt PDF Generation Error", frappe.get_traceback())
        frappe.throw(_("An error occurred while generating the PDF. Please try again."))

def get_trade_values(registration_no = None, ulb_city_code = None):
    CURRENT_YEAR = get_fiscal_year(nowdate())[0]
    total_demand_amount, total_collection, total_tax_credit = get_total_trade_demand_and_collection(registration_no, CURRENT_YEAR, ulb_city_code)
    trade_demands = get_all_registration_no_demands(registration_no, ulb_city_code)
    b = f"total_demand_amount : {round(total_demand_amount, 2)},total_collection : {round((total_collection + total_tax_credit), 2)}"
    return {
        "total_demand_amount" : round(total_demand_amount, 2),
        "total_collection" : round((total_collection + total_tax_credit), 2),
        "trade_demands" : trade_demands
    }

def get_all_registration_no_demands(registration_no = None, ulb_city_code = None):
    filters_base = {
        'ulb': ulb_city_code,
        'deleted': False,
        'demand_modified': False
    }
    ref_no = [registration_no]
    application_no = frappe.db.get_value("Trade License Master",registration_no,"application_no")
    if application_no:
        ref_no.append(application_no)
    demands_by_ref_doc = frappe.get_all(
        'Trade Demand',
        filters={**filters_base, 'reference_document': ["in" ,ref_no]},
        fields=['name', 'demand_type', 'demand_amount', 'assessment_year']
    )
    demands_by_trade_license = frappe.get_all(
        'Trade Demand',
        filters={**filters_base, 'trade_license': registration_no},
        fields=['name', 'demand_type', 'demand_amount', 'assessment_year']
    )
    combined = {d['name']: d for d in demands_by_ref_doc + demands_by_trade_license}
    trade_demands = list(combined.values())
    return json.dumps(trade_demands) if trade_demands else json.dumps([])


def get_total_trade_demand_and_collection(registration_no=None, current_year=None, ulb_city_code = None):
    total_demand_amount = get_trade_demand_amount_for_clearing(registration_no) or 0
    total_collection = get_trade_collection_amount_for_clearing(registration_no) or 0
    total_credit = get_trade_credit_amount_for_clearing(registration_no) or 0
    return total_demand_amount, total_collection, total_credit


# def get_trade_demand_amount_for_clearing(registration_no=None):
#     trade_application = frappe.db.get_value("Trade License Master",registration_no,"application_no")
#     ref_doc = [registration_no]
#     if trade_application:
#         ref_doc.append(trade_application)
#     demand_amount = frappe.get_all("Trade Demand",
#         filters=[
#             ["reference_document", "in", ref_doc],
#             ["demand_modified", "=", 0],
#             ["deleted", "=", 0]
#         ],
#         fields=["sum(demand_amount) as demand_amount"]
#         )
#     return demand_amount[0].get("demand_amount", 0) if (demand_amount and demand_amount[0].get("demand_amount", 0)) else 0

def get_trade_demand_amount_for_clearing(registration_no=None):
    trade_application = frappe.db.get_value("Trade License Master", registration_no, "application_no")
    application_demand_amount = 0
    registration_demand_amount = 0

    if trade_application:
        result = frappe.get_all(
            "Trade Demand",
            filters={
                "reference_document": ["in", [trade_application]],
                "demand_modified": 0,
                "deleted":0
            },
            fields=["sum(demand_amount) as demand_amount"]
        )
        if result and result[0].get("demand_amount") is not None:
            application_demand_amount = result[0]["demand_amount"]

    if registration_no:
        result = frappe.get_all(
            "Trade Demand",
            filters={
                "trade_license": ["in", [registration_no]],
                "demand_modified": 0,
                "deleted":0
            },
            fields=["sum(demand_amount) as demand_amount"]
        )
        if result and result[0].get("demand_amount") is not None:
            registration_demand_amount = result[0]["demand_amount"]

    total_demand_amount = (application_demand_amount or 0) + (registration_demand_amount or 0)

    return total_demand_amount
def get_trade_collection_amount_for_clearing(registration_no=None):
    collection_amount = frappe.get_all("Trade Collection",
        filters={
            "registration_no": ["=", registration_no],
            "deleted" : 0,
            "collection_modified" : 0,
            "collection_status" : "Completed",
            "credit_or_collection_record":"Collection"
        },
        fields=["sum(total_paid) as total_paid"])
    return collection_amount[0].get("total_paid", 0) if (collection_amount and collection_amount[0].get("total_paid", 0)) else 0

def get_trade_credit_amount_for_clearing(registration_no=None):
    credit_amount = frappe.get_all(
        "Trade Collection",
        filters={
            "registration_no": ["=", registration_no],
            "deleted" : 0,
            "collection_modified" : 0,
            "collection_status" : "Completed",
            "credit_or_collection_record":"Credit"
        },
        fields=["sum(total_paid) as total_paid"]
    )
    
    return credit_amount[0].get("total_paid", 0) if (credit_amount and credit_amount[0].get("total_paid", 0)) else 0

def get_address_from_application(application_no):
    address_details = frappe.get_all(
        "Trade License Application",
        filters={"name": application_no},
        fields=["firm_ward","firm_zone","firm_ward_name", "firm_colony", "firm_houseplotbuilding_no", "firm_street","city","firm_pin_code"],
        limit_page_length=1 
    )
    if not address_details:
        return False
    return fetch_address_details(address_details[0])

def get_ward_zone_from_registration_number(registration_no):
    address_details = frappe.get_all(
        "Trade License Master",
        filters={"name": registration_no},
        fields=["ward", "zone"],
        limit_page_length=1 
    )
    ward=None
    zone=None
    if not address_details:
        return False
    if address_details[0].get("ward"):
        ward=address_details[0].get("ward")
    if address_details[0].get("zone"):
        zone=address_details[0].get("zone")
    return ward,zone

def get_items_from_registration_number(registration_no):
    item_details = frappe.get_all(
        "Trade Item",
        filters={"parent": registration_no},
        fields=["item_code", "description"],
    )

    if not item_details:
        return []
    item_list = []

    for item in item_details:
        item_code = item.get("item_code") or ""
        item_name = item.get("description") or ""
        if item_code and item_name:
            item_list.append(f"{item_code}-{item_name}")
        elif item_code:
            item_list.append(item_code)
        elif item_name:
            item_list.append(item_name)
    return ", ".join(item_list)

def get_address_from_registration_no(registration_no):
    address_details = frappe.get_all(
        "Trade License Master",
        filters={"name": registration_no},
        fields=["ward_name", "zone_name", "colony", "houseplotbuilding_no", "street","city","pincode"],
        limit_page_length=1 
    )
    
    if not address_details:
        return False
    
    return fetch_address_details(address_details[0])

def fetch_address_details(address_details):
    detail = address_details
    parts = []
    if detail.get("houseplotbuilding_no"):
        parts.append(f"House: {detail['houseplotbuilding_no']}")
    if detail.get("firm_houseplotbuilding_no"):
        parts.append(f"Office: {detail['firm_houseplotbuilding_no']}")
    if detail.get("street"):
        parts.append(f"Street: {detail['street']}")
    if detail.get("firm_street"):
        parts.append(f"Street: {detail['firm_street']}")
    if detail.get("colony"):
        parts.append(f"Colony: {frappe.db.get_value('Colony', detail['colony'], 'colony') if detail['colony'] else None}")
    if detail.get("firm_colony"):
        parts.append(f"Colony: {frappe.db.get_value('Colony', detail['firm_colony'], 'colony') if detail['firm_colony'] else None}")
    if detail.get("ward_name"):
        parts.append(f"Ward: {detail['ward_name']}")
    if detail.get("firm_ward_name"):
        parts.append(f"Ward: {detail['firm_ward_name']}")
    if detail.get("zone_name"):
        parts.append(f"Zone: {detail['zone_name']}")
    if detail.get("firm_zone_name"):
        parts.append(f"Zone: {detail['firm_zone_name']}")
    if detail.get("ward") and not detail.get("ward_name"):
        parts.append(f"Ward: {detail['ward']}")
    if detail.get("zone") and not detail.get("zone_name"):
        parts.append(f"Zone: {detail['zone']}")   
    if detail.get("firm_ward") and not detail.get("firm_ward_name"):
        parts.append(f"Ward: {detail['firm_ward']}")
    if detail.get("firm_zone") and not detail.get("firm_zone_name"):
        parts.append(f"Zone: {detail['firm_zone']}")    
    if detail.get("city"):
        parts.append(f"City: {detail['city'].capitalize()}")
    if detail.get("firm_pin_code"):
        parts.append(f"Pincode: {detail['firm_pin_code'].capitalize()}")
    if detail.get("pincode"):
        parts.append(f"Pincode: {detail['pincode'].capitalize()}")
    if detail.get("pin_code"):
        parts.append(f"Pincode: {detail['pin_code'].capitalize()}")

    address = ", ".join(parts)
    return address
        
def create_demand_settlement_record(trade_id = None, ulb = None):
    """Create Trade demand documents based on calculated demands"""
    try:
        trade_data = get_trade_values(trade_id, ulb)
        trade_demand_settlement = frappe.new_doc("Trade Demand Settlement Tool")
        trade_demand_settlement.trade_id = trade_id
        trade_demand_settlement.ulb = ulb
        trade_demand_settlement.update(trade_data)
        trade_demand_settlement.flags.ignore_permissions = True
        trade_demand_settlement.save()
        frappe.db.commit()
    except Exception as e:
        trade_log_error("create_demand_settlement_record in demand generation tools", frappe.get_traceback(),trade_id = trade_id,ulb=ulb)

@frappe.whitelist()
def send_sms_template_trade_license(mobile_number,sms_content,sms_template_id,error_log):
        try:
            if mobile_number:
                return send_sms(mobile_number, sms_content, sms_template_id)
        except Exception:
            trade_log_error(f"{error_log}",frappe.get_traceback())

def certificate_exists(registration_no=None,assessment_year=None):
    try:
        certificate_list = frappe.get_all(
            "Trade Certificate",
            filters={
                "parent": str(registration_no),
                "certificate_year": str(assessment_year),
                "certificate_status": "Active",
                "deleted":0
            },
            fields=[
                "dispatch_no", "certificate_year", "issue_date", "end_date",
                "certificate_status", "digital_signature", "certificate_with_signature",
                "receipt_no", "is_nonveg","name"
            ],
            order_by="modified desc",
            limit_page_length=1
        )
        return certificate_list[0] if certificate_list else None
        
    except Exception:
            trade_log_error("checking certificate exists",frappe.get_traceback(),trade_id=registration_no,request_data=str(assessment_year))

def update_trade_details(
    trade_id=None,
    applicant_name=None,
    samgra=None,
    mobile_number=None,
    email_id=None,
    aadhar=None,
):
    try:
        if trade_id:
            trade_doc = frappe.get_doc("Trade License Master", trade_id)
            if applicant_name:
                trade_doc.applicant_name = applicant_name
            if samgra:
                trade_doc.samagra_id = samgra
            if mobile_number:
                trade_doc.mobile = mobile_number
            if email_id:
                trade_doc.email = email_id
            if aadhar:
                trade_doc.aadhaar_number = aadhar
            trade_doc.save(ignore_permissions=True)
            frappe.db.commit()
            return {"status": "success", "message": "Trade details updated successfully."}
        else:
            return {"status": "failed", "message": "Trade ID is required to update details."}
    except Exception as e:
        trade_log_error("Failed to update trade details", frappe.get_traceback(),trade_id=trade_id)
        return {"status": "failed", "message": f"An error occurred: {str(e)}"}
    
def next_assessment_year():
    current_year = get_fiscal_year(nowdate())[0]
    start_year = int(current_year.split("-")[0])
    next_year = start_year + 1
    return f"{next_year}-{str(next_year + 1)[-2:]}"